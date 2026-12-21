"""Pure-stdlib cosmic-glass icon and installer artwork generator (.png, .icns, .ico, .bmp)."""
from __future__ import annotations

import math
import shutil
import struct
import subprocess
import zlib
from pathlib import Path


def _clamp(v: float, lo: float = 0.0, hi: float = 255.0) -> int:
    return int(max(lo, min(hi, round(v))))


def _blend(dst: tuple[int, int, int, int], src: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    sa = src[3] / 255.0
    da = dst[3] / 255.0
    oa = sa + da * (1.0 - sa)
    if oa <= 1e-6:
        return (0, 0, 0, 0)
    r = (src[0] * sa + dst[0] * da * (1.0 - sa)) / oa
    g = (src[1] * sa + dst[1] * da * (1.0 - sa)) / oa
    b = (src[2] * sa + dst[2] * da * (1.0 - sa)) / oa
    return (_clamp(r), _clamp(g), _clamp(b), _clamp(oa * 255.0))


def _point_in_poly(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _dist_seg(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    if denom <= 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def encode_png(width: int, height: int, rgba: bytearray) -> bytes:
    """Encode an RGBA bytearray as a valid 8-bit PNG."""
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        start = y * stride
        raw.extend(rgba[start : start + stride])

    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), level=6))
        + chunk(b"IEND", b"")
    )


def encode_bmp_24(width: int, height: int, rgba: bytearray) -> bytes:
    """Encode RGBA buffer as an uncompressed 24-bit Windows BMP (for NSIS Modern UI)."""
    row_bytes = width * 3
    pad = (4 - (row_bytes % 4)) % 4
    pixel_data = bytearray()
    for y in range(height - 1, -1, -1):
        base = y * width * 4
        for x in range(width):
            i = base + x * 4
            pixel_data.extend((rgba[i + 2], rgba[i + 1], rgba[i]))  # BGR
        if pad:
            pixel_data.extend(b"\x00" * pad)
    file_size = 14 + 40 + len(pixel_data)
    bfh = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, 54)
    bih = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 24, 0, len(pixel_data), 2835, 2835, 0, 0)
    return bfh + bih + bytes(pixel_data)


def render_app_icon_rgba(size: int) -> bytearray:
    """Render the FS-Corporation cosmic-glass isometric headquarters cube icon."""
    buf = bytearray(size * size * 4)
    cx = (size - 1) / 2.0
    cy = (size - 1) / 2.0
    half = size * 0.45
    radius = size * 0.11

    # Isometric headquarters cube vertices (normalized around center)
    s = size * 0.285
    dx = s * 0.88
    dy = s * 0.50
    top_v = (cx, cy - s * 1.02)
    left_v = (cx - dx, cy - dy * 0.92)
    right_v = (cx + dx, cy - dy * 0.92)
    mid_v = (cx, cy + dy * 0.08)
    bleft_v = (cx - dx, cy + dy * 1.02)
    bright_v = (cx + dx, cy + dy * 1.02)
    bot_v = (cx, cy + s * 1.02)

    face_top = [top_v, right_v, mid_v, left_v]
    face_left = [left_v, mid_v, bot_v, bleft_v]
    face_right = [mid_v, right_v, bright_v, bot_v]
    edges = [
        (top_v, right_v), (right_v, bright_v), (bright_v, bot_v),
        (bot_v, bleft_v), (bleft_v, left_v), (left_v, top_v),
        (left_v, mid_v), (right_v, mid_v), (mid_v, bot_v),
    ]
    edge_w = max(1.0, size * 0.017)

    # Inner executive turret roof
    ts = s * 0.42
    tdx, tdy = ts * 0.88, ts * 0.50
    t_cy = cy - s * 0.50
    turret_top = [
        (cx, t_cy - ts * 0.65),
        (cx + tdx, t_cy - tdy * 0.25),
        (cx, t_cy + tdy * 0.40),
        (cx - tdx, t_cy - tdy * 0.25),
    ]

    # Aurora beacon dot at top vertex
    beacon = (cx, cy - s * 1.02)
    beacon_r = max(1.8, size * 0.042)

    for y in range(size):
        ny = (y - cy) / max(1.0, size)
        for x in range(size):
            nx = (x - cx) / max(1.0, size)
            # Rounded squircle mask
            qx = max(abs(x - cx) - (half - radius), 0.0)
            qy = max(abs(y - cy) - (half - radius), 0.0)
            sdf = math.hypot(qx, qy) - radius
            if sdf > 1.0:
                continue
            alpha = _clamp((1.0 - max(0.0, sdf)) * 255.0)

            # Deep cosmic midnight radial backdrop
            rad = math.hypot(nx + 0.16, ny + 0.22)
            glow = max(0.0, 1.0 - rad * 1.45)
            uv_glow = max(0.0, 1.0 - math.hypot(nx - 0.25, ny - 0.24) * 1.65)
            r = 8 + glow * 26 + uv_glow * 30
            g = 13 + glow * 44 + uv_glow * 18
            b = 26 + glow * 88 + uv_glow * 64
            px = (_clamp(r), _clamp(g), _clamp(b), alpha)

            # Subtle glass border inside rounded rect
            if -max(1.4, size * 0.020) < sdf < 0.0:
                px = _blend(px, (125, 180, 255, 86))

            # Isometric cube faces
            if _point_in_poly(x, y, face_top):
                shade = max(0.0, 1.0 - abs(nx) * 1.4)
                px = _blend(px, (_clamp(52 + 34 * shade), _clamp(124 + 54 * shade), _clamp(235 + 20 * shade), 235))
            elif _point_in_poly(x, y, face_left):
                px = _blend(px, (24, 52, 112, 240))
            elif _point_in_poly(x, y, face_right):
                px = _blend(px, (46, 36, 118, 240))

            if _point_in_poly(x, y, turret_top):
                px = _blend(px, (116, 210, 255, 220))

            # Crisp glass cube edges
            min_e = min(_dist_seg(x, y, a[0], a[1], b[0], b[1]) for a, b in edges)
            if min_e < edge_w:
                ea = _clamp((1.0 - min_e / edge_w) * 210)
                px = _blend(px, (186, 224, 255, ea))

            # Aurora emerald status beacon
            bd = math.hypot(x - beacon[0], y - beacon[1])
            if bd < beacon_r * 2.2:
                ga = _clamp(max(0.0, 1.0 - bd / (beacon_r * 2.2)) * 130)
                px = _blend(px, (52, 211, 153, ga))
            if bd < beacon_r:
                px = _blend(px, (110, 245, 195, 255))

            idx = (y * size + x) * 4
            buf[idx : idx + 4] = bytes(px)
    return buf


