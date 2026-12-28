"""Custom Worker Blueprint (.md) + Sprite Image parser, validator, creator, and exporter.

Implements the documented FS-Corporation Custom Worker Blueprint format (v1) defined in
docs/27-custom-worker-format.md.

Security & governance guarantees (per AGENTS.md):
- Zero third-party parser or image library dependencies (pure Python stdlib).
- Fail closed on unknown frontmatter keys, unsupported format_version, missing required
  attributes, unknown departments/models/career levels, or invalid sprite configs.
- Binary sprite images are verified by magic bytes and header dimensions (PNG, WebP, JPEG
  only; SVG/HTML/XML/script-bearing files are rejected).
- Blueprint text (background, viewpoint, responsibilities, operating_guidelines,
  decision_principles) is strictly advisory employee persona metadata — it never alters
  company policy, grants budget/action scopes, or bypasses CEO approvals.
- Worker creation executes inside a single atomic SQLite transaction (`with company.tx():`)
  with tamper-evident audit event provenance.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import struct
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import quote

from company.core import canonical, now

BLUEPRINT_FORMAT_VERSION = 1
MAX_MARKDOWN_BYTES = 128 * 1024  # 128 KiB
MAX_SPRITE_IMAGE_BYTES = 2 * 1024 * 1024  # 2 MiB
MIN_SPRITE_DIMENSION = 16
MAX_SPRITE_DIMENSION = 2048

VALID_SENIORITIES = frozenset({
    "junior", "mid", "senior", "staff", "principal", "lead", "executive",
})
VALID_VOICE_REGISTERS = frozenset({"female", "male", "neutral"})

ALLOWED_FRONTMATTER_KEYS = frozenset({
    "format_version",
    "id",
    "employee_id",
    "display_name",
    "name",
    "department",
    "department_id",
    "title",
    "role",
    "position_id",
    "assign_as_head",
    "additional_positions",
    "employee_type",
    "seniority",
    "career_level",
    "headline",
    "background",
    "viewpoint",
    "growth_focus",
    "communication_style",
    "work_style",
    "model_profile",
    "personality_traits",
    "skills",
    "strengths",
    "responsibilities",
    "operating_guidelines",
    "decision_principles",
    "tools",
    "tags",
    "sprite",
    "voice",
    "goals",
    "custom_attributes",
})

ALLOWED_SPRITE_KEYS = frozenset({"sprite_set", "body", "palette", "accessories", "image"})
ALLOWED_VOICE_KEYS = frozenset({"register", "pitch", "rate", "voice_hint"})
ALLOWED_GOAL_KEYS = frozenset({"title", "target", "period"})

_SECTION_ALIASES: dict[str, str] = {
    "background": "background",
    "bio": "background",
    "about": "background",
    "headline": "headline",
    "viewpoint": "viewpoint",
    "philosophy": "viewpoint",
    "growth focus": "growth_focus",
    "growth": "growth_focus",
    "communication style": "communication_style",
    "work style": "work_style",
    "responsibilities": "responsibilities",
    "operating guidelines": "operating_guidelines",
    "instructions": "operating_guidelines",
    "working guidelines": "operating_guidelines",
    "guidelines": "operating_guidelines",
    "decision principles": "decision_principles",
    "principles": "decision_principles",
    "personality traits": "personality_traits",
    "personality": "personality_traits",
    "traits": "personality_traits",
    "skills": "skills",
    "strengths": "strengths",
    "tools": "tools",
    "tags": "tags",
    "goals": "goals",
    "initial goals": "goals",
    "performance goals": "goals",
}

_DEPT_SPRITE_DEFAULTS: dict[str, tuple[str, str, str]] = {
    "executive": ("executive", "tailored", "cosmic"),
    "engineering": ("engineering", "hoodie", "cosmic"),
    "design": ("creative", "smock", "ultraviolet"),
    "marketing": ("creative", "round", "amber"),
    "quality": ("quality", "labcoat", "aurora"),
    "operations": ("operations", "square", "neutral"),
    "hr": ("operations", "tailored", "orchid"),
    "finance": ("executive", "tailored", "lagoon"),
    "product": ("default", "round", "cosmic"),
    "research": ("quality", "labcoat", "ultraviolet"),
    "security": ("engineering", "square", "crimson"),
}

_EMPLOYEE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,62}$")
_CUSTOM_ATTR_KEY_RE = re.compile(r"^[A-Za-z0-9_.-]{1,48}$")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


# ---------------------------------------------------------------------------
# Binary Sprite Image Validation (pure Python stdlib, magic bytes + dims)
# ---------------------------------------------------------------------------

def _sanitize_filename(filename: str | None, default_ext: str) -> str:
    raw = str(filename or "").strip()
    if raw:
        raw = raw.replace("\\", "/").rsplit("/", 1)[-1]
        raw = _SAFE_FILENAME_RE.sub("-", raw).strip(".-")
    if not raw:
        raw = f"sprite.{default_ext}"
    if "." not in raw:
        raw = f"{raw}.{default_ext}"
    if len(raw) > 80:
        stem, _, ext = raw.rpartition(".")
        ext = ext[:10] or default_ext
        raw = f"{stem[:68]}.{ext}"
    return raw


def _parse_png_dimensions(data: bytes) -> tuple[int, int]:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG header")
    if data[12:16] != b"IHDR":
        raise ValueError("Corrupt PNG: missing IHDR chunk")
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def _parse_webp_dimensions(data: bytes) -> tuple[int, int]:
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise ValueError("Invalid WebP header")
    chunk = data[12:16]
    if chunk == b"VP8X":
        if len(data) < 30:
            raise ValueError("Truncated WebP VP8X header")
        w = 1 + int.from_bytes(data[24:27], "little")
        h = 1 + int.from_bytes(data[27:30], "little")
        return w, h
    if chunk == b"VP8L":
        if len(data) < 25 or data[20] != 0x2F:
            raise ValueError("Invalid WebP VP8L header")
        bits = int.from_bytes(data[21:25], "little")
        w = (bits & 0x3FFF) + 1
        h = ((bits >> 14) & 0x3FFF) + 1
        return w, h
    if chunk == b"VP8 ":
        if len(data) < 30 or data[23:26] != b"\x9d\x01\x2a":
            raise ValueError("Invalid WebP VP8 keyframe header")
        raw_w, raw_h = struct.unpack("<HH", data[26:30])
        return raw_w & 0x3FFF, raw_h & 0x3FFF
    raise ValueError("Unsupported WebP chunk format")


def _parse_jpeg_dimensions(data: bytes) -> tuple[int, int]:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        raise ValueError("Invalid JPEG header")
    pos = 2
    n = len(data)
    sof_markers = {
        0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
        0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
    }
    while pos + 1 < n:
        while pos < n and data[pos] == 0xFF:
            pos += 1
        if pos >= n:
            break
        marker = data[pos]
        pos += 1
        if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
            continue
        if pos + 2 > n:
            break
        seg_len = struct.unpack(">H", data[pos : pos + 2])[0]
        if seg_len < 2 or pos + seg_len > n:
            raise ValueError("Corrupt JPEG segment length")
        if marker in sof_markers:
            if seg_len < 7 or pos + 7 > n:
                raise ValueError("Truncated JPEG SOF frame")
            height, width = struct.unpack(">HH", data[pos + 3 : pos + 7])
            return int(width), int(height)
        if marker == 0xDA:  # Start of Scan before SOF
            break
        pos += seg_len
    raise ValueError("Corrupt JPEG: missing start-of-frame dimensions")


def validate_sprite_image(raw_bytes: bytes, *, filename: str | None = None) -> dict[str, Any]:
    """Verify binary sprite image by magic bytes, size cap, and dimensions (PNG/WebP/JPEG only)."""
    if not isinstance(raw_bytes, (bytes, bytearray)) or not raw_bytes:
        raise ValueError("Sprite image data is empty")
    data = bytes(raw_bytes)
    if len(data) > MAX_SPRITE_IMAGE_BYTES:
        raise ValueError(
            f"Sprite image exceeds maximum size of {MAX_SPRITE_IMAGE_BYTES // (1024 * 1024)} MB "
            f"(got {len(data):,} bytes)"
        )

    if data[:8] == b"\x89PNG\r\n\x1a\n":
        mime_type, ext = "image/png", "png"
        width, height = _parse_png_dimensions(data)
    elif len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        mime_type, ext = "image/webp", "webp"
        width, height = _parse_webp_dimensions(data)
    elif data[:2] == b"\xff\xd8":
        mime_type, ext = "image/jpeg", "jpg"
        width, height = _parse_jpeg_dimensions(data)
    else:
        raise ValueError(
            "Unsupported sprite image format; upload a valid PNG, WebP, or JPEG image "
            "(SVG/HTML/script files are rejected for security)."
        )

    if (
        width < MIN_SPRITE_DIMENSION
        or height < MIN_SPRITE_DIMENSION
        or width > MAX_SPRITE_DIMENSION
        or height > MAX_SPRITE_DIMENSION
    ):
        raise ValueError(
            f"Sprite image dimensions {width}x{height} out of bounds "
            f"(must be between {MIN_SPRITE_DIMENSION}x{MIN_SPRITE_DIMENSION} "
            f"and {MAX_SPRITE_DIMENSION}x{MAX_SPRITE_DIMENSION} pixels)"
        )

    digest_hex = hashlib.sha256(data).hexdigest()
    return {
        "bytes": data,
        "mime_type": mime_type,
        "width": width,
        "height": height,
        "size_bytes": len(data),
        "sha256": digest_hex,
        "filename": _sanitize_filename(filename, ext),
    }


def decode_sprite_image_base64(b64_text: str, *, filename: str | None = None) -> dict[str, Any]:
    """Decode raw base64 or data:image/...;base64,... payload and validate binary image."""
    if not isinstance(b64_text, str) or not b64_text.strip():
        raise ValueError("sprite_image_base64 must be a non-empty string")
    cleaned = b64_text.strip()
    if cleaned.lower().startswith("data:"):
        comma = cleaned.find(",")
        if comma == -1:
            raise ValueError("Invalid data URL for sprite image")
        header = cleaned[:comma].lower()
        if ";base64" not in header:
            raise ValueError("Sprite image data URL must be base64-encoded")
        cleaned = cleaned[comma + 1 :]
    cleaned = re.sub(r"\s+", "", cleaned)
    # Base64 expands bytes by 4/3; reject obviously oversized strings before allocating
    max_b64_chars = ((MAX_SPRITE_IMAGE_BYTES + 2) // 3) * 4 + 16
    if len(cleaned) > max_b64_chars:
        raise ValueError(
            f"Sprite image exceeds maximum size of {MAX_SPRITE_IMAGE_BYTES // (1024 * 1024)} MB"
        )
    try:
        raw = base64.b64decode(cleaned, validate=True)
    except Exception as exc:
        raise ValueError("Sprite image is not valid base64") from exc
    return validate_sprite_image(raw, filename=filename)


def sprite_image_meta_dict(employee_id: str, row: dict[str, Any] | Any) -> dict[str, Any]:
    """Build JSON-safe custom sprite metadata dict (never includes raw BLOB bytes)."""
    sha = str(row["sha256"])
    return {
        "url": f"/api/v1/workers/{quote(str(employee_id), safe='')}/sprite-image?v={sha[:12]}",
        "filename": str(row["filename"]),
        "mime_type": str(row["mime_type"]),
        "width": int(row["width"]),
        "height": int(row["height"]),
        "size_bytes": int(row["size_bytes"]),
        "sha256": sha,
        "updated_at": str(row["updated_at"]),
    }


# ---------------------------------------------------------------------------
# Pure-Python Safe YAML Frontmatter + Markdown Blueprint Parser
# ---------------------------------------------------------------------------

def _strip_yaml_comment(text: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or text[idx - 1].isspace():
                return text[:idx].rstrip()
    return text.rstrip()


def _split_top_level(text: str, sep: str = ",") -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    escaped = False
    depth = 0
    for ch in text:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_double:
            buf.append(ch)
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
            continue
        if not in_single and not in_double:
            if ch in "[{":
                depth += 1
            elif ch in "]}":
                depth = max(0, depth - 1)
            elif ch == sep and depth == 0:
                parts.append("".join(buf).strip())
                buf = []
                continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail or parts:
        parts.append(tail)
    return [p for p in parts if p != ""]


def _parse_yaml_scalar(raw: str) -> Any:
    val = _strip_yaml_comment(raw).strip()
    if not val or val in ("null", "Null", "NULL", "~"):
        return None
    if val in ("true", "True", "TRUE"):
        return True
    if val in ("false", "False", "FALSE"):
        return False
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            return val[1:-1]
    if len(val) >= 2 and val[0] == "'" and val[-1] == "'":
        return val[1:-1].replace("''", "'")
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_yaml_scalar(item) for item in _split_top_level(inner, ",")]
    if val.startswith("{") and val.endswith("}"):
        inner = val[1:-1].strip()
        out: dict[str, Any] = {}
        if not inner:
            return out
        for pair in _split_top_level(inner, ","):
            if ":" not in pair:
                raise ValueError(f"Invalid inline mapping item: {pair!r}")
            k, v = pair.split(":", 1)
            out[str(_parse_yaml_scalar(k)).strip()] = _parse_yaml_scalar(v)
        return out
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    if re.fullmatch(r"-?\d+\.\d+", val):
        return float(val)
    return val


def _split_kv(line: str) -> tuple[str, str]:
    in_single = False
    in_double = False
    for idx, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == ":" and not in_single and not in_double:
            if idx + 1 == len(line) or line[idx + 1].isspace():
                key = line[:idx].strip().strip("\"'")
                rest = line[idx + 1 :].strip()
                return key, rest
    raise ValueError(f"Expected 'key: value' mapping entry, got: {line!r}")


def _parse_yaml_block(lines: list[tuple[int, str]], start: int, min_indent: int) -> tuple[Any, int]:
    n = len(lines)
    if start >= n:
        return None, start

    first_indent, first_text = lines[start]
    if first_indent < min_indent:
        return None, start

    # Sequence block
    if first_text == "-" or first_text.startswith("- "):
        items: list[Any] = []
        idx = start
        while idx < n:
            indent, text = lines[idx]
            if indent < first_indent:
                break
            if indent > first_indent:
                raise ValueError(f"Unexpected indentation in list near: {text!r}")
            if not (text == "-" or text.startswith("- ")):
                break
            after = text[1:].strip()
            idx += 1
            if not after:
                val, idx = _parse_yaml_block(lines, idx, first_indent + 1)
                items.append(val)
                continue
            # Detect list-of-mappings item: "- title: Ship firmware"
            has_kv = False
            try:
                k0, v0 = _split_kv(after)
                if k0 and not after.startswith(("\"", "'", "[", "{")):
                    has_kv = True
            except ValueError:
                has_kv = False
            if has_kv:
                entry: dict[str, Any] = {}
                if v0 in ("|", ">", "|-", ">-"):
                    block_lines: list[str] = []
                    while idx < n and lines[idx][0] > first_indent + 1:
                        block_lines.append(lines[idx][1])
                        idx += 1
                    entry[k0] = ("\n" if v0.startswith("|") else " ").join(block_lines).strip()
                elif v0 == "":
                    sub, idx = _parse_yaml_block(lines, idx, first_indent + 2)
                    entry[k0] = sub
                else:
                    entry[k0] = _parse_yaml_scalar(v0)
                if idx < n and lines[idx][0] > first_indent:
                    sub_indent = lines[idx][0]
                    while idx < n and lines[idx][0] >= sub_indent:
                        if lines[idx][0] != sub_indent:
                            raise ValueError(f"Inconsistent indentation near: {lines[idx][1]!r}")
                        sk, sv = _split_kv(lines[idx][1])
                        idx += 1
                        if sv in ("|", ">", "|-", ">-"):
                            b_lines: list[str] = []
                            while idx < n and lines[idx][0] > sub_indent:
                                b_lines.append(lines[idx][1])
                                idx += 1
                            entry[sk] = ("\n" if sv.startswith("|") else " ").join(b_lines).strip()
                        elif sv == "":
                            sub_val, idx = _parse_yaml_block(lines, idx, sub_indent + 1)
                            entry[sk] = sub_val
                        else:
                            entry[sk] = _parse_yaml_scalar(sv)
                items.append(entry)
            else:
                items.append(_parse_yaml_scalar(after))
        return items, idx

    # Mapping block
    mapping: dict[str, Any] = {}
    idx = start
    while idx < n:
        indent, text = lines[idx]
        if indent < first_indent:
            break
        if indent > first_indent:
            raise ValueError(f"Unexpected indentation near: {text!r}")
        key, rest = _split_kv(text)
        if not key:
            raise ValueError(f"Empty key in frontmatter near: {text!r}")
        idx += 1
        rest_clean = _strip_yaml_comment(rest).strip()
        if rest_clean in ("|", ">", "|-", ">-"):
            block_lines = []
            while idx < n and lines[idx][0] > first_indent:
                block_lines.append(lines[idx][1])
                idx += 1
            mapping[key] = ("\n" if rest_clean.startswith("|") else " ").join(block_lines).strip()
        elif rest_clean == "":
            if idx < n and lines[idx][0] > first_indent:
                sub, idx = _parse_yaml_block(lines, idx, first_indent + 1)
                mapping[key] = sub
            elif idx < n and lines[idx][0] == first_indent and (
                lines[idx][1] == "-" or lines[idx][1].startswith("- ")
            ):
                # Allow 0-indented sequence directly under mapping key (common YAML style)
                sub, idx = _parse_yaml_block(lines, idx, first_indent)
                mapping[key] = sub
            else:
                mapping[key] = None
        else:
            mapping[key] = _parse_yaml_scalar(rest)
    return mapping, idx


def _parse_yaml_frontmatter(raw_yaml: str) -> dict[str, Any]:
    prepared: list[tuple[int, str]] = []
    for raw_line in raw_yaml.splitlines():
        if "\t" in raw_line[: len(raw_line) - len(raw_line.lstrip(" \t"))]:
            raise ValueError("Frontmatter must use spaces (not tabs) for indentation")
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        prepared.append((indent, stripped))
    if not prepared:
        return {}
    data, end_idx = _parse_yaml_block(prepared, 0, 0)
    if not isinstance(data, dict):
        raise ValueError("Frontmatter must be a key: value mapping")
    if end_idx < len(prepared):
        raise ValueError(f"Unexpected trailing frontmatter line: {prepared[end_idx][1]!r}")
    return data


def _split_frontmatter_and_body(markdown_text: str) -> tuple[dict[str, Any], str]:
    text = markdown_text.lstrip("\ufeff")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() in ("---", "..."):
            end_idx = i
            break
    if end_idx is None:
        raise ValueError("Unclosed YAML frontmatter: expected closing '---' line")
    fm_raw = "\n".join(lines[1:end_idx])
    body = "\n".join(lines[end_idx + 1 :])
    return _parse_yaml_frontmatter(fm_raw), body


def _parse_markdown_sections(body: str) -> tuple[str | None, dict[str, str], list[str]]:
    """Extract optional H1 title and `## Heading` sections from Markdown body."""
    h1_title: str | None = None
    sections: dict[str, str] = {}
    unknown_headings: list[str] = []
    current_key: str | None = None
    buf: list[str] = []
    in_fence = False

    def flush():
        if current_key is not None:
            content = "\n".join(buf).strip()
            if content:
                if current_key in sections:
                    sections[current_key] = f"{sections[current_key]}\n\n{content}"
                else:
                    sections[current_key] = content

    for line in body.splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            if current_key is not None:
                buf.append(line)
            continue
        if not in_fence and s.startswith("# ") and not s.startswith("## "):
            if h1_title is None:
                h1_title = s[2:].strip()
            continue
        if not in_fence and s.startswith("## "):
            flush()
            buf = []
            heading = s[3:].strip()
            norm = re.sub(r"\s+", " ", heading).strip().lower()
            mapped = _SECTION_ALIASES.get(norm)
            if mapped:
                current_key = mapped
            else:
                current_key = None
                unknown_headings.append(heading)
            continue
        if current_key is not None:
            buf.append(line)
    flush()
    return h1_title, sections, unknown_headings


def _parse_md_list(raw: str) -> list[str]:
    out: list[str] = []
    for line in raw.splitlines():
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^(?:[-*+]|\d+[.)])\s+(.*)$", s)
        if m:
            item = m.group(1).strip()
            if item:
                out.append(item)
        elif "," in s and len(raw.splitlines()) <= 2:
            out.extend(p.strip() for p in s.split(",") if p.strip())
        else:
            out.append(s)
    return out


def _clean_list(raw: Any, *, max_items: int, max_len: int, field_name: str, errors: list[str]) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        items = _parse_md_list(raw)
    elif isinstance(raw, list):
        items = []
        for x in raw:
            if isinstance(x, (dict, list)):
                errors.append(f"{field_name} entries must be plain text strings")
                continue
            val = str(x or "").strip()
            if val:
                items.append(val)
    else:
        errors.append(f"{field_name} must be a list of strings")
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in items:
        s = item[:max_len].strip()
        if not s:
            continue
        key = s.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(s)
        if len(cleaned) >= max_items:
            break
    return cleaned


def _parse_goals(raw: Any, errors: list[str]) -> list[dict[str, Any]]:
    if raw is None:
        return []
    goals: list[dict[str, Any]] = []
    if isinstance(raw, str):
        for line in _parse_md_list(raw):
            parts = [p.strip() for p in line.split("|")]
            title = parts[0] if parts else ""
            target = 1
            period = "Next 90 days"
            for part in parts[1:]:
                low = part.lower()
                if low.startswith("target:"):
                    raw_t = part.split(":", 1)[1].strip()
                    if not re.fullmatch(r"\d+", raw_t):
                        errors.append(f"Goal target must be a non-negative integer: {line!r}")
                        continue
                    target = int(raw_t)
                elif low.startswith("period:"):
                    period = part.split(":", 1)[1].strip() or period
            if title:
                goals.append({"title": title[:160], "target": target, "period": period[:60]})
    elif isinstance(raw, list):
        for idx, item in enumerate(raw):
            if isinstance(item, str):
                goals.extend(_parse_goals(item, errors))
                continue
            if not isinstance(item, dict):
                errors.append(f"goals[{idx}] must be an object with title, target, and period")
                continue
            extra = set(item) - ALLOWED_GOAL_KEYS
            if extra:
                errors.append(f"goals[{idx}] has unknown fields: {sorted(extra)}")
                continue
            title = str(item.get("title") or "").strip()[:160]
            if not title:
                errors.append(f"goals[{idx}].title is required")
                continue
            raw_target = item.get("target", 1)
            if isinstance(raw_target, bool) or not isinstance(raw_target, int) or raw_target < 0:
                errors.append(f"goals[{idx}].target must be a non-negative integer")
                continue
            period = str(item.get("period") or "Next 90 days").strip()[:60]
            if not period:
                errors.append(f"goals[{idx}].period is required")
                continue
            goals.append({"title": title, "target": raw_target, "period": period})
    else:
        errors.append("goals must be a list")
    return goals[:6]


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")


def parse_worker_markdown(
    markdown_text: str,
    *,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse and validate a Custom Worker Markdown Blueprint (.md) into a structured dict.

    Returns {
      "valid": bool,
      "errors": list[str],
      "warnings": list[str],
      "blueprint_sha256": str,
      "parsed": dict[str, Any],
    }
    """
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(markdown_text, str) or not markdown_text.strip():
        return {
            "valid": False,
            "errors": ["Markdown blueprint text is required"],
            "warnings": [],
            "blueprint_sha256": "",
            "parsed": {},
        }

    raw_bytes = markdown_text.encode("utf-8")
    if len(raw_bytes) > MAX_MARKDOWN_BYTES:
        return {
            "valid": False,
            "errors": [f"Markdown blueprint exceeds maximum size of {MAX_MARKDOWN_BYTES // 1024} KB"],
            "warnings": [],
            "blueprint_sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "parsed": {},
        }

    blueprint_sha256 = hashlib.sha256(raw_bytes).hexdigest()

    try:
        fm, body = _split_frontmatter_and_body(markdown_text)
    except ValueError as exc:
        return {
            "valid": False,
            "errors": [str(exc)],
            "warnings": [],
            "blueprint_sha256": blueprint_sha256,
            "parsed": {},
        }

    h1_title, sections, unknown_headings = _parse_markdown_sections(body)
    for uh in unknown_headings:
        warnings.append(f"Unrecognized Markdown section '## {uh}' was ignored.")

    # Fail closed on unknown frontmatter keys
    unknown_keys = sorted(set(fm) - ALLOWED_FRONTMATTER_KEYS)
    if unknown_keys:
        errors.append(
            f"Unknown frontmatter field(s): {', '.join(unknown_keys)}. "
            "See docs/27-custom-worker-format.md for the allowed schema."
        )

    # Apply explicit API/UI overrides cleanly
    ov = dict(overrides or {})
    merged_fm = dict(fm)
    for k in ("id", "employee_id", "display_name", "department", "department_id", "title", "position_id", "assign_as_head", "model_profile", "career_level"):
        if k in ov and ov[k] is not None and ov[k] != "":
            merged_fm[k] = ov[k]

    # format_version validation (defaults to 1 if omitted in simple files, fails closed if unsupported)
    raw_ver = merged_fm.get("format_version", BLUEPRINT_FORMAT_VERSION)
    if isinstance(raw_ver, bool) or raw_ver != BLUEPRINT_FORMAT_VERSION:
        errors.append(
            f"Unsupported format_version: {raw_ver!r} (expected {BLUEPRINT_FORMAT_VERSION})"
        )

    # Identity & Role
    display_name = str(
        merged_fm.get("display_name") or merged_fm.get("name") or h1_title or ""
    ).strip()[:80]
    if not display_name:
        errors.append("display_name is required (in frontmatter 'display_name:' or '# Heading')")

    pos_raw = str(merged_fm.get("position_id") or "").strip()
    dept = str(merged_fm.get("department") or merged_fm.get("department_id") or "").strip().lower()
    title = str(merged_fm.get("title") or merged_fm.get("role") or "").strip()[:100]

    if pos_raw:
        if ":" not in pos_raw:
            errors.append("position_id must follow 'department:Role Title' format")
        else:
            p_dept, p_title = pos_raw.split(":", 1)
            p_dept = p_dept.strip().lower()
            p_title = p_title.strip()[:100]
            if dept and dept != p_dept:
                errors.append(
                    f"department ({dept!r}) does not match position_id department ({p_dept!r})"
                )
            dept = dept or p_dept
            title = title or p_title

    if not dept:
        errors.append("department is required (e.g. 'department: engineering')")
    if not title:
        errors.append("title is required (e.g. 'title: Principal Embedded Architect')")
    position_id = f"{dept}:{title}" if (dept and title) else ""

    explicit_id = str(merged_fm.get("id") or merged_fm.get("employee_id") or "").strip().lower()
    if explicit_id:
        if not _EMPLOYEE_ID_RE.fullmatch(explicit_id):
            errors.append(
                "id must be 2-63 lowercase letters, digits, hyphens, or underscores starting with a letter/digit"
            )
        employee_id = explicit_id
    else:
        base_slug = _slugify(display_name)[:26] or "worker"
        dept_prefix = _slugify(dept)[:8] or "emp"
        employee_id = f"{dept_prefix}-{base_slug}"

    raw_head = merged_fm.get("assign_as_head", False)
    if not isinstance(raw_head, bool):
        errors.append("assign_as_head must be true or false")
        assign_as_head = False
    else:
        assign_as_head = raw_head

    # Additional positions
    raw_add_pos = _clean_list(
        merged_fm.get("additional_positions"),
        max_items=8,
        max_len=120,
        field_name="additional_positions",
        errors=errors,
    )
    additional_positions: list[str] = []
    for item in raw_add_pos:
        if ":" in item:
            ad, at = item.split(":", 1)
            norm_pos = f"{ad.strip().lower()}:{at.strip()}"
        elif dept:
            norm_pos = f"{dept}:{item}"
        else:
            errors.append(f"additional_positions entry requires department:title: {item!r}")
            continue
        if norm_pos != position_id and norm_pos not in additional_positions:
            additional_positions.append(norm_pos)

    # Employee type (ai | human)
    employee_type = str(merged_fm.get("employee_type") or "ai").strip().lower()
    if employee_type not in ("ai", "human"):
        errors.append("employee_type must be 'ai' or 'human'")
        employee_type = "ai"

    # Seniority & Career level
    seniority = str(merged_fm.get("seniority") or "mid").strip().lower()
    if seniority not in VALID_SENIORITIES:
        errors.append(
            f"seniority must be one of: {', '.join(sorted(VALID_SENIORITIES))}"
        )

    career_level = merged_fm.get("career_level")
    if career_level is not None:
        if isinstance(career_level, bool) or (
            not isinstance(career_level, int) and not isinstance(career_level, str)
        ):
            errors.append("career_level must be an integer level index (e.g. 1..5) or career level ID")
            career_level = None
        elif isinstance(career_level, int) and career_level < 1:
            errors.append("career_level must be >= 1")
            career_level = None
        elif isinstance(career_level, str):
            career_level = career_level.strip() or None

    # Profile text fields (Markdown body sections fill or augment frontmatter cleanly)
    background = str(merged_fm.get("background") or sections.get("background") or "").strip()[:2400]
    if not background:
        errors.append("background is required (either 'background:' in frontmatter or a '## Background' section)")

    headline = str(merged_fm.get("headline") or sections.get("headline") or title or "").strip()[:160]
    viewpoint = str(merged_fm.get("viewpoint") or sections.get("viewpoint") or "").strip()[:800]
    growth_focus = str(merged_fm.get("growth_focus") or sections.get("growth_focus") or "").strip()[:240]
    communication_style = str(
        merged_fm.get("communication_style") or sections.get("communication_style") or "Clear and structured"
    ).strip()[:120]
    work_style = str(
        merged_fm.get("work_style") or sections.get("work_style") or "Methodical and collaborative"
    ).strip()[:120]

    # Lists (frontmatter + Markdown sections merged without duplicates)
    def merged_list(field: str, max_items: int, max_len: int) -> list[str]:
        fm_val = _clean_list(merged_fm.get(field), max_items=max_items, max_len=max_len, field_name=field, errors=errors)
        sec_val = _clean_list(sections.get(field), max_items=max_items, max_len=max_len, field_name=field, errors=errors)
        seen = {x.lower() for x in fm_val}
        out = list(fm_val)
        for item in sec_val:
            if item.lower() not in seen and len(out) < max_items:
                seen.add(item.lower())
                out.append(item)
        return out

    personality_traits = merged_list("personality_traits", 10, 60)
    skills = merged_list("skills", 16, 60)
    strengths = merged_list("strengths", 12, 80)
    if not strengths:
        strengths = list(dict.fromkeys(personality_traits[:4] + skills[:4]))[:8]
    responsibilities = merged_list("responsibilities", 12, 240)
    operating_guidelines = merged_list("operating_guidelines", 12, 240)
    decision_principles = merged_list("decision_principles", 10, 240)
    tools = merged_list("tools", 16, 60)
    tags = merged_list("tags", 12, 40)

    # Model profile (optional)
    model_profile = str(merged_fm.get("model_profile") or "").strip() or None

    # Sprite config (optional; validated against company sprite_sets in preview/create)
    sprite_raw = merged_fm.get("sprite")
    sprite_spec: dict[str, Any] | None = None
    if sprite_raw is not None:
        if not isinstance(sprite_raw, dict):
            errors.append("sprite must be a mapping (sprite_set, body, palette, accessories, image)")
        else:
            extra_s = sorted(set(sprite_raw) - ALLOWED_SPRITE_KEYS)
            if extra_s:
                errors.append(f"Unknown sprite field(s): {', '.join(extra_s)}")
            acc = sprite_raw.get("accessories")
            if acc is not None and not isinstance(acc, (dict, list)):
                errors.append("sprite.accessories must be an object or list")
                acc = {}
            sprite_spec = {
                "sprite_set": str(sprite_raw.get("sprite_set") or "").strip() or None,
                "body": str(sprite_raw.get("body") or "").strip() or None,
                "palette": str(sprite_raw.get("palette") or "").strip() or None,
                "accessories": acc if acc is not None else {},
                "image": str(sprite_raw.get("image") or "").strip() or None,
            }

    # Voice config (optional)
    voice_raw = merged_fm.get("voice")
    voice: dict[str, Any] = {}
    if voice_raw is not None:
        if not isinstance(voice_raw, dict):
            errors.append("voice must be a mapping (register, pitch, rate, voice_hint)")
        else:
            extra_v = sorted(set(voice_raw) - ALLOWED_VOICE_KEYS)
            if extra_v:
                errors.append(f"Unknown voice field(s): {', '.join(extra_v)}")
            if voice_raw.get("register") is not None:
                reg = str(voice_raw["register"]).strip().lower()
                if reg not in VALID_VOICE_REGISTERS:
                    errors.append("voice.register must be 'female', 'male', or 'neutral'")
                else:
                    voice["register"] = reg
            if voice_raw.get("pitch") is not None:
                p_val = voice_raw["pitch"]
                if isinstance(p_val, bool) or not isinstance(p_val, (int, float)) or not (0.80 <= float(p_val) <= 1.24):
                    errors.append("voice.pitch must be a number between 0.80 and 1.24")
                else:
                    voice["pitch"] = round(float(p_val), 2)
            if voice_raw.get("rate") is not None:
                r_val = voice_raw["rate"]
                if isinstance(r_val, bool) or not isinstance(r_val, (int, float)) or not (0.85 <= float(r_val) <= 1.25):
                    errors.append("voice.rate must be a number between 0.85 and 1.25")
                else:
                    voice["rate"] = round(float(r_val), 2)
            if voice_raw.get("voice_hint") is not None:
                vh = str(voice_raw["voice_hint"]).strip()[:80]
                if vh:
                    voice["voice_hint"] = vh

    # Goals (from frontmatter or ## Goals section)
    goals = _parse_goals(merged_fm.get("goals"), errors)
    if sections.get("goals"):
        goals.extend(_parse_goals(sections["goals"], errors))
    goals = goals[:6]

    # Custom attributes (flat scalar map, optional)
    custom_attrs_raw = merged_fm.get("custom_attributes")
    custom_attributes: dict[str, Any] = {}
    if custom_attrs_raw is not None:
        if not isinstance(custom_attrs_raw, dict):
            errors.append("custom_attributes must be a flat key: value mapping")
        else:
            if len(custom_attrs_raw) > 20:
                errors.append("custom_attributes supports at most 20 keys")
            for k, v in list(custom_attrs_raw.items())[:20]:
                ks = str(k).strip()
                if not _CUSTOM_ATTR_KEY_RE.fullmatch(ks):
                    errors.append(f"Invalid custom_attributes key: {ks!r}")
                    continue
                if isinstance(v, (dict, list)):
                    errors.append(f"custom_attributes.{ks} must be a scalar string, number, or boolean")
                    continue
                if isinstance(v, str):
                    custom_attributes[ks] = v.strip()[:240]
                elif isinstance(v, (int, float, bool)) or v is None:
                    custom_attributes[ks] = v
                else:
                    errors.append(f"Unsupported value type for custom_attributes.{ks}")

    parsed = {
        "format_version": BLUEPRINT_FORMAT_VERSION,
        "employee_id": employee_id,
        "explicit_id": bool(explicit_id),
        "display_name": display_name,
        "department": dept,
        "title": title,
        "position_id": position_id,
        "assign_as_head": assign_as_head,
        "additional_positions": additional_positions,
        "employee_type": employee_type,
        "seniority": seniority,
        "career_level": career_level,
        "headline": headline,
        "background": background,
        "viewpoint": viewpoint,
        "growth_focus": growth_focus,
        "communication_style": communication_style,
        "work_style": work_style,
        "model_profile": model_profile,
        "personality_traits": personality_traits,
        "skills": skills,
        "strengths": strengths,
        "responsibilities": responsibilities,
        "operating_guidelines": operating_guidelines,
        "decision_principles": decision_principles,
        "tools": tools,
        "tags": tags,
        "sprite": sprite_spec,
        "voice": voice,
        "goals": goals,
        "custom_attributes": custom_attributes,
    }

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "blueprint_sha256": blueprint_sha256,
        "parsed": parsed,
    }


