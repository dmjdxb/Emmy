"""Automatic Clickable File, Folder & Split-Preview Linker for Emmy (`file://` + `#preview:`).

Converts every local file or folder produced or cited in Emmy's assistant replies
(including `file:///...` URIs, backticked `` `file:///...` `` code spans, raw macOS/Linux/Windows
paths, and sibling bundle filenames like `` `proof_manifest.json` `` or `` `Theorem.lean` ``) into:
  1. Direct 1-click OS/Finder/Explorer & Inspector links (`[filename](file:///...)` + `[Open Folder](file:///...)`), AND
  2. Emmy's native inline split-screen Preview Cards (`[Preview: filename](#preview:/...)`).
Idempotent and skips fenced code blocks.
"""
from __future__ import annotations

from pathlib import Path
import re
import threading
import time
from typing import Any, Iterable, List, Sequence, Tuple
import urllib.parse

_RECENT_ARTIFACTS_LOCK = threading.Lock()
_RECENT_ARTIFACTS: List[Tuple[float, Path]] = []

_PREVIEWABLE_SUFFIXES = frozenset({
    ".lean", ".json", ".jsonl", ".ndjson", ".md", ".txt", ".py", ".ipynb",
    ".c", ".h", ".cc", ".cpp", ".hpp", ".hh", ".rs", ".go", ".js", ".mjs",
    ".cjs", ".ts", ".tsx", ".jsx", ".cts", ".mts", ".java", ".kt", ".swift",
    ".rb", ".lua", ".jl", ".r", ".m", ".sh", ".bash", ".zsh", ".ps1",
    ".sql", ".graphql", ".proto", ".v", ".sv", ".vh", ".vhd", ".sp", ".cir",
    ".spice", ".lib", ".lef", ".def", ".sdc", ".tcl", ".metal", ".cu",
    ".smt2", ".cnf", ".tex", ".bib", ".sty", ".cls", ".csv", ".tsv",
    ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".xml", ".html",
    ".htm", ".css", ".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp",
    ".bmp", ".log", ".diff", ".patch",
})

_KNOWN_LINKABLE_FILE_EXTS = _PREVIEWABLE_SUFFIXES | frozenset({
    ".pdf", ".docx", ".pptx", ".xlsx", ".glb", ".gltf", ".obj", ".stl",
    ".edec", ".spin", ".zip", ".tar", ".gz", ".parquet", ".npz", ".npy",
    ".wav", ".mp3", ".mp4", ".mov",
})

_GENERIC_BROAD_DIRS = frozenset({
    "/", "/Users", "/home", "/tmp", "/private/tmp", "/var", "/opt", "/Applications",
})


def _is_specific_bundle_dir(d: Path) -> bool:
    """Return True if `d` is a specific folder (not `/` or raw `$HOME`) suitable for resolving sibling filenames."""
    try:
        rp = d.resolve()
    except Exception:
        rp = d
    if str(rp) in _GENERIC_BROAD_DIRS:
        return False
    try:
        if rp == Path.home().resolve():
            return False
    except Exception:
        pass
    return True


def _to_file_uri(p: Path) -> str:
    try:
        return p.as_uri()
    except Exception:
        return "file://" + urllib.parse.quote(str(p).replace("\\", "/"), safe="/:")


def _path_from_uri_or_str(raw_str: str) -> Path:
    s = raw_str.strip()
    if s.lower().startswith("sandbox:"):
        s = s[8:].strip()
    if s.lower().startswith("file://"):
        rest = urllib.parse.unquote(s[7:])
        if rest.startswith("localhost/"):
            rest = "/" + rest[10:]
        if re.match(r"^/[A-Za-z]:[\\/]", rest):
            rest = rest[1:]
        return Path(rest).expanduser()
    return Path(urllib.parse.unquote(s)).expanduser()


def record_created_artifact(path: Path | str) -> None:
    """Record a newly generated file or proof bundle directory so Emmy deterministically links all outputs."""
    try:
        cand = _path_from_uri_or_str(str(path)) if isinstance(path, str) else path.expanduser()
        resolved = cand.resolve()
        if not resolved.exists():
            return
    except Exception:
        return

    targets: List[Path] = []
    if resolved.is_file():
        targets.append(resolved)
    elif resolved.is_dir() and _is_specific_bundle_dir(resolved):
        try:
            children = sorted(
                (c.resolve() for c in resolved.iterdir() if c.is_file() and c.suffix.lower() in _KNOWN_LINKABLE_FILE_EXTS),
                key=lambda p: (0 if p.suffix.lower() in {".lean", ".pdf", ".pptx", ".docx", ".png", ".glb", ".json"} else 1, p.name),
            )
            targets.extend(children[:16])
        except Exception:
            pass

    if not targets:
        return
    now = time.time()
    with _RECENT_ARTIFACTS_LOCK:
        keep = [(ts, p) for ts, p in _RECENT_ARTIFACTS if (now - ts) < 240.0 and p not in targets]
        for t in targets:
            keep.append((now, t))
        _RECENT_ARTIFACTS[:] = keep


