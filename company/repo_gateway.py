"""Only this gateway may deliver an approved department revision to main."""
import base64
import os
from pathlib import Path
import re
import subprocess
import tempfile

from . import github_app, github_pat
from .local_drive import get_registered_local_project
from .local_repos import local_repos_root

MAIN = "refs/heads/main"
LIMIT = 48_000
_SKIP_FOLDER_DIRS = frozenset({
    ".git", "node_modules", ".venv", "venv", "__pycache__",
    "dist", "build", "target", ".next", ".nuxt", ".cache",
})


def git(directory, *args, data=b"", github=False, github_token=None):
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "DEVELOPER_DIR", "TMPDIR") if k in os.environ}
    use_https = bool(github or github_token)
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_ALLOW_PROTOCOL="https" if use_https else "file", GIT_NO_REPLACE_OBJECTS="1",
               GIT_AUTHOR_NAME="FS-Corporation", GIT_AUTHOR_EMAIL="review@fs-corporation.invalid",
               GIT_COMMITTER_NAME="FS-Corporation", GIT_COMMITTER_EMAIL="review@fs-corporation.invalid")
    if github_token:
        token = base64.b64encode(("x-access-token:" + github_token).encode()).decode()
        env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
                   GIT_CONFIG_VALUE_0="Authorization: Basic " + token)
    elif github:
        token = base64.b64encode(("x-access-token:" + github_app.installation_token()).encode()).decode()
        env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
                   GIT_CONFIG_VALUE_0="Authorization: Basic " + token)
    try:
        with tempfile.TemporaryDirectory() as home:
            env["HOME"] = home
            result = subprocess.run(
                ["git", "-C", str(directory), "-c", "core.hooksPath=" + home,
                 "-c", "core.fsmonitor=false", "-c", "protocol.ext.allow=never",
                 "-c", "http.followRedirects=false", "-c", "gc.auto=0",
                 "-c", "receive.denyCurrentBranch=updateInstead", *args],
                input=data, capture_output=True, env=env, timeout=90)
    except FileNotFoundError:
        raise ValueError("Install Git on the server or restore the review repository") from None
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError("Git unavailable or timed out. Refresh before retrying.") from None
    if result.returncode:
        raise ValueError(f"Git {args[0]} failed. Check main, repository access, branch protection and local changes.")
    return result.stdout.decode("utf-8", "strict")


def local_sources():
    root = local_repos_root()
    if not root.is_dir():
        return {}
    return {p.name: p for p in root.iterdir()
            if not p.name.startswith((".", "-")) and not p.is_symlink()
            and (p / ".git").is_dir() and not (p / ".git").is_symlink()}


def source(kind, key, company=None):
    if kind == "local" and (path := local_sources().get(key)):
        info = (path / ".git").stat()
        return str(path), key, f"{info.st_dev}:{info.st_ino}"
    if kind == "local_path" and company is not None:
        reg_path = get_registered_local_project(company, key)
        if reg_path is not None:
            stat_target = (reg_path / ".git") if (reg_path / ".git").exists() else reg_path
            info = stat_target.stat()
            return str(reg_path), reg_path.name or str(reg_path), f"{info.st_dev}:{info.st_ino}"
    if kind == "github_pat":
        data_dir = company.data_dir if company is not None else None
        tok, _ = github_pat.get_github_pat(data_dir)
        if tok:
            meta = github_pat.inspect_pat_repo(key, data_dir=data_dir)
            full_name = meta["full_name"]
            return "https://github.com/" + full_name + ".git", full_name, str(meta["id"])
    if kind == "github" and re.fullmatch("[0-9]+", key) and github_app.github_configured():
        repo = github_app.repo_by_id(key)
        name = repo.get("full_name", "")
        if (str(repo.get("id")) == key and re.fullmatch(r"[\w-]+/[\w.-]+", name)
                and name.split("/")[1] not in (".", "..")):
            return "https://github.com/" + name + ".git", name, key
    raise PermissionError("Select a configured GitHub or local repository")


def _snapshot_plain_folder(bare_path: Path, folder: Path) -> str:
    """Create a read-only initial commit in bare_path from allowed text files in folder."""
    added = 0
    for root_dir, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(
            d for d in dirnames
            if not d.startswith(".") and d not in _SKIP_FOLDER_DIRS and not (Path(root_dir) / d).is_symlink()
        )
        for fname in sorted(filenames):
            if added >= 150:
                break
            fp = Path(root_dir) / fname
            if fp.is_symlink() or not fp.is_file():
                continue
            rel = fp.relative_to(folder).as_posix()
            if not allowed(rel):
                continue
            try:
                raw = fp.read_bytes()
            except OSError:
                continue
            if not raw or len(raw) > LIMIT or b"\x00" in raw:
                continue
            blob = git(bare_path, "hash-object", "-w", "--stdin", data=raw).strip()
            git(bare_path, "update-index", "--add", "--cacheinfo", "100644", blob, rel)
            added += 1
        if added >= 150:
            break
    if added == 0:
        seed = f"# {folder.name}\n\nLocal project folder attached to FS-Corporation.\n".encode("utf-8")
        blob = git(bare_path, "hash-object", "-w", "--stdin", data=seed).strip()
        git(bare_path, "update-index", "--add", "--cacheinfo", "100644", blob, "PROJECT_NOTES.md")
    tree = git(bare_path, "write-tree").strip()
    sha = git(bare_path, "commit-tree", tree, "-m", f"Snapshot local folder {folder.name}").strip()
    git(bare_path, "update-ref", "refs/heads/base", sha)
    return sha


