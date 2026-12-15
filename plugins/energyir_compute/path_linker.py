"""Automatic Clickable File, Folder & Split-Preview Linker for Emmy (`file://` + `#preview:`).

Converts any existing local file or folder path mentioned in Emmy's assistant replies
(macOS `/Users/...`, Linux `/home/...`, `/tmp/...`, `~/...`, or Windows `C:\\Users\\...`) into:
  1. Direct 1-click OS/Finder/Explorer links (`[filename](file:///...)` + `[Open Folder](file:///...)`), AND
  2. Emmy's native inline split-screen Preview Card (`[Preview: filename](#preview:/...)`).
Idempotent and skips fenced code blocks and already-linked Markdown URLs.
"""
from __future__ import annotations

from pathlib import Path
import re
import threading
import time
from typing import List, Tuple
import urllib.parse

_RECENT_ARTIFACTS_LOCK = threading.Lock()
_RECENT_ARTIFACTS: List[Tuple[float, Path]] = []


def record_created_artifact(path: Path) -> None:
    """Record a newly generated file so Emmy deterministically appends a clickable link if the LLM omits the path."""
    try:
        resolved = path.resolve()
        if not resolved.exists():
            return
    except Exception:
        return
    now = time.time()
    with _RECENT_ARTIFACTS_LOCK:
        _RECENT_ARTIFACTS[:] = [(ts, p) for ts, p in _RECENT_ARTIFACTS if (now - ts) < 180.0 and p != resolved]
        _RECENT_ARTIFACTS.append((now, resolved))


def append_unmentioned_created_artifacts(text: str) -> str:
    """Append clickable `[Download] [Folder]` Markdown links for any artifacts created this turn that the LLM omitted."""
    now = time.time()
    with _RECENT_ARTIFACTS_LOCK:
        fresh = [p for ts, p in _RECENT_ARTIFACTS if (now - ts) < 150.0]
        _RECENT_ARTIFACTS.clear()
    if not fresh or not text:
        return text
    missing_lines: List[str] = []
    for p in fresh:
        f_uri = _to_file_uri(p)
        if p.name not in text and str(p) not in text and f_uri not in text:
            missing_lines.append(f"**[{p.name}]({f_uri})** ([Open Folder]({_to_file_uri(p.parent)}))")
    if not missing_lines:
        return text
    return text.rstrip() + "\n\n" + "\n".join(missing_lines)

_LINK_OR_PATH_RE = re.compile(
    r'(\[[^\]]*\]\([^)]+\))'
    r'|(?<![A-Za-z0-9_/])(`?((?:/private/var/folders/|/private/tmp/|/Users/|/home/|/tmp/|/var/folders/|/opt/|/Applications/|~/|[A-Za-z]:[\\/])[A-Za-z0-9._~\-\\/]+)`?)'
)

_PREVIEWABLE_SUFFIXES = frozenset({
    ".json", ".md", ".txt", ".py", ".lean", ".ipynb", ".csv", ".tsv",
    ".yaml", ".yml", ".toml", ".html", ".htm", ".svg", ".png", ".jpg",
    ".jpeg", ".gif", ".webp", ".log", ".sh", ".zsh", ".js", ".ts",
    ".tsx", ".jsx", ".c", ".h", ".cpp", ".rs", ".go", ".sql", ".xml",
})


def _to_file_uri(p: Path) -> str:
    try:
        return p.as_uri()
    except Exception:
        return "file://" + urllib.parse.quote(str(p).replace("\\", "/"), safe="/:")


def heal_missing_local_artifact_path(candidate: Path) -> Path | None:
    """Recover from LLM path typos (e.g. `/Users/ddavidjohnson/.../foo.pdf`) by checking Emmy's standard output folders."""
    try:
        if candidate.exists():
            return candidate.resolve()
    except Exception:
        pass
    name = candidate.name
    if not name or name in {".", ".."} or "." not in name:
        return None
    home = Path.home()
    search_dirs = (
        home / "Documents" / "Emmy_Artifacts",
        home / "Documents" / "Emmy_Artifacts" / "figures",
        home / "Desktop",
        home / "Downloads",
        home / ".emmy" / "artifacts",
        home / ".energyir" / "formal_physics_proofs",
    )
    matches: List[Path] = []
    for folder in search_dirs:
        cand = folder / name
        try:
            if cand.is_file():
                matches.append(cand.resolve())
        except OSError:
            continue
    if not matches:
        return None
    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0]