def extract_existing_paths_from_obj(obj: Any, *, max_files: int = 32) -> List[Path]:
    """Recursively harvest existing local file paths (and proof-bundle contents) from any tool JSON return payload."""
    found: List[Path] = []
    seen: set[Path] = set()

    def _add(p: Path) -> None:
        if len(found) >= max_files:
            return
        try:
            rp = p.resolve()
        except Exception:
            return
        if rp in seen or not rp.exists():
            return
        if rp.is_file():
            seen.add(rp)
            found.append(rp)
        elif rp.is_dir() and _is_specific_bundle_dir(rp):
            try:
                kids = [c.resolve() for c in rp.iterdir() if c.is_file() and c.suffix.lower() in _KNOWN_LINKABLE_FILE_EXTS]
            except Exception:
                kids = []
            if 0 < len(kids) <= 16:
                kids.sort(key=lambda c: (0 if c.suffix.lower() in {".lean", ".pdf", ".pptx", ".docx", ".png", ".glb", ".json"} else 1, c.name))
                for k in kids:
                    if len(found) >= max_files:
                        break
                    if k not in seen:
                        seen.add(k)
                        found.append(k)

    def _walk(val: Any, depth: int = 0) -> None:
        if depth > 7 or len(found) >= max_files or val is None:
            return
        if isinstance(val, dict):
            for v in val.values():
                _walk(v, depth + 1)
        elif isinstance(val, (list, tuple)):
            for item in val[:40]:
                _walk(item, depth + 1)
        elif isinstance(val, str):
            s = val.strip()
            if not s or len(s) > 4096:
                return
            if s.startswith("{") or s.startswith("["):
                import json

                try:
                    _walk(json.loads(s), depth + 1)
                    return
                except Exception:
                    pass
            if (
                s.startswith(("file://", "sandbox:/", "/Users/", "/home/", "/tmp/", "/var/folders/", "/private/", "~/"))
                or bool(re.match(r"^[A-Za-z]:[\\/]", s))
            ) and "\n" not in s and " | " not in s:
                try:
                    _add(_path_from_uri_or_str(s))
                except Exception:
                    pass

    _walk(obj, 0)
    return found


def append_unmentioned_created_artifacts(text: str, extra_paths: Iterable[Path] | None = None) -> str:
    """Append clickable `[Download] [Folder]` + `#preview:` links for any artifacts created this turn that the LLM omitted."""
    now = time.time()
    with _RECENT_ARTIFACTS_LOCK:
        fresh = [p for ts, p in _RECENT_ARTIFACTS if (now - ts) < 180.0]
        _RECENT_ARTIFACTS.clear()
    if extra_paths:
        for ep in extra_paths:
            try:
                rp = ep.resolve()
                if rp.is_file() and rp not in fresh:
                    fresh.append(rp)
            except Exception:
                continue
    if not fresh or not text:
        return text

    missing_lines: List[str] = []
    preview_lines: List[str] = []
    for p in fresh:
        f_uri = _to_file_uri(p)
        if p.name not in text and str(p) not in text and f_uri not in text:
            missing_lines.append(f"**[{p.name}]({f_uri})** ([Open Folder]({_to_file_uri(p.parent)}))")
            if p.suffix.lower() in _PREVIEWABLE_SUFFIXES:
                enc_p = urllib.parse.quote(str(p).replace("\\", "/"), safe="/:")
                p_tag = f"[Preview: {p.name}](#preview:{enc_p})"
                if p_tag not in text and enc_p not in text:
                    preview_lines.append(p_tag)
    if not missing_lines:
        return text
    suffix_block = "\n".join(missing_lines)
    if preview_lines:
        suffix_block += "\n\n" + "\n".join(preview_lines[:12])
    return text.rstrip() + "\n\n" + suffix_block


_LINK_OR_PATH_RE = re.compile(
    r'(`?\[[^\]]+\]\([^)\n]+\)`?)'
    r'|(<file://[^>\s]+>)'
    r'|(?<![A-Za-z0-9_:/])(`?(file://[^\s`<>"\)\]]+|(?:/private/var/folders/|/private/tmp/|/Users/|/home/|/tmp/|/var/folders/|/opt/|/Applications/|~/|[A-Za-z]:[\\/])[A-Za-z0-9._~\-\\/%]+)`?)'
)