def render_api_manager_icon_rgba(size: int) -> bytearray:
    """Render a distinct cosmic emerald-and-gold API Key + Model Hub icon for API Manager."""
    buf = bytearray(size * size * 4)
    cx = (size - 1) / 2.0
    cy = (size - 1) / 2.0
    half = size * 0.45
    radius = size * 0.11

    # Key geometry rotated along a crisp -38° diagonal (bow bottom-left, teeth top-right)
    bow_x = cx - size * 0.145
    bow_y = cy + size * 0.135
    bow_r_outer = size * 0.155
    bow_r_inner = size * 0.068

    # Unit vector along key shaft (up-right) and perpendicular (down-right for teeth)
    ang = math.radians(-38.0)
    ux, uy = math.cos(ang), math.sin(ang)
    px_dir, py_dir = -uy, ux  # perpendicular down-right

    shaft_start = (bow_x + ux * (bow_r_outer * 0.80), bow_y + uy * (bow_r_outer * 0.80))
    shaft_len = size * 0.34
    shaft_end = (shaft_start[0] + ux * shaft_len, shaft_start[1] + uy * shaft_len)
    shaft_w = max(1.6, size * 0.048)

    # Two precision key teeth jutting down-right near tip
    t1_base = (shaft_start[0] + ux * (shaft_len * 0.64), shaft_start[1] + uy * (shaft_len * 0.64))
    t1_tip = (t1_base[0] + px_dir * (size * 0.095), t1_base[1] + py_dir * (size * 0.095))
    t2_base = (shaft_start[0] + ux * (shaft_len * 0.90), shaft_start[1] + uy * (shaft_len * 0.90))
    t2_tip = (t2_base[0] + px_dir * (size * 0.120), t2_base[1] + py_dir * (size * 0.120))
    tooth_w = max(1.4, size * 0.042)

    # Subtle neural routing hub nodes & traces in upper-left & lower-right corners
    hub_nodes = [
        (cx - size * 0.24, cy - size * 0.22),
        (cx - size * 0.08, cy - size * 0.26),
        (cx + size * 0.24, cy + size * 0.22),
    ]
    hub_links = [
        (hub_nodes[0], hub_nodes[1]),
        (hub_nodes[1], (cx + size * 0.01, cy - size * 0.10)),
        (hub_nodes[2], (cx + size * 0.12, cy + size * 0.08)),
    ]
    node_r = max(1.5, size * 0.036)
    link_w = max(1.0, size * 0.016)

    for y in range(size):
        ny = (y - cy) / max(1.0, size)
        for x in range(size):
            nx = (x - cx) / max(1.0, size)
            qx = max(abs(x - cx) - (half - radius), 0.0)
            qy = max(abs(y - cy) - (half - radius), 0.0)
            sdf = math.hypot(qx, qy) - radius
            if sdf > 1.0:
                continue
            alpha = _clamp((1.0 - max(0.0, sdf)) * 255.0)

            # Distinct deep emerald-teal + warm amber radial cosmic backdrop
            teal_glow = max(0.0, 1.0 - math.hypot(nx + 0.20, ny + 0.22) * 1.45)
            gold_glow = max(0.0, 1.0 - math.hypot(nx - 0.18, ny - 0.16) * 1.50)
            r = 7 + teal_glow * 12 + gold_glow * 54
            g = 22 + teal_glow * 74 + gold_glow * 36
            b = 26 + teal_glow * 68 + gold_glow * 10
            px = (_clamp(r), _clamp(g), _clamp(b), alpha)

            # Crisp emerald-gold inner glass rim
            if -max(1.5, size * 0.022) < sdf < 0.0:
                px = _blend(px, (52, 211, 153, 128))

            # Subtle routing circuit traces
            min_l = min(_dist_seg(x, y, a[0], a[1], b[0], b[1]) for a, b in hub_links)
            if min_l < link_w:
                la = _clamp((1.0 - min_l / link_w) * 145)
                px = _blend(px, (45, 212, 191, la))

            for hx, hy in hub_nodes:
                hd = math.hypot(x - hx, y - hy)
                if hd < node_r * 2.1:
                    ga = _clamp(max(0.0, 1.0 - hd / (node_r * 2.1)) * 120)
                    px = _blend(px, (52, 211, 153, ga))
                if hd < node_r:
                    px = _blend(px, (167, 243, 208, 255))

            # Master API Key (gold-amber metallic gradient with crisp highlights)
            d_bow = math.hypot(x - bow_x, y - bow_y)
            in_bow_ring = bow_r_inner <= d_bow <= bow_r_outer
            d_shaft = _dist_seg(x, y, shaft_start[0], shaft_start[1], shaft_end[0], shaft_end[1])
            d_t1 = _dist_seg(x, y, t1_base[0], t1_base[1], t1_tip[0], t1_tip[1])
            d_t2 = _dist_seg(x, y, t2_base[0], t2_base[1], t2_tip[0], t2_tip[1])

            # Soft golden halo behind key
            key_dist = min(abs(d_bow - (bow_r_outer + bow_r_inner) * 0.5), d_shaft, d_t1, d_t2)
            halo_r = size * 0.12
            if key_dist < halo_r:
                ha = _clamp((1.0 - key_dist / halo_r) * 72)
                px = _blend(px, (251, 191, 36, ha))

            on_key = in_bow_ring or (d_shaft <= shaft_w) or (d_t1 <= tooth_w) or (d_t2 <= tooth_w)
            if on_key:
                # Diagonal metallic sheen across key surface
                sheen = max(0.0, min(1.0, 0.55 - (nx + ny) * 0.85))
                kr = _clamp(218 + 37 * sheen)
                kg = _clamp(146 + 86 * sheen)
                kb = _clamp(24 + 92 * sheen)
                px = _blend(px, (kr, kg, kb, 255))
            elif d_bow < bow_r_inner:
                # Crisp dark-emerald core inside key bow ring
                px = _blend(px, (8, 28, 34, 210))
                if bow_r_inner - d_bow < max(1.0, size * 0.015):
                    px = _blend(px, (254, 240, 138, 175))

            idx = (y * size + x) * 4
            buf[idx : idx + 4] = bytes(px)
    return buf