# ---------------------------------------------------------------------------
# Live Database Resolution, Preview, Transactional Creation & Markdown Export
# ---------------------------------------------------------------------------

def _resolve_sprite_config(company, sprite_spec: dict[str, Any] | None, dept_id: str, errors: list[str]) -> dict[str, Any]:
    sets_list = company.list_sprite_sets().get("sprite_sets", [])
    by_id = {s["id"]: s for s in sets_list}
    d_set, d_body, d_pal = _DEPT_SPRITE_DEFAULTS.get(dept_id, ("default", "round", "cosmic"))
    if d_set not in by_id and sets_list:
        d_set = sets_list[0]["id"]

    if not sprite_spec:
        spec = by_id.get(d_set) or (sets_list[0] if sets_list else {"id": "default", "body": ["round"], "allowed_palettes": ["cosmic"], "layers": {}})
        body = d_body if d_body in spec["body"] else spec["body"][0]
        pal = d_pal if d_pal in spec["allowed_palettes"] else spec["allowed_palettes"][0]
        return {"sprite_set": spec["id"], "body": body, "palette": pal, "accessories": {}}

    chosen_set = sprite_spec.get("sprite_set") or d_set
    if chosen_set not in by_id:
        errors.append(
            f"Unknown sprite.sprite_set {chosen_set!r} (valid: {', '.join(sorted(by_id))})"
        )
        return {"sprite_set": d_set, "body": d_body, "palette": d_pal, "accessories": {}}

    spec = by_id[chosen_set]
    chosen_body = sprite_spec.get("body")
    if chosen_body is not None:
        if chosen_body not in spec["body"]:
            errors.append(
                f"Invalid sprite.body {chosen_body!r} for sprite_set {chosen_set!r} "
                f"(valid: {', '.join(spec['body'])})"
            )
            chosen_body = spec["body"][0]
    else:
        chosen_body = d_body if d_body in spec["body"] else spec["body"][0]

    chosen_pal = sprite_spec.get("palette")
    if chosen_pal is not None:
        if chosen_pal not in spec["allowed_palettes"]:
            errors.append(
                f"Invalid sprite.palette {chosen_pal!r} for sprite_set {chosen_set!r} "
                f"(valid: {', '.join(spec['allowed_palettes'])})"
            )
            chosen_pal = spec["allowed_palettes"][0]
    else:
        chosen_pal = d_pal if d_pal in spec["allowed_palettes"] else spec["allowed_palettes"][0]

    raw_acc = sprite_spec.get("accessories") or {}
    # Allow explicit "none" / null to mean omitted accessory layer
    if isinstance(raw_acc, dict):
        raw_acc = {
            k: v for k, v in raw_acc.items()
            if v is not None and str(v).strip().lower() not in ("", "none")
        }
    try:
        validated_acc = company._validate_sprite_accessories(spec["layers"], raw_acc)
    except ValueError as exc:
        errors.append(f"Invalid sprite.accessories: {exc}")
        validated_acc = {}

    return {
        "sprite_set": chosen_set,
        "body": chosen_body,
        "palette": chosen_pal,
        "accessories": validated_acc,
    }