# Relative filename inside inline backticks (e.g. `` `proof_manifest.json` ``, `` `Theorem.lean` ``, `` `certificate.cert.v1.json` ``)
_BACKTICK_REL_FILE_RE = re.compile(
    r'(?<!`)`([A-Za-z0-9][A-Za-z0-9._\-]*(?:/[A-Za-z0-9._\-]+)*\.[A-Za-z0-9]{1,12})`(?!`)'
)


def heal_missing_local_artifact_path(candidate: Path) -> Path | None:
    """Recover from LLM path typos by checking Emmy's & EnergyIR's standard artifact/proof folders."""
    try:
        if candidate.exists():
            return candidate.resolve()
    except Exception:
        pass
    name = candidate.name
    if not name or name in {".", ".."} or "." not in name:
        return None
    home = Path.home()
    search_dirs: List[Path] = [
        home / "Documents" / "Emmy_Artifacts",
        home / "Documents" / "Emmy_Artifacts" / "figures",
        home / "Documents" / "Emmy_Artifacts" / "verified_3d",
        home / "Documents" / "Emmy_Artifacts" / "decide_receipts",
        home / "Desktop",
        home / "Downloads",
        home / ".emmy" / "artifacts",
        home / ".energyir" / "formal_physics_proofs",
        home / ".energyir" / "decide_receipts",
    ]
    for bundle_root in (
        home / ".energyir" / "physir_proof_bundles",
        home / ".energyir" / "mathir_certificates",
        home / ".energyir" / "discovery_campaigns",
    ):
        try:
            if bundle_root.is_dir():
                subs = sorted(
                    (d for d in bundle_root.iterdir() if d.is_dir()),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )
                search_dirs.extend(subs[:12])
        except OSError:
            continue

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