def render_nsis_banner_bmp(width: int, height: int, vertical: bool) -> bytes:
    """Render a crisp cosmic-glass BMP banner for NSIS Modern UI 2."""
    buf = bytearray(width * height * 4)
    for y in range(height):
        ny = y / max(1, height - 1)
        for x in range(width):
            nx = x / max(1, width - 1)
            if vertical:
                glow = max(0.0, 1.0 - math.hypot(nx - 0.35, ny - 0.25) * 1.35)
                uv = max(0.0, 1.0 - math.hypot(nx - 0.85, ny - 0.80) * 1.45)
            else:
                glow = max(0.0, 1.0 - math.hypot(nx - 0.80, ny - 0.50) * 1.50)
                uv = max(0.0, 1.0 - math.hypot(nx - 0.20, ny - 0.50) * 1.60)
            r = _clamp(9 + glow * 34 + uv * 28)
            g = _clamp(14 + glow * 58 + uv * 18)
            b = _clamp(28 + glow * 106 + uv * 68)
            # Subtle cosmic horizon grid
            if (x % 24 == 0 or y % 24 == 0) and (x > 2 and y > 2):
                r, g, b = _clamp(r + 12), _clamp(g + 18), _clamp(b + 30)
            i = (y * width + x) * 4
            buf[i : i + 4] = bytes((r, g, b, 255))

    # Stamp a mini app icon onto the banner
    icon_sz = 72 if vertical else 40
    icon = render_app_icon_rgba(icon_sz)
    ox = (width - icon_sz) // 2 if vertical else width - icon_sz - 10
    oy = 36 if vertical else (height - icon_sz) // 2
    for iy in range(icon_sz):
        ty = oy + iy
        if not (0 <= ty < height):
            continue
        for ix in range(icon_sz):
            tx = ox + ix
            if not (0 <= tx < width):
                continue
            si = (iy * icon_sz + ix) * 4
            di = (ty * width + tx) * 4
            blended = _blend(
                (buf[di], buf[di + 1], buf[di + 2], buf[di + 3]),
                (icon[si], icon[si + 1], icon[si + 2], icon[si + 3]),
            )
            buf[di : di + 4] = bytes(blended)
    return encode_bmp_24(width, height, buf)