def _resolve_career_level(company, dept_id: str, requested_level: Any, errors: list[str]) -> dict[str, Any] | None:
    company.seed_career_ladders()
    rows = [
        dict(r)
        for r in company.db.execute(
            "SELECT * FROM career_levels WHERE department_id=? ORDER BY level_index, id",
            (dept_id,),
        )
    ]
    if not rows:
        rows = [
            dict(r)
            for r in company.db.execute(
                "SELECT * FROM career_levels WHERE department_id IS NULL ORDER BY level_index, id"
            )
        ]
    if requested_level is None:
        return rows[0] if rows else None

    if isinstance(requested_level, int):
        for r in rows:
            if int(r["level_index"]) == requested_level:
                return r
        valid_idxs = [str(r["level_index"]) for r in rows]
        errors.append(
            f"career_level {requested_level} not found on {dept_id} career ladder "
            f"(available levels: {', '.join(valid_idxs) or 'none'})"
        )
        return None

    req_str = str(requested_level).strip()
    if req_str.isdigit():
        return _resolve_career_level(company, dept_id, int(req_str), errors)
    for r in rows:
        if r["id"] == req_str or str(r["title"]).lower() == req_str.lower():
            return r
    errors.append(f"career_level {req_str!r} not found on {dept_id} career ladder")
    return None