def auto_linkify_local_paths(text: str, context_paths: Sequence[Path] | None = None) -> str:
    """Turn every local file/folder path or bundle filename in Markdown text into clickable `file://` + `#preview:` links."""
    if not text:
        return text
    if "/" not in text and "~" not in text and "\\" not in text and "`" not in text and not context_paths:
        return text

    lines = text.splitlines()
    in_fence = False
    out_lines: List[str] = []
    preview_targets: List[Path] = []
    seen_previews: set[str] = set()
    changed = False

    active_dir: Path | None = None
    candidate_dirs: List[Path] = []
    direct_by_name: dict[str, List[Path]] = {}

    def _register_dir(d: Path) -> None:
        nonlocal active_dir
        if not _is_specific_bundle_dir(d):
            return
        try:
            rd = d.resolve()
        except Exception:
            return
        active_dir = rd
        if rd not in candidate_dirs:
            candidate_dirs.append(rd)

    def _enqueue_preview(fp: Path) -> None:
        if fp.is_file() and fp.suffix.lower() in _PREVIEWABLE_SUFFIXES and str(fp) not in seen_previews:
            seen_previews.add(str(fp))
            preview_targets.append(fp)

    seed_paths: List[Path] = list(context_paths or [])
    now = time.time()
    with _RECENT_ARTIFACTS_LOCK:
        for ts, rp in _RECENT_ARTIFACTS:
            if (now - ts) < 240.0 and rp not in seed_paths:
                seed_paths.append(rp)

    for sp in seed_paths:
        try:
            rsp = sp.resolve()
        except Exception:
            continue
        if rsp.is_file():
            direct_by_name.setdefault(rsp.name, []).append(rsp)
            if _is_specific_bundle_dir(rsp.parent) and rsp.parent not in candidate_dirs:
                candidate_dirs.append(rsp.parent)
        elif rsp.is_dir() and _is_specific_bundle_dir(rsp) and rsp not in candidate_dirs:
            candidate_dirs.append(rsp)

    for existing_m in re.finditer(r'\(#preview[:/]([^)]+)\)', text):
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
                raw_link_tok = m.group(1)
                was_backticked = raw_link_tok.startswith("`") and raw_link_tok.endswith("`")
                existing_link = raw_link_tok[1:-1] if was_backticked else raw_link_tok
                if was_backticked:
                    changed = True

                raw_local_m = re.match(
                    r'^\[([^\]]*)\]\((?!https?://|mailto:|#|file://)(?:sandbox:)?([^)\s]+)\)$',
                    existing_link,
                )
                if raw_local_m:
                    lbl_txt = raw_local_m.group(1)
                    raw_dest = urllib.parse.unquote(raw_local_m.group(2))
                    is_abs_local = raw_dest.startswith(("/Users/", "/home/", "/tmp/", "/var/folders/", "/private/", "~/")) or bool(re.match(r"^[A-Za-z]:[\\/]", raw_dest))
                    cand_p = _path_from_uri_or_str(raw_dest)
                    resolved_p = cand_p.resolve() if (is_abs_local and cand_p.exists()) else heal_missing_local_artifact_path(cand_p)
                    if resolved_p is not None or is_abs_local:
                        final_p = resolved_p if resolved_p is not None else cand_p
                        changed = True
                        if final_p.exists():
                            _register_dir(final_p if final_p.is_dir() else final_p.parent)
                            _enqueue_preview(final_p)
                        return f"[{lbl_txt or final_p.name}]({_to_file_uri(final_p)})"

                fm = re.search(r'^\[([^\]]*)\]\((file://[^)]+)\)$', existing_link, flags=re.IGNORECASE)
                if fm:
                    lbl_txt = fm.group(1)
                    fp = _path_from_uri_or_str(fm.group(2))
                    healed = fp.resolve() if fp.exists() else heal_missing_local_artifact_path(fp)
                    if healed is not None:
                        if healed != fp:
                            changed = True
                        fp = healed
                        _register_dir(fp if fp.is_dir() else fp.parent)
                        _enqueue_preview(fp)
                        existing_link = f"[{lbl_txt or fp.name}]({_to_file_uri(fp)})"
                return existing_link

            if m.group(2) is not None:
                full_token = m.group(2)
                raw_cand = full_token[1:-1]
                trailing = ""
            else:
                full_token = m.group(3) or ""
                raw_cand = m.group(4) or ""
                trailing = ""
                while raw_cand and raw_cand[-1] in ".,;:!?)":
                    trailing = raw_cand[-1] + trailing
                    raw_cand = raw_cand[:-1]

            if not raw_cand:
                return full_token

            try:
                p = _path_from_uri_or_str(raw_cand)
                resolved = p.resolve() if p.exists() else heal_missing_local_artifact_path(p)
                if resolved is None:
                    return full_token
            except Exception:
                return full_token

            changed = True
            if resolved.is_dir():
                _register_dir(resolved)
                folder_uri = _to_file_uri(resolved)
                return f"[{resolved.name}/]({folder_uri}){trailing}"

            _register_dir(resolved.parent)
            file_uri = _to_file_uri(resolved)
            parent_uri = _to_file_uri(resolved.parent)
            _enqueue_preview(resolved)
            return f"[{resolved.name}]({file_uri}) ([Open Folder]({parent_uri})){trailing}"

        new_line = _LINK_OR_PATH_RE.sub(_repl, line)

        # Second pass: resolve backticked relative bundle filenames (e.g. `proof_manifest.json`, `Theorem.lean`)
        # against the current section's `active_dir` first, then `candidate_dirs` / `direct_by_name`.
        if "`" in new_line and (active_dir is not None or candidate_dirs or direct_by_name):
            def _rel_repl(rm: re.Match[str]) -> str:
                nonlocal changed
                rel_name = rm.group(1)
                dot_idx = rel_name.rfind(".")
                ext = rel_name[dot_idx:].lower() if dot_idx >= 0 else ""
                if ext not in _KNOWN_LINKABLE_FILE_EXTS:
                    return rm.group(0)

                matched_file: Path | None = None
                if active_dir is not None:
                    cand_in_active = active_dir / rel_name
                    try:
                        if cand_in_active.is_file():
                            matched_file = cand_in_active.resolve()
                    except OSError:
                        pass

                if matched_file is None:
                    hits: List[Path] = []
                    for cdir in candidate_dirs:
                        cfile = cdir / rel_name
                        try:
                            if cfile.is_file():
                                rp = cfile.resolve()
                                if rp not in hits:
                                    hits.append(rp)
                        except OSError:
                            continue
                    if not hits and "/" not in rel_name and rel_name in direct_by_name:
                        hits.extend(direct_by_name[rel_name])
                    if len(hits) == 1:
                        matched_file = hits[0]
                    elif len(hits) > 1:
                        hits.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                        matched_file = hits[0]

                if matched_file is None:
                    return rm.group(0)

                changed = True
                _enqueue_preview(matched_file)
                return f"[{Path(rel_name).name}]({_to_file_uri(matched_file)})"

            new_line = _BACKTICK_REL_FILE_RE.sub(_rel_repl, new_line)

        if new_line.endswith("**") and new_line.count("**") == 1:
            new_line = new_line[:-2]
            changed = True
        out_lines.append(new_line)

    if preview_targets:
        changed = True
        out_lines.append("")
        for pt in preview_targets[:12]:
            enc_path = urllib.parse.quote(str(pt).replace("\\", "/"), safe="/:")
            out_lines.append(f"[Preview: {pt.name}](#preview:{enc_path})")

    if not changed:
        return text
    return "\n".join(out_lines)