def directory(company, rid):
    if not re.fullmatch("[a-f0-9]{32}", rid):
        raise ValueError("Invalid review id")
    folder = os.getenv("FS_CORP_REVIEW_DIR") or (company.data_dir and company.data_dir / "repo-reviews")
    if not folder:
        raise ValueError("Configure persistent review storage first")
    root = Path(folder).resolve()
    if root.is_relative_to(local_repos_root()):
        raise ValueError("Keep review storage outside local sources")
    path = root / (rid + ".git")
    if path.is_symlink():
        raise PermissionError("Review storage must be a real directory")
    return path


def snapshot(company, item):
    address, name, identity = source(item["source"], item["key"], company=company)
    path = directory(company, item["id"])
    path.mkdir(mode=0o700, parents=True)
    git(path, "init", "--bare", "--template=", "-q")
    if item["source"] == "local_path" and not (Path(address) / ".git").exists():
        sha = _snapshot_plain_folder(path, Path(address))
        git(path, "symbolic-ref", "HEAD", "refs/heads/base")
        item.update(name=name, identity=identity, base=sha, head=sha, branch="local-folder", plain_folder=True)
        return
    if item["source"] == "github_pat":
        tok, _ = github_pat.get_github_pat(company.data_dir)
        meta = github_pat.inspect_pat_repo(item["key"], data_dir=company.data_dir)
        branch = meta.get("default_branch") or "main"
        ref = f"refs/heads/{branch}"
        git(path, "fetch", "--no-tags", "--no-recurse-submodules", address, ref + ":refs/heads/base",
            github_token=tok)
        sha = git(path, "rev-parse", "refs/heads/base").strip()
        git(path, "symbolic-ref", "HEAD", "refs/heads/base")
        item.update(name=name, identity=identity, base=sha, head=sha, branch=branch)
        return
    if item["source"] == "local_path":
        # Fetch active branch or main from owner's local git folder
        try:
            ref_name = git(Path(address), "symbolic-ref", "HEAD").strip()
        except ValueError:
            ref_name = MAIN
        git(path, "fetch", "--no-tags", "--no-recurse-submodules", address, ref_name + ":refs/heads/base")
        sha = git(path, "rev-parse", "refs/heads/base").strip()
        git(path, "symbolic-ref", "HEAD", "refs/heads/base")
        item.update(name=name, identity=identity, base=sha, head=sha, branch=ref_name.removeprefix("refs/heads/"))
        return
    git(path, "fetch", "--no-tags", "--no-recurse-submodules", address, MAIN + ":refs/heads/base",
        github=item["source"] == "github")
    sha = git(path, "rev-parse", "refs/heads/base").strip()
    git(path, "symbolic-ref", "HEAD", "refs/heads/base")
    item.update(name=name, identity=identity, base=sha, head=sha)


def allowed(name):
    return (len(name) <= 220 and all(re.fullmatch(r"[\w-][\w. -]*", part)
                                    and not part.endswith((" ", ".")) for part in name.split("/"))
            and not re.search(r"(?i)(secret|credential|password|id_rsa|token|\.pem$|\.key$|\.env$)", name))


def files(path, head):
    entries = git(path, "ls-tree", "-rz", head)
    result = {}
    for row in entries.split("\0"):
        meta, _, name = row.partition("\t")
        if meta.startswith(("100644 ", "100755 ")) and allowed(name):
            result[name] = meta[:6]
    return result


def read(path, head, name):
    if name not in files(path, head):
        raise ValueError("Select a regular text file")
    obj = head + ":" + name
    if int(git(path, "cat-file", "-s", obj)) > LIMIT:
        raise ValueError("Choose a smaller file (48 KB limit)")
    value = git(path, "cat-file", "blob", obj)
    if "\0" in value:
        raise ValueError("Binary files are unsupported")
    return value


def diff(path, item, head=None):
    return git(path, "diff", "--no-ext-diff", "--no-textconv", "--no-color", "--no-renames",
               item["base"], head or item["head"], "--")