def _ensure_departments_seeded(company) -> None:
    if not company.db.execute("SELECT 1 FROM departments LIMIT 1").fetchone():
        dept_file = Path(__file__).resolve().parents[1] / "config" / "departments.json"
        if dept_file.is_file():
            company.seed_catalog(dept_file)


def preview_custom_worker(
    company,
    markdown_text: str,
    *,
    sprite_image_bytes: bytes | None = None,
    sprite_image_base64: str | None = None,
    sprite_filename: str | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate a .md blueprint + optional sprite image against live DB state without writing."""
    _ensure_departments_seeded(company)
    result = parse_worker_markdown(markdown_text, overrides=overrides)
    errors = list(result["errors"])
    warnings = list(result["warnings"])
    parsed = dict(result["parsed"])
    blueprint_sha256 = result["blueprint_sha256"]

    # Validate optional sprite image bytes/base64
    validated_image: dict[str, Any] | None = None
    sprite_meta: dict[str, Any] | None = None
    if sprite_image_bytes is not None:
        try:
            validated_image = validate_sprite_image(sprite_image_bytes, filename=sprite_filename)
        except ValueError as exc:
            errors.append(str(exc))
    elif sprite_image_base64 is not None and str(sprite_image_base64).strip():
        try:
            validated_image = decode_sprite_image_base64(sprite_image_base64, filename=sprite_filename)
        except ValueError as exc:
            errors.append(str(exc))
    elif parsed.get("sprite") and parsed["sprite"].get("image"):
        warnings.append(
            f"Blueprint references sprite image '{parsed['sprite']['image']}', "
            "but no image file was uploaded — layered sprite fallback will be used until uploaded."
        )

    dept_id = parsed.get("department") or ""
    dept_row = None
    if dept_id:
        dept_row = company.db.execute(
            "SELECT id, name, head_title, status FROM departments WHERE id=?",
            (dept_id,),
        ).fetchone()
        if not dept_row:
            active_depts = [
                r["id"]
                for r in company.db.execute(
                    "SELECT id FROM departments WHERE status != 'retired' ORDER BY display_order, id"
                )
            ]
            errors.append(
                f"Unknown department {dept_id!r} (valid departments: {', '.join(active_depts)})"
            )
        elif dept_row["status"] == "retired":
            errors.append(f"Department {dept_id!r} is retired and cannot accept new workers")

    # Validate additional_positions departments
    for ap in parsed.get("additional_positions") or []:
        ap_dept = ap.split(":", 1)[0]
        ap_row = company.db.execute(
            "SELECT id, status FROM departments WHERE id=?", (ap_dept,)
        ).fetchone()
        if not ap_row or ap_row["status"] == "retired":
            errors.append(f"additional_positions references unavailable department {ap_dept!r} ({ap})")

    # Resolve unique employee_id
    employee_id = parsed.get("employee_id") or ""
    if employee_id:
        exists = company.db.execute("SELECT 1 FROM employees WHERE id=?", (employee_id,)).fetchone()
        if exists:
            if parsed.get("explicit_id"):
                errors.append(f"Employee id {employee_id!r} already exists")
            else:
                base = employee_id[:52]
                employee_id = f"{base}-{uuid.uuid4().hex[:5]}"

    # Validate career level
    resolved_level = None
    if dept_row:
        resolved_level = _resolve_career_level(company, dept_id, parsed.get("career_level"), errors)

    # Validate model_profile if specified
    resolved_model = None
    req_model = parsed.get("model_profile")
    if req_model:
        mrow = company.db.execute(
            "SELECT id, enabled, body FROM model_profiles WHERE id=?", (req_model,)
        ).fetchone()
        if not mrow:
            known = [r["id"] for r in company.db.execute("SELECT id FROM model_profiles ORDER BY id")]
            errors.append(
                f"Unknown model_profile {req_model!r} (configured profiles: {', '.join(known) or 'none'})"
            )
        else:
            resolved_model = {"id": mrow["id"], "enabled": bool(mrow["enabled"])}
            if not mrow["enabled"]:
                warnings.append(f"model_profile '{req_model}' is currently disabled in Settings.")

    # Resolve layered sprite config
    resolved_sprite = _resolve_sprite_config(company, parsed.get("sprite"), dept_id or "default", errors)

    # Resolve HQ room
    room_row = (
        company.db.execute(
            "SELECT id, label FROM floorplan_rooms WHERE department_id=? LIMIT 1", (dept_id,)
        ).fetchone()
        if dept_id
        else None
    )

    if validated_image:
        sprite_meta = {
            "filename": validated_image["filename"],
            "mime_type": validated_image["mime_type"],
            "width": validated_image["width"],
            "height": validated_image["height"],
            "size_bytes": validated_image["size_bytes"],
            "sha256": validated_image["sha256"],
        }

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "blueprint_sha256": blueprint_sha256,
        "parsed": parsed,
        "sprite_image_meta": sprite_meta,
        "resolved": {
            "employee_id": employee_id,
            "department_id": dept_id,
            "department_name": dept_row["name"] if dept_row else None,
            "position_id": parsed.get("position_id"),
            "additional_positions": parsed.get("additional_positions") or [],
            "assign_as_head": bool(parsed.get("assign_as_head")),
            "career_level": resolved_level,
            "model_profile": resolved_model,
            "sprite": resolved_sprite,
            "room_id": room_row["id"] if room_row else None,
            "room_label": room_row["label"] if room_row else None,
        },
        "_validated_image": validated_image,
    }


def create_custom_worker(
    company,
    actor: str,
    markdown_text: str,
    *,
    sprite_image_bytes: bytes | None = None,
    sprite_image_base64: str | None = None,
    sprite_filename: str | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Atomically create a fully developed custom worker from a .md blueprint + optional sprite image."""
    company._hr_or_ceo(actor)

    check = preview_custom_worker(
        company,
        markdown_text,
        sprite_image_bytes=sprite_image_bytes,
        sprite_image_base64=sprite_image_base64,
        sprite_filename=sprite_filename,
        overrides=overrides,
    )
    if not check["valid"]:
        raise ValueError("; ".join(check["errors"]))

    parsed = check["parsed"]
    resolved = check["resolved"]
    validated_image = check["_validated_image"]
    employee_id = resolved["employee_id"]
    dept_id = resolved["department_id"]
    pos_id = resolved["position_id"]
    role_title = parsed["title"]
    model_profile = parsed.get("model_profile")

    # Enforce model assignment authority BEFORE writing anything (fail closed)
    if model_profile:
        company._ceo_or_admin_companion(actor)

    attributes: dict[str, Any] = {
        "employee_type": parsed.get("employee_type", "ai"),
        "is_human": parsed.get("employee_type", "ai") == "human",
        "seniority": parsed["seniority"],
        "personality_traits": parsed["personality_traits"],
        "skills": parsed["skills"],
        "communication_style": parsed["communication_style"],
        "work_style": parsed["work_style"],
        "responsibilities": parsed["responsibilities"],
        "operating_guidelines": parsed["operating_guidelines"],
        "decision_principles": parsed["decision_principles"],
        "tools": parsed["tools"],
        "tags": parsed["tags"],
        "voice": parsed["voice"],
        "custom_attributes": parsed["custom_attributes"],
        "blueprint_format_version": BLUEPRINT_FORMAT_VERSION,
        "blueprint_sha256": check["blueprint_sha256"],
        "created_from": "markdown_blueprint",
    }

    goals_created: list[dict[str, Any]] = []
    sprite_image_saved: dict[str, Any] | None = None
    model_assignment_id: str | None = None

    with company.tx():
        # Ensure department seat and primary position
        company.ensure_department_seat(dept_id)
        if not company.db.execute("SELECT 1 FROM positions WHERE id=?", (pos_id,)).fetchone():
            company.create_position(actor, department_id=dept_id, title=role_title)

        # Ensure any additional positions exist
        for ap in resolved["additional_positions"]:
            ap_dept, ap_title = ap.split(":", 1)
            company.ensure_department_seat(ap_dept)
            if not company.db.execute("SELECT 1 FROM positions WHERE id=?", (ap,)).fetchone():
                company.create_position(actor, department_id=ap_dept, title=ap_title.strip())

        # Hire employee (also assigns entry career level + starter training)
        company.hire_employee(
            actor,
            employee_id,
            pos_id,
            parsed["display_name"],
            attributes,
            parsed["background"],
        )

        # Override career level if blueprint specified a specific level on the ladder
        target_level = resolved.get("career_level")
        if target_level:
            company.db.execute(
                """INSERT INTO employee_levels(employee_id, level_id, effective_at, set_by)
                   VALUES(?,?,?,?)
                   ON CONFLICT(employee_id) DO UPDATE SET
                     level_id=excluded.level_id,
                     effective_at=excluded.effective_at,
                     set_by=excluded.set_by""",
                (employee_id, target_level["id"], now().isoformat(), actor),
            )

        # Persist complete worker profile
        company.update_worker_profile(
            actor,
            employee_id,
            display_name=parsed["display_name"],
            headline=parsed["headline"],
            viewpoint=parsed["viewpoint"],
            strengths=parsed["strengths"],
            growth_focus=parsed["growth_focus"],
            background=parsed["background"],
            attributes=attributes,
        )

        # Persist layered SVG/3D sprite configuration
        sp = resolved["sprite"]
        company.set_worker_sprite(
            actor,
            employee_id,
            sprite_set=sp["sprite_set"],
            body=sp["body"],
            palette=sp["palette"],
            accessories=sp["accessories"],
        )

        # Persist validated custom sprite image BLOB if supplied
        if validated_image is not None:
            sprite_image_saved = company.set_worker_sprite_image(
                actor,
                employee_id,
                validated_image["bytes"],
                filename=validated_image["filename"],
            )

        # Assign primary and additional positions + optional head appointment
        company.assign_position(actor, pos_id, employee_id)
        for ap in resolved["additional_positions"]:
            company.assign_position(actor, ap, employee_id)
        if resolved["assign_as_head"]:
            company.appoint_head(actor, dept_id, employee_id)

        # Optional direct model profile pin
        if model_profile:
            model_assignment_id = company.assign_model(actor, "employee", employee_id, model_profile)

        # Optional initial performance goals
        for g in parsed.get("goals") or []:
            goals_created.append(
                company.set_performance_goal(actor, employee_id, g["title"], g["target"], g["period"])
            )

        company._event(
            "worker.custom_blueprint_created",
            {
                "employee_id": employee_id,
                "display_name": parsed["display_name"],
                "department_id": dept_id,
                "position_id": pos_id,
                "additional_positions": resolved["additional_positions"],
                "assign_as_head": resolved["assign_as_head"],
                "career_level_id": target_level["id"] if target_level else None,
                "model_profile": model_profile,
                "blueprint_sha256": check["blueprint_sha256"],
                "sprite_image_sha256": sprite_image_saved["sha256"] if sprite_image_saved else None,
                "goals_count": len(goals_created),
            },
            actor_id=actor,
        )

    return {
        "employee_id": employee_id,
        "room_id": resolved["room_id"],
        "blueprint_sha256": check["blueprint_sha256"],
        "sprite_image": sprite_image_saved,
        "model_assignment_id": model_assignment_id,
        "goals_created": goals_created,
        "warnings": check["warnings"],
        "worker_card": company.worker_card(employee_id),
    }


# ---------------------------------------------------------------------------
# Template & Round-Trip Markdown Exporter
# ---------------------------------------------------------------------------

def _yaml_quote(value: str) -> str:
    s = str(value or "")
    if not s or any(ch in s for ch in (":", "#", "\n", '"', "'", "[", "]", "{", "}", ",")) or s != s.strip():
        return json.dumps(s, ensure_ascii=False)
    if s.lower() in ("true", "false", "null", "~") or re.fullmatch(r"-?\d+(?:\.\d+)?", s):
        return json.dumps(s, ensure_ascii=False)
    return s


def export_worker_markdown(company, employee_id: str) -> str:
    """Serialize any persisted FS-Corporation employee back to the canonical v1 .md blueprint format."""
    card = company.worker_card(employee_id)
    ident = card["identity"]
    attrs = ident.get("attributes") if isinstance(ident.get("attributes"), dict) else {}
    pos_id = str(ident.get("position_id") or "")
    dept_id, role_title = pos_id.split(":", 1) if ":" in pos_id else ("operations", "Specialist")

    seat = company.db.execute(
        "SELECT principal_id, status FROM department_seats WHERE department_id=?", (dept_id,)
    ).fetchone()
    is_head = bool(seat and seat["principal_id"] == employee_id and seat["status"] in ("active", "filled"))

    add_positions = [
        a["position_id"]
        for a in card.get("position_assignments") or []
        if a.get("position_id") and a["position_id"] != pos_id
    ]

    cur_level = (card.get("ladder") or {}).get("current_level")
    direct_model_row = company.db.execute(
        """SELECT profile_id FROM model_assignments
           WHERE scope_kind='employee' AND scope_id=?
           ORDER BY version DESC LIMIT 1""",
        (employee_id,),
    ).fetchone()
    direct_model = (direct_model_row["profile_id"] or "").strip() if direct_model_row else ""

    goals_rows = [
        dict(r)
        for r in company.db.execute(
            "SELECT title, target, period FROM performance_goals WHERE employee_id=? ORDER BY created_at LIMIT 6",
            (employee_id,),
        )
    ]

    lines: list[str] = ["---", f"format_version: {BLUEPRINT_FORMAT_VERSION}"]
    lines.append(f"id: {_yaml_quote(employee_id)}")
    lines.append(f"display_name: {_yaml_quote(ident['display_name'])}")
    lines.append(f"department: {_yaml_quote(dept_id)}")
    lines.append(f"title: {_yaml_quote(role_title)}")
    lines.append(f"assign_as_head: {'true' if is_head else 'false'}")
    if card.get("employee_type") == "human" or attrs.get("employee_type") == "human":
        lines.append("employee_type: human")
    if add_positions:
        lines.append("additional_positions:")
        for ap in add_positions:
            lines.append(f"  - {_yaml_quote(ap)}")
    lines.append(f"seniority: {_yaml_quote(str(attrs.get('seniority') or 'mid'))}")
    if cur_level and cur_level.get("level_index"):
        lines.append(f"career_level: {int(cur_level['level_index'])}")
    if ident.get("headline"):
        lines.append(f"headline: {_yaml_quote(ident['headline'])}")
    if attrs.get("communication_style"):
        lines.append(f"communication_style: {_yaml_quote(attrs['communication_style'])}")
    if attrs.get("work_style"):
        lines.append(f"work_style: {_yaml_quote(attrs['work_style'])}")
    if direct_model:
        lines.append(f"model_profile: {_yaml_quote(direct_model)}")
    if ident.get("growth_focus"):
        lines.append(f"growth_focus: {_yaml_quote(ident['growth_focus'])}")

    def emit_list(key: str, vals: list[str]):
        if vals:
            lines.append(f"{key}:")
            for item in vals:
                lines.append(f"  - {_yaml_quote(item)}")

    emit_list("personality_traits", card.get("personality_traits") or [])
    emit_list("skills", card.get("custom_skills") or [])
    emit_list("strengths", card.get("strengths") or [])
    emit_list("tools", attrs.get("tools") or [])
    emit_list("tags", attrs.get("tags") or [])

    sp = card.get("sprite")
    if isinstance(sp, dict):
        lines.append("sprite:")
        if sp.get("sprite_set"):
            lines.append(f"  sprite_set: {_yaml_quote(sp['sprite_set'])}")
        if sp.get("body"):
            lines.append(f"  body: {_yaml_quote(sp['body'])}")
        if sp.get("palette"):
            lines.append(f"  palette: {_yaml_quote(sp['palette'])}")
        acc = sp.get("accessories")
        if isinstance(acc, dict) and acc:
            lines.append("  accessories:")
            for lk, lv in acc.items():
                if isinstance(lv, list):
                    lines.append(f"    {lk}: [{', '.join(_yaml_quote(x) for x in lv)}]")
                else:
                    lines.append(f"    {lk}: {_yaml_quote(str(lv))}")
        if isinstance(sp.get("custom_image"), dict) and sp["custom_image"].get("filename"):
            lines.append(f"  image: {_yaml_quote(sp['custom_image']['filename'])}")

    voice = attrs.get("voice") if isinstance(attrs.get("voice"), dict) else {}
    if voice:
        lines.append("voice:")
        for vk in ("register", "pitch", "rate", "voice_hint"):
            if vk in voice and voice[vk] is not None:
                val = voice[vk]
                lines.append(f"  {vk}: {val if isinstance(val, (int, float)) else _yaml_quote(str(val))}")

    custom_attrs = attrs.get("custom_attributes") if isinstance(attrs.get("custom_attributes"), dict) else {}
    if custom_attrs:
        lines.append("custom_attributes:")
        for ck, cv in custom_attrs.items():
            if isinstance(cv, bool):
                lines.append(f"  {ck}: {'true' if cv else 'false'}")
            elif isinstance(cv, (int, float)):
                lines.append(f"  {ck}: {cv}")
            elif cv is None:
                lines.append(f"  {ck}: null")
            else:
                lines.append(f"  {ck}: {_yaml_quote(str(cv))}")

    if goals_rows:
        lines.append("goals:")
        for g in goals_rows:
            lines.append(f"  - title: {_yaml_quote(g['title'])}")
            lines.append(f"    target: {int(g['target'])}")
            lines.append(f"    period: {_yaml_quote(g['period'])}")

    lines.append("---")
    lines.append("")
    lines.append(f"# {ident['display_name']}")
    lines.append("")
    lines.append("## Background")
    lines.append(str(ident.get("background") or "").strip())

    if ident.get("viewpoint"):
        lines.append("")
        lines.append("## Viewpoint")
        lines.append(str(ident["viewpoint"]).strip())

    for heading, key in (
        ("Responsibilities", "responsibilities"),
        ("Operating Guidelines", "operating_guidelines"),
        ("Decision Principles", "decision_principles"),
    ):
        vals = attrs.get(key) or []
        if vals:
            lines.append("")
            lines.append(f"## {heading}")
            for item in vals:
                lines.append(f"- {item}")

    lines.append("")
    return "\n".join(lines)


CANONICAL_TEMPLATE_MARKDOWN = """---
format_version: 1
# id: eng-maya-lin                  # Optional unique employee ID (lowercase letters/digits/-/_). Auto-generated if omitted.
display_name: Maya Lin
department: engineering             # Existing department ID (e.g. engineering, design, quality, operations, product, executive)
title: Principal Embedded Architect
assign_as_head: false               # Set true to appoint as Department Head
# additional_positions:             # Optional extra roles ("department:Title" or "Title" in same department)
#   - "quality:Firmware Reviewer"
seniority: principal                # junior | mid | senior | staff | principal | lead | executive
career_level: 3                     # Optional integer level index on the department ladder (1..N)
headline: Embedded systems architect specializing in deterministic real-time firmware
communication_style: Direct, concise, evidence-first
work_style: Systematic and test-driven
# model_profile:                    # Optional configured model profile ID to pin directly to this worker
personality_traits:
  - Analytical
  - Calm under pressure
  - Detail-oriented
  - Collaborative
skills:
  - Embedded C/C++
  - PCB bring-up
  - Deterministic state machines
  - DMX512 / RS-485
  - Automated hardware testing
strengths:
  - Root-cause diagnostics
  - Protocol reliability
  - Clean hardware abstraction
growth_focus: Cross-department manufacturing handoff and DFMA standards
tools:
  - oscilloscope-capture
  - hardware-in-loop-tests
  - git-diff-review
tags:
  - hardware
  - firmware
sprite:
  sprite_set: engineering           # default | executive | engineering | creative | quality | operations
  body: hoodie                      # Valid body for sprite_set
  palette: cosmic                   # Valid palette for sprite_set
  accessories:
    eyewear: glasses
    headwear: headset
    badge: architect
  image: maya-lin-sprite.png        # Optional PNG/WebP/JPEG sprite filename (upload alongside this .md file)
voice:
  register: female                  # female | male | neutral
  pitch: 1.04                       # 0.80 .. 1.24
  rate: 1.01                        # 0.85 .. 1.25
  voice_hint: Samantha              # Optional preferred OS SpeechSynthesis voice name substring
goals:
  - title: Ship deterministic firmware test baseline
    target: 3
    period: Q1 2027
custom_attributes:
  lab_bench: Bench-2
  timezone: America/Chicago
---

# Maya Lin

## Background
Maya has spent twelve years designing real-time embedded control systems, DMX lighting controllers, and industrial telemetry bridges. She focuses on fault-tolerant bootloaders, clean serial framing, and hardware-verified test benches.

## Viewpoint
Ship hardware and firmware that fail safely, verify every timing assumption on real silicon, and document every interface contract before writing drivers.

## Responsibilities
- Own firmware architecture, serial protocol timing, and hardware abstraction reviews.
- Write concrete verification plans before proposing production releases.
- Escalate missing hardware specs or safety questions to the CEO early.

## Operating Guidelines
- Always cite confirmed test runs, measurements, or file paths rather than guessing.
- Keep pull requests minimal, reversible, and covered by automated regression tests.

## Decision Principles
- Prefer deterministic state machines over ad-hoc timers.
- Fail closed on invalid sensor readings, stale approvals, or unverified pinouts.
"""


def worker_blueprint_template(company=None) -> dict[str, Any]:
    """Return the documented starter .md blueprint plus live company schema options."""
    departments: list[dict[str, Any]] = []
    sprite_sets: list[dict[str, Any]] = []
    model_profiles: list[dict[str, Any]] = []
    if company is not None:
        _ensure_departments_seeded(company)
        departments = [
            dict(r)
            for r in company.db.execute(
                """SELECT id, name, head_title, status
                   FROM departments WHERE status != 'retired'
                   ORDER BY display_order, name, id"""
            )
        ]
        sprite_sets = company.list_sprite_sets().get("sprite_sets", [])
        model_profiles = [
            {
                "id": p["id"],
                "enabled": bool(p.get("enabled")),
                "provider": (p.get("body") or {}).get("provider"),
                "model": (p.get("body") or {}).get("model"),
            }
            for p in company.list_model_profiles()
        ]
    return {
        "format_version": BLUEPRINT_FORMAT_VERSION,
        "filename": "custom-worker-template.md",
        "doc_path": "docs/27-custom-worker-format.md",
        "markdown": CANONICAL_TEMPLATE_MARKDOWN,
        "sprite_requirements": {
            "accepted_formats": ["image/png", "image/webp", "image/jpeg"],
            "max_size_bytes": MAX_SPRITE_IMAGE_BYTES,
            "min_dimension_px": MIN_SPRITE_DIMENSION,
            "max_dimension_px": MAX_SPRITE_DIMENSION,
            "recommended": "Square transparent PNG or WebP (e.g. 256x256 or 512x512 px)",
        },
        "allowed_frontmatter_keys": sorted(ALLOWED_FRONTMATTER_KEYS),
        "valid_seniorities": sorted(VALID_SENIORITIES),
        "valid_voice_registers": sorted(VALID_VOICE_REGISTERS),
        "departments": departments,
        "sprite_sets": sprite_sets,
        "model_profiles": model_profiles,
    }