def build_ico(
    dest_ico: Path,
    sizes: tuple[int, ...] = (16, 32, 48, 64, 128, 256),
    renderer=render_app_icon_rgba,
) -> Path:
    """Build a multi-resolution PNG-in-ICO Windows icon."""
    frames: list[tuple[int, bytes]] = []
    for sz in sizes:
        frames.append((sz, encode_png(sz, sz, renderer(sz))))
    header = struct.pack("<HHH", 0, 1, len(frames))
    entries = bytearray()
    offset = 6 + 16 * len(frames)
    for sz, png in frames:
        dim = 0 if sz >= 256 else sz
        entries.extend(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset))
        offset += len(png)
    dest_ico.parent.mkdir(parents=True, exist_ok=True)
    dest_ico.write_bytes(header + bytes(entries) + b"".join(png for _, png in frames))
    return dest_ico


def build_icns(
    dest_icns: Path,
    work_dir: Path,
    renderer=render_app_icon_rgba,
    iconset_name: str = "FS-Corporation.iconset",
) -> Path:
    """Build a macOS .icns bundle using macOS iconutil."""
    iconset = work_dir / iconset_name
    if iconset.exists():
        shutil.rmtree(iconset)
    iconset.mkdir(parents=True, exist_ok=True)
    specs = [
        ("icon_16x16.png", 16),
        ("icon_16x16@2x.png", 32),
        ("icon_32x32.png", 32),
        ("icon_32x32@2x.png", 64),
        ("icon_128x128.png", 128),
        ("icon_128x128@2x.png", 256),
        ("icon_256x256.png", 256),
        ("icon_256x256@2x.png", 512),
        ("icon_512x512.png", 512),
    ]
    cache: dict[int, bytes] = {}
    for filename, sz in specs:
        if sz not in cache:
            cache[sz] = encode_png(sz, sz, renderer(sz))
        (iconset / filename).write_bytes(cache[sz])
    dest_icns.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(dest_icns)], check=True)
    shutil.rmtree(iconset, ignore_errors=True)
    return dest_icns


def build_all_artwork(out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ico = build_ico(out_dir / "FS-Corporation.ico", renderer=render_app_icon_rgba)
    api_ico = build_ico(out_dir / "API-Manager.ico", renderer=render_api_manager_icon_rgba)
    header_bmp = out_dir / "nsis-header.bmp"
    header_bmp.write_bytes(render_nsis_banner_bmp(150, 57, vertical=False))
    wizard_bmp = out_dir / "nsis-wizard.bmp"
    wizard_bmp.write_bytes(render_nsis_banner_bmp(164, 314, vertical=True))
    result = {
        "ico": ico,
        "api_manager_ico": api_ico,
        "header_bmp": header_bmp,
        "wizard_bmp": wizard_bmp,
    }
    if shutil.which("iconutil"):
        result["icns"] = build_icns(
            out_dir / "FS-Corporation.icns",
            out_dir,
            renderer=render_app_icon_rgba,
            iconset_name="FS-Corporation.iconset",
        )
        result["api_manager_icns"] = build_icns(
            out_dir / "API-Manager.icns",
            out_dir,
            renderer=render_api_manager_icon_rgba,
            iconset_name="API-Manager.iconset",
        )
    return result