def commit(path, item, name, content):
    if not allowed(name) or not content or len(content.encode()) > LIMIT or "\0" in content:
        raise ValueError("Use a safe relative filename and up to 48 KB of UTF-8 text")
    head = item["head"]
    mode = files(path, head).get(name)
    if mode:
        read(path, head, name)
    else:
        parts = name.split("/")
        for i in range(1, len(parts)+1):
            entry = git(path, "ls-tree", head, "--", "/".join(parts[:i]))
            if entry and (i == len(parts) or not entry.startswith("040000 ")):
                raise ValueError("Cannot replace a directory, symlink or submodule")
    git(path, "read-tree", head)
    blob = git(path, "hash-object", "-w", "--stdin", data=content.encode()).strip()
    git(path, "update-index", "--add", "--cacheinfo", mode or "100644", blob, name)
    tree = git(path, "write-tree").strip()
    if tree == git(path, "rev-parse", head + "^{tree}").strip():
        raise ValueError("No change to save")
    revision = git(path, "commit-tree", tree, "-p", item["base"], "-m",
                   f"{item['department']} · {item['mode']} · {name}").strip()
    if len(diff(path, item, revision).encode()) > 128_000:
        raise ValueError("Diff exceeds 128 KB. Split this assignment.")
    git(path, "update-ref", "refs/heads/review/" + revision, revision)
    return revision


def target(path, item, company=None):
    address, name, identity = source(item["source"], item["key"], company=company)
    if (name, identity) != (item["name"], item["identity"]):
        raise PermissionError("Repository identity changed")
    if item.get("plain_folder"):
        return address, False, item["base"]
    remote_app = item["source"] == "github"
    remote_pat = item["source"] == "github_pat"
    tok = github_pat.get_github_pat(company.data_dir if company is not None else None)[0] if remote_pat else None
    ref = f"refs/heads/{item['branch']}" if item.get("branch") else MAIN
    refs = git(path, "ls-remote", "--refs", address, ref, github=remote_app, github_token=tok).split()
    if not refs or refs[0] not in (item["base"], item["head"]):
        raise ValueError("Stale main. Create a fresh assignment and review the new diff.")
    return address, (remote_app or remote_pat), refs[0]


def deliver(company, actor, item, *, pull_request=False):
    company._ceo(actor)
    head = item["head"]
    if (company._is_paused() or item["status"] != "approved" or head == item["base"]
            or item.get("approval") != [actor, item["base"], head, company.policy()["version"]]
            or item.get("qc_head") != head or item["reviewer"] in (actor, item["lead"])):
        raise PermissionError("Current independent review and owner approval required")
    path = directory(company, item["id"])
    git(path, "merge-base", "--is-ancestor", item["base"], head)
    address, remote, current = target(path, item, company=company)
    if item.get("plain_folder"):
        raise PermissionError("Plain non-Git local folders are read-only snapshots; initialize Git in the folder to merge changes.")
    if item["source"] == "github_pat":
        raise PermissionError("GitHub PAT mode is read-only for repository delivery; pull to a local folder or configure the GitHub App for write delivery.")
    if pull_request:
        if not remote or current == head:
            raise PermissionError("An unmerged GitHub revision is required")
        branch = "company/approved/" + item["id"] + "/" + head
        owner, repo = item["name"].split("/")
        git(path, "push", address, head + ":refs/heads/" + branch, github=True)
        existing = github_app.github_request(
            "GET", f"/repos/{owner}/{repo}/pulls?state=all&head={owner}:{branch}&base=main")
        pr = existing[0] if existing else github_app.open_pull_request(
            owner, repo, title=f"FS-Corporation · {item['department']} {item['mode']}",
            head=branch, base="main", body=f"Owner-approved revision {head} against {item['base']}.")
        if (pr["head"]["sha"] != head or pr["base"]["sha"] != item["base"]
                or str(pr["base"]["repo"]["id"]) != item["identity"] or pr["state"] != "open"):
            raise ValueError("Stale pull request. Check the branch on GitHub.")
        return f"https://github.com/{owner}/{repo}/pull/{int(pr['number'])}"
    if current == head:  # reconcile an interrupted delivery without a second write
        return
    dest_ref = f"refs/heads/{item['branch']}" if item.get("branch") else MAIN
    if not remote:
        # Reject user-defined filters rather than executing repo commands during checkout.
        if re.search(r"(?im)^(filter\.|core\.worktree|include|receive\.proc|core\.sshcommand)",
                     git(address, "config", "--local", "--name-only", "--list")):
            raise PermissionError("Custom checkout configuration is unsupported")
        if (git(address, "symbolic-ref", "HEAD").strip() != dest_ref
                or git(address, "status", "--porcelain", "--ignore-submodules=all")):
            raise PermissionError(f"Local checkout must be clean and on {dest_ref.removeprefix('refs/heads/')}")
    receiver = [] if remote else [
        "--receive-pack=git -c core.hooksPath=/dev/null -c core.fsmonitor=false "
        "-c receive.denyCurrentBranch=updateInstead receive-pack"]
    git(path, "push", *receiver, address, head + ":" + dest_ref, github=remote)
    if target(path, item, company=company)[2] != head:
        raise ValueError("Stale delivery. Verify main before retrying.")