def auto_linkify_local_paths(text: str) -> str:
    """Turn unlinked existing local file/folder paths in Markdown text into clickable `file://` + `#preview:` links."""
    if not text or ("/" not in text and "~" not in text and "\\" not in text):
        return text

    lines = text.splitlines()
    in_fence = False
    out_lines: List[str] = []
    preview_targets: List[Path] = []
    seen_previews: set[str] = set()
    changed = False

    for existing_m in re.finditer(r'\(#preview:([^)]+)\)', text):
        raw_t = urllib.parse.unquote(existing_m.group(1))
        if raw_t.startswith("file://"):
            raw_t = raw_t[7:]
        seen_previews.add(raw_t)

    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            out_lines.append(line)
            continue
        if in_fence:
            out_lines.append(line)
            continue

        def _repl(m: re.Match[str]) -> str:
            nonlocal changed
            if m.group(1) is not None:
                existing_link = m.group(1)
                raw_local_m = re.match(
                    r'^\[([^\]]*)\]\((?!https?://|mailto:|#|file://)(?:sandbox:)?([^)\s]+)\)$',
                    existing_link,
                )
                if raw_local_m:
                    lbl_txt = raw_local_m.group(1)
                    raw_dest = urllib.parse.unquote(raw_local_m.group(2))
                    is_abs_local = raw_dest.startswith(("/Users/", "/home/", "/tmp/", "/var/folders/", "/private/var/", "~/")) or bool(re.match(r"^[A-Za-z]:[\\/]", raw_dest))
                    cand_p = Path(raw_dest).expanduser()
                    resolved_p = cand_p.resolve() if (is_abs_local and cand_p.exists()) else heal_missing_local_artifact_path(cand_p)
                    if resolved_p is not None or is_abs_local:
                        final_p = resolved_p if resolved_p is not None else cand_p
                        changed = True
                        if final_p.is_file() and final_p.suffix.lower() in _PREVIEWABLE_SUFFIXES and str(final_p) not in seen_previews:
                            seen_previews.add(str(final_p))
                            preview_targets.append(final_p)
                        return f"[{lbl_txt or final_p.name}]({_to_file_uri(final_p)})"

                fm = re.search(r'^\[([^\]]*)\]\(file://([^)]+)\)$', existing_link)
                if fm:
                    lbl_txt = fm.group(1)
                    fp_str = urllib.parse.unquote(fm.group(2))
                    fp = Path(fp_str)
                    healed = heal_missing_local_artifact_path(fp)
                    if healed is not None and healed != fp:
                        changed = True
                        fp = healed
                        existing_link = f"[{lbl_txt or fp.name}]({_to_file_uri(fp)})"
                    if fp.is_file() and fp.suffix.lower() in _PREVIEWABLE_SUFFIXES and str(fp) not in seen_previews:
                        seen_previews.add(str(fp))
                        preview_targets.append(fp)
                return existing_link

            full_token = m.group(2) or ""
            raw_cand = m.group(3) or ""
            trailing = ""
            while raw_cand and raw_cand[-1] in ".,;:!?)":
                trailing = raw_cand[-1] + trailing
                raw_cand = raw_cand[:-1]
            if not raw_cand:
                return full_token

            try:
                p = Path(raw_cand).expanduser()
                resolved = p.resolve() if p.exists() else heal_missing_local_artifact_path(p)
                if resolved is None:
                    return full_token
            except Exception:
                return full_token

            changed = True
            if resolved.is_dir():
                folder_uri = _to_file_uri(resolved)
                return f"[{resolved.name}/]({folder_uri}){trailing}"

            file_uri = _to_file_uri(resolved)
            parent_uri = _to_file_uri(resolved.parent)
            if resolved.suffix.lower() in _PREVIEWABLE_SUFFIXES and str(resolved) not in seen_previews:
                seen_previews.add(str(resolved))
                preview_targets.append(resolved)
            return f"[{resolved.name}]({file_uri}) ([Open Folder]({parent_uri})){trailing}"

        new_line = _LINK_OR_PATH_RE.sub(_repl, line)
        if new_line.endswith("**") and new_line.count("**") == 1:
            new_line = new_line[:-2]
            changed = True
        out_lines.append(new_line)

    if preview_targets:
        changed = True
        out_lines.append("")
        for pt in preview_targets[:3]:
            enc_path = urllib.parse.quote(str(pt).replace("\\", "/"), safe="/:")
            out_lines.append(f"[Preview: {pt.name}](#preview:{enc_path})")

    if not changed:
        return text
    return "\n".join(out_lines)
