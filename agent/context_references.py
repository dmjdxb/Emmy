from __future__ import annotations

import asyncio
import inspect
import json
import mimetypes
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Awaitable, Callable

from agent.model_metadata import estimate_tokens_rough

_QUOTED_REFERENCE_VALUE = r'(?:`[^`\n]+`|"[^"\n]+"|\'[^\'\n]+\')'
REFERENCE_PATTERN = re.compile(
    rf"(?<![\w/])@(?:(?P<simple>diff|staged)\b|(?P<kind>file|line|image|folder|git|url):(?P<value>{_QUOTED_REFERENCE_VALUE}(?::\d+(?:-\d+)?)?|\S+))"
)
TRAILING_PUNCTUATION = ",.;!?"
_SENSITIVE_HOME_DIRS = (".ssh", ".aws", ".gnupg", ".kube", ".docker", ".azure", ".config/gh")
_SENSITIVE_HERMES_DIRS = (Path("skills") / ".hub",)
_SENSITIVE_HOME_FILES = (
    Path(".ssh") / "authorized_keys",
    Path(".ssh") / "id_rsa",
    Path(".ssh") / "id_ed25519",
    Path(".ssh") / "config",
    Path(".bashrc"),
    Path(".zshrc"),
    Path(".profile"),
    Path(".bash_profile"),
    Path(".zprofile"),
    Path(".netrc"),
    Path(".pgpass"),
    Path(".npmrc"),
    Path(".pypirc"),
)


@dataclass(frozen=True)
class ContextReference:
    raw: str
    kind: str
    target: str
    start: int
    end: int
    line_start: int | None = None
    line_end: int | None = None


@dataclass
class ContextReferenceResult:
    message: str
    original_message: str
    references: list[ContextReference] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    injected_tokens: int = 0
    expanded: bool = False
    blocked: bool = False


def parse_context_references(message: str) -> list[ContextReference]:
    refs: list[ContextReference] = []
    if not message:
        return refs

    for match in REFERENCE_PATTERN.finditer(message):
        simple = match.group("simple")
        if simple:
            refs.append(
                ContextReference(
                    raw=match.group(0),
                    kind=simple,
                    target="",
                    start=match.start(),
                    end=match.end(),
                )
            )
            continue

        kind = match.group("kind")
        value = _strip_trailing_punctuation(match.group("value") or "")
        line_start = None
        line_end = None
        target = _strip_reference_wrappers(value)

        if kind in ("file", "line"):
            target, line_start, line_end = _parse_file_reference_value(value)

        refs.append(
            ContextReference(
                raw=match.group(0),
                kind=kind,
                target=target,
                start=match.start(),
                end=match.end(),
                line_start=line_start,
                line_end=line_end,
            )
        )

    return refs


def preprocess_context_references(
    message: str,
    *,
    cwd: str | Path,
    context_length: int,
    url_fetcher: Callable[[str], str | Awaitable[str]] | None = None,
    allowed_root: str | Path | None = None,
) -> ContextReferenceResult:
    coro = preprocess_context_references_async(
        message,
        cwd=cwd,
        context_length=context_length,
        url_fetcher=url_fetcher,
        allowed_root=allowed_root,
    )
    # Safe for both CLI (no loop) and gateway (loop already running).
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()
    return asyncio.run(coro)


async def preprocess_context_references_async(
    message: str,
    *,
    cwd: str | Path,
    context_length: int,
    url_fetcher: Callable[[str], str | Awaitable[str]] | None = None,
    allowed_root: str | Path | None = None,
) -> ContextReferenceResult:
    refs = parse_context_references(message)
    if not refs:
        return ContextReferenceResult(message=message, original_message=message)

    cwd_path = Path(cwd).expanduser().resolve()
    # Default to the current working directory so @ references cannot escape
    # the active workspace unless a caller explicitly widens the root (or passes
    # `allowed_root="*"` for local desktop attachments, still guarded by
    # `_ensure_reference_path_allowed` against sensitive credential directories).
    if allowed_root == "*":
        allowed_root_path: Path | None = None
    elif allowed_root is not None:
        allowed_root_path = Path(allowed_root).expanduser().resolve()
    else:
        allowed_root_path = cwd_path
    warnings: list[str] = []
    blocks: list[str] = []
    injected_tokens = 0
    stripped = _remove_reference_tokens(message, refs)
    per_ref_char_budget = (
        min(_MAX_INLINE_TEXT_CHARS, max(6_000, int((context_length * 0.22 * 3.5) / max(1, len(refs)))))
        if context_length >= 1_000
        else _MAX_INLINE_TEXT_CHARS
    )

    for ref in refs:
        warning, block = await _expand_reference(
            ref,
            cwd_path,
            url_fetcher=url_fetcher,
            allowed_root=allowed_root_path,
            user_query=stripped,
            per_ref_char_budget=per_ref_char_budget,
        )
        if warning:
            warnings.append(warning)
        if block:
            blocks.append(block)
            injected_tokens += estimate_tokens_rough(block)

    hard_limit = max(1, int(context_length * 0.50))
    soft_limit = max(1, int(context_length * 0.25))
    if injected_tokens > hard_limit:
        warnings.append(
            f"@ context injection refused: {injected_tokens} tokens exceeds the 50% hard limit ({hard_limit})."
        )
        return ContextReferenceResult(
            message=message,
            original_message=message,
            references=refs,
            warnings=warnings,
            injected_tokens=injected_tokens,
            expanded=False,
            blocked=True,
        )

    if injected_tokens > soft_limit:
        warnings.append(
            f"@ context injection warning: {injected_tokens} tokens exceeds the 25% soft limit ({soft_limit})."
        )

    final = stripped
    if warnings:
        final = f"{final}\n\n--- Context Warnings ---\n" + "\n".join(f"- {warning}" for warning in warnings)
    if blocks:
        final = f"{final}\n\n--- Attached Context ---\n\n" + "\n\n".join(blocks)

    return ContextReferenceResult(
        message=final.strip(),
        original_message=message,
        references=refs,
        warnings=warnings,
        injected_tokens=injected_tokens,
        expanded=bool(blocks or warnings),
        blocked=False,
    )


async def _expand_reference(
    ref: ContextReference,
    cwd: Path,
    *,
    url_fetcher: Callable[[str], str | Awaitable[str]] | None = None,
    allowed_root: Path | None = None,
    user_query: str = "",
    per_ref_char_budget: int = 80_000,
) -> tuple[str | None, str | None]:
    try:
        if ref.kind in ("file", "line", "image"):
            return _expand_file_reference(
                ref,
                cwd,
                allowed_root=allowed_root,
                user_query=user_query,
                per_ref_char_budget=per_ref_char_budget,
            )
        if ref.kind == "folder":
            return _expand_folder_reference(ref, cwd, allowed_root=allowed_root)
        if ref.kind == "diff":
            return _expand_git_reference(ref, cwd, ["diff"], "git diff")
        if ref.kind == "staged":
            return _expand_git_reference(ref, cwd, ["diff", "--staged"], "git diff --staged")
        if ref.kind == "git":
            count = max(1, min(int(ref.target or "1"), 10))
            return _expand_git_reference(ref, cwd, ["log", f"-{count}", "-p"], f"git log -{count} -p")
        if ref.kind == "url":
            content = await _fetch_url_content(ref.target, url_fetcher=url_fetcher)
            if not content:
                return f"{ref.raw}: no content extracted", None
            return None, f"🌐 {ref.raw} ({estimate_tokens_rough(content)} tokens)\n{content}"
    except Exception as exc:
        return f"{ref.raw}: {exc}", None

    return f"{ref.raw}: unsupported reference type", None


_OFFICE_DOC_EXTS = frozenset({".pdf", ".docx", ".pptx", ".xlsx"})
_LEGACY_MAC_TEXTUTIL_EXTS = frozenset({".doc", ".rtf", ".odt"})
_LEGACY_PRESENTATION_DATA_EXTS = frozenset({".ppt", ".xls"})
_TABULAR_AND_WEB_DECIDE_EXTS = frozenset({".csv", ".tsv", ".html", ".htm", ".xhtml", ".svg"})
_IMAGE_REF_EXTS = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff", ".tif"})
_ARCHIVE_REF_EXTS = frozenset({".zip", ".tar", ".gz", ".tgz"})
_MAX_INLINE_TEXT_CHARS = 80_000


def _try_decide_chat_digest(
    path: Path,
    *,
    user_query: str = "",
    max_context_chars: int = 48_000,
) -> dict | None:
    """Invoke `EnergyIR Decide` universal zero-token document/vision digest (`0` output tokens, never fails)."""
    try:
        from plugins.energyir_compute.decide_tool_and_cmd import run_decide_chat_attachment_digest

        rep = run_decide_chat_attachment_digest(
            path,
            user_query=user_query,
            max_context_chars=max_context_chars,
        )
        if isinstance(rep, dict) and rep.get("decide_header_block"):
            return rep
    except Exception:
        pass
    return None


def _extract_ipynb_text(path: Path) -> str:
    nb = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    cells = nb.get("cells") or []
    parts = [f"=== JUPYTER NOTEBOOK: {path.name} ({len(cells)} cells) ==="]
    for idx, cell in enumerate(cells, start=1):
        ctype = str(cell.get("cell_type") or "code")
        src = "".join(cell.get("source") or []) if isinstance(cell.get("source"), list) else str(cell.get("source") or "")
        parts.append(f"\n[Cell {idx} · {ctype}]\n{src.strip()}")
        outs = []
        for out in (cell.get("outputs") or [])[:4]:
            if isinstance(out, dict):
                if out.get("text"):
                    t = "".join(out["text"]) if isinstance(out["text"], list) else str(out["text"])
                    outs.append(t.strip()[:1200])
                elif isinstance(out.get("data"), dict) and out["data"].get("text/plain"):
                    tp = out["data"]["text/plain"]
                    t = "".join(tp) if isinstance(tp, list) else str(tp)
                    outs.append(t.strip()[:1200])
        if outs:
            parts.append("[Output]\n" + "\n".join(outs))
    body = "\n".join(parts)
    if len(body) > _MAX_INLINE_TEXT_CHARS:
        body = body[:_MAX_INLINE_TEXT_CHARS] + f"\n\n...[truncated to {_MAX_INLINE_TEXT_CHARS} chars; full notebook at {path}]"
    return body


def _extract_archive_listing(path: Path) -> str:
    import tarfile
    import zipfile

    entries: list[str] = []
    name_low = path.name.lower()
    if name_low.endswith(".zip") and zipfile.is_zipfile(path):
        with zipfile.ZipFile(path, "r") as zf:
            for info in zf.infolist()[:200]:
                entries.append(f"- {info.filename} ({info.file_size} bytes)")
    elif tarfile.is_tarfile(path):
        with tarfile.open(path, "r:*") as tf:
            for member in tf.getmembers()[:200]:
                entries.append(f"- {member.name} ({member.size} bytes)")
    if not entries:
        return f"Archive at {path} ({path.stat().st_size} bytes)."
    return f"=== ARCHIVE MANIFEST: {path.name} ===\nResolved path: {path}\n" + "\n".join(entries)


def _expand_file_reference(
    ref: ContextReference,
    cwd: Path,
    *,
    allowed_root: Path | None = None,
    user_query: str = "",
    per_ref_char_budget: int = _MAX_INLINE_TEXT_CHARS,
) -> tuple[str | None, str | None]:
    path = _resolve_path(cwd, ref.target, allowed_root=allowed_root)
    _ensure_reference_path_allowed(path)
    if not path.exists():
        return f"{ref.raw}: file not found", None
    if not path.is_file():
        return f"{ref.raw}: path is not a file", None

    suffix = path.suffix.lower()
    label = ref.raw

    # 1. Native rich document + automatic `EnergyIR Decide` precision decoding for PDF, Word, PowerPoint, and Excel
    if suffix in _OFFICE_DOC_EXTS:
        decide_rep = _try_decide_chat_digest(path, user_query=user_query, max_context_chars=per_ref_char_budget)
        extracted = ""
        try:
            from tools.document_tools import ask_document_tool

            extracted = ask_document_tool(str(path)) or ""
        except Exception:
            extracted = ""

        # If bloated (would have collapsed to `[OUTLINE` or overflowed budget) or scanned/unreadable in pypdf,
        # use `EnergyIR Decide`'s full-document scan + causally ablated byte-exact span windows!
        if decide_rep is not None:
            is_outline_or_err = (
                not extracted
                or extracted.startswith("ERROR:")
                or "LARGE DOCUMENT — showing section outline" in extracted
                or "appears to be scanned" in extracted
                or bool(decide_rep.get("is_bloated_compressed"))
            )
            if is_outline_or_err:
                body = str(decide_rep["combined_context_block"])
            else:
                d_hdr = str(decide_rep["decide_header_block"])
                rem = max(2_000, per_ref_char_budget - len(d_hdr) - 64)
                body = f"{d_hdr}\n\n{extracted[:rem]}"
            header = f"📄 {label} (Resolved path: `{path}`, {estimate_tokens_rough(body)} tokens)\n"
            return None, header + body

        if extracted and not extracted.startswith("ERROR:"):
            header = f"📄 {label} (Resolved path: `{path}`, {estimate_tokens_rough(extracted)} tokens)\n"
            return None, header + extracted
        return f"{ref.raw} (path: {path}): {extracted or 'document extraction failed'}", None

    # 2. Legacy Office & Presentations (.doc, .rtf, .odt, .ppt, .xls) -> `EnergyIR Decide` universal decoder + macOS `textutil`
    if suffix in (_LEGACY_MAC_TEXTUTIL_EXTS | _LEGACY_PRESENTATION_DATA_EXTS):
        decide_rep = _try_decide_chat_digest(path, user_query=user_query, max_context_chars=per_ref_char_budget)
        if decide_rep is not None:
            body = str(decide_rep["combined_context_block"])
            return None, f"📄 {label} (Resolved path: `{path}`, {estimate_tokens_rough(body)} tokens)\n{body}"
        if suffix in _LEGACY_MAC_TEXTUTIL_EXTS:
            try:
                proc = subprocess.run(
                    ["textutil", "-convert", "txt", "-stdout", str(path)],
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    txt_doc = proc.stdout.strip()
                    if len(txt_doc) > per_ref_char_budget:
                        txt_doc = txt_doc[:per_ref_char_budget] + "\n...[truncated]"
                    return None, f"📄 {label} (Resolved path: `{path}`, {estimate_tokens_rough(txt_doc)} tokens)\n{txt_doc}"
            except Exception:
                pass

    # 3. Jupyter Notebooks (.ipynb)
    if suffix == ".ipynb":
        try:
            nb_txt = _extract_ipynb_text(path)
            return None, f"📓 {label} (Resolved path: `{path}`, {estimate_tokens_rough(nb_txt)} tokens)\n{nb_txt}"
        except Exception as exc:
            return f"{ref.raw} (path: {path}): notebook parse failed ({exc})", None

    # 4. Images & Multi-Frame Animated GIFs referenced via @file:/@image: -> `EnergyIR Decide` + Cross-Platform OCR/Vision
    if suffix in _IMAGE_REF_EXTS:
        decide_rep = _try_decide_chat_digest(path, user_query=user_query, max_context_chars=per_ref_char_budget)
        vtxt = ""
        try:
            from plugins.energyir_compute.local_vision_helper import inspect_image_locally

            vres = inspect_image_locally(path, question=user_query or "Extract all visible text and describe the image.")
            if vres.get("success") and vres.get("analysis"):
                vtxt = str(vres["analysis"])
        except Exception:
            vtxt = ""
        if decide_rep is not None:
            combined_img = str(decide_rep["combined_context_block"])
            if vtxt:
                rem_v = max(1_000, per_ref_char_budget - len(combined_img) - 64)
                combined_img = f"{combined_img}\n\n[Local Vision Telemetry]\n{vtxt[:rem_v]}"
            return None, f"🖼️ {label} (Resolved path: `{path}`, {estimate_tokens_rough(combined_img)} tokens)\n{combined_img}"
        if vtxt:
            return None, f"🖼️ {label} (Resolved path: `{path}`)\n{vtxt}"
        return None, f"🖼️ {label} (Image file at `{path}` — call `vision_analyze(image_url=\"{path}\")` to inspect)."

    # 5. Tabular Datasets & Rich Web/HTML Markup (.csv, .tsv, .html, .htm, .xhtml, .svg) -> `EnergyIR Decide` + Adaptive Inline
    if suffix in _TABULAR_AND_WEB_DECIDE_EXTS and ref.line_start is None:
        decide_rep = _try_decide_chat_digest(path, user_query=user_query, max_context_chars=per_ref_char_budget)
        if decide_rep is not None:
            raw_b = path.read_bytes()
            if suffix in {".csv", ".tsv"} and len(raw_b) <= min(16_000, per_ref_char_budget // 2):
                raw_s = raw_b.decode("utf-16" if raw_b.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8", errors="replace")
                lang = _code_fence_language(path)
                body = f"{decide_rep['decide_header_block']}\n\n```{lang}\n{raw_s}\n```"
            else:
                body = str(decide_rep["combined_context_block"])
            return None, f"📄 {label} (Resolved path: `{path}`, {estimate_tokens_rough(body)} tokens)\n{body}"

    # 5. Archives (.zip, .tar.gz, .tgz)
    if suffix in _ARCHIVE_REF_EXTS or path.name.lower().endswith(".tar.gz"):
        try:
            arch_txt = _extract_archive_listing(path)
            return None, f"📦 {label} ({estimate_tokens_rough(arch_txt)} tokens)\n{arch_txt}"
        except Exception:
            pass

    if _is_binary_file(path):
        return (
            f"{ref.raw}: binary file at `{path}` ({path.stat().st_size} bytes) cannot be inlined directly as text; "
            f"use appropriate tools (`ask_document`, `vision_analyze`, or `execute_code`) on `{path}`.",
            None,
        )

    raw_bytes = path.read_bytes()
    if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw_bytes.decode("utf-16", errors="replace")
    else:
        text = raw_bytes.decode("utf-8", errors="replace")

    if ref.line_start is not None:
        lines = text.splitlines()
        start_idx = max(ref.line_start - 1, 0)
        end_idx = min(ref.line_end or ref.line_start, len(lines))
        text = "\n".join(lines[start_idx:end_idx])
    elif len(text) > _MAX_INLINE_TEXT_CHARS:
        total_lines = text.count("\n") + 1
        text = (
            text[:_MAX_INLINE_TEXT_CHARS]
            + f"\n\n...[truncated inline preview at {_MAX_INLINE_TEXT_CHARS} chars out of {len(raw_bytes)} bytes / "
            f"{total_lines} lines; use `read_file` or `execute_code` on `{path}` for remaining rows]"
        )

    lang = _code_fence_language(path)
    try:
        path.relative_to(cwd)
        meta_hdr = f"{estimate_tokens_rough(text)} tokens"
    except ValueError:
        meta_hdr = f"Resolved path: `{path}`, {estimate_tokens_rough(text)} tokens"
    return None, f"📄 {label} ({meta_hdr})\n```{lang}\n{text}\n```"


def _expand_folder_reference(
    ref: ContextReference,
    cwd: Path,
    *,
    allowed_root: Path | None = None,
) -> tuple[str | None, str | None]:
    path = _resolve_path(cwd, ref.target, allowed_root=allowed_root)
    _ensure_reference_path_allowed(path)
    if not path.exists():
        return f"{ref.raw}: folder not found", None
    if not path.is_dir():
        return f"{ref.raw}: path is not a folder", None

    listing = _build_folder_listing(path, cwd)
    return None, f"📁 {ref.raw} ({estimate_tokens_rough(listing)} tokens)\n{listing}"


def _expand_git_reference(
    ref: ContextReference,
    cwd: Path,
    args: list[str],
    label: str,
) -> tuple[str | None, str | None]:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return f"{ref.raw}: git command timed out (30s)", None
    if result.returncode != 0:
        stderr = (result.stderr or "").strip() or "git command failed"
        return f"{ref.raw}: {stderr}", None
    content = result.stdout.strip()
    if not content:
        content = "(no output)"
    return None, f"🧾 {label} ({estimate_tokens_rough(content)} tokens)\n```diff\n{content}\n```"


async def _fetch_url_content(
    url: str,
    *,
    url_fetcher: Callable[[str], str | Awaitable[str]] | None = None,
) -> str:
    fetcher = url_fetcher or _default_url_fetcher
    content = fetcher(url)
    if inspect.isawaitable(content):
        content = await content
    return str(content or "").strip()


async def _default_url_fetcher(url: str) -> str:
    from tools.web_tools import web_extract_tool

    raw = await web_extract_tool([url], format="markdown", use_llm_processing=True)
    payload = json.loads(raw)
    docs = payload.get("data", {}).get("documents", [])
    if not docs:
        return ""
    doc = docs[0]
    return str(doc.get("content") or doc.get("raw_content") or "").strip()


def _resolve_path(cwd: Path, target: str, *, allowed_root: Path | None = None) -> Path:
    path = Path(os.path.expanduser(target))
    if not path.is_absolute():
        path = cwd / path
    resolved = path.resolve()
    if allowed_root is not None:
        try:
            resolved.relative_to(allowed_root)
        except ValueError as exc:
            raise ValueError("path is outside the allowed workspace") from exc
    return resolved


def _ensure_reference_path_allowed(path: Path) -> None:
    from hermes_constants import get_hermes_home
    home = Path(os.path.expanduser("~")).resolve()
    hermes_home = get_hermes_home().resolve()

    blocked_exact = {home / rel for rel in _SENSITIVE_HOME_FILES}
    blocked_exact.add(hermes_home / ".env")
    blocked_dirs = [home / rel for rel in _SENSITIVE_HOME_DIRS]
    blocked_dirs.extend(hermes_home / rel for rel in _SENSITIVE_HERMES_DIRS)

    if path in blocked_exact:
        raise ValueError("path is a sensitive credential file and cannot be attached")

    for blocked_dir in blocked_dirs:
        try:
            path.relative_to(blocked_dir)
        except ValueError:
            continue
        raise ValueError("path is a sensitive credential or internal Emmy path and cannot be attached")


def _strip_trailing_punctuation(value: str) -> str:
    stripped = value.rstrip(TRAILING_PUNCTUATION)
    while stripped.endswith((")", "]", "}")):
        closer = stripped[-1]
        opener = {")": "(", "]": "[", "}": "{"}[closer]
        if stripped.count(closer) > stripped.count(opener):
            stripped = stripped[:-1]
            continue
        break
    return stripped


def _strip_reference_wrappers(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "`\"'":
        return value[1:-1]
    return value


def _parse_file_reference_value(value: str) -> tuple[str, int | None, int | None]:
    quoted_match = re.match(
        r'^(?P<quote>`|"|\')(?P<path>.+?)(?P=quote)(?::(?P<start>\d+)(?:-(?P<end>\d+))?)?$',
        value,
    )
    if quoted_match:
        line_start = quoted_match.group("start")
        line_end = quoted_match.group("end")
        return (
            quoted_match.group("path"),
            int(line_start) if line_start is not None else None,
            int(line_end or line_start) if line_start is not None else None,
        )

    range_match = re.match(r"^(?P<path>.+?):(?P<start>\d+)(?:-(?P<end>\d+))?$", value)
    if range_match:
        line_start = int(range_match.group("start"))
        return (
            range_match.group("path"),
            line_start,
            int(range_match.group("end") or range_match.group("start")),
        )

    return _strip_reference_wrappers(value), None, None


def _remove_reference_tokens(message: str, refs: list[ContextReference]) -> str:
    pieces: list[str] = []
    cursor = 0
    for ref in refs:
        pieces.append(message[cursor:ref.start])
        cursor = ref.end
    pieces.append(message[cursor:])
    text = "".join(pieces)
    text = re.sub(r"\s{2,}", " ", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    return text.strip()


def _is_binary_file(path: Path) -> bool:
    """Detect non-text binary payloads by null-byte & UTF-8/UTF-16 decodability rather than OS MIME tables.

    Note: `mimetypes.guess_type` marks `.tex` (`application/x-tex`), `.sql` (`application/sql`),
    `.sh` (`application/x-sh`), and `.csv` on systems with Excel (`application/vnd.ms-excel`) as
    non-`text/*`, which previously caused false binary rejections on plain-text scientific/data files.
    """
    chunk = path.read_bytes()[:8192]
    if not chunk:
        return False
    if chunk.startswith((b"\xff\xfe", b"\xfe\xff")):
        return False
    if b"\x00" in chunk:
        return True
    try:
        chunk.decode("utf-8")
        return False
    except UnicodeDecodeError:
        # Allow partial multibyte UTF-8 sequence split right at the 8192-byte boundary
        for trim in (1, 2, 3):
            if len(chunk) > trim:
                try:
                    chunk[:-trim].decode("utf-8")
                    return False
                except UnicodeDecodeError:
                    continue
        return True


def _build_folder_listing(path: Path, cwd: Path, limit: int = 200) -> str:
    try:
        header_rel = str(path.relative_to(cwd))
    except ValueError:
        header_rel = str(path)
    lines = [f"{header_rel}/"]
    entries = _iter_visible_entries(path, cwd, limit=limit)
    for entry in entries:
        try:
            rel_to_folder = entry.relative_to(path)
            indent = "  " * max(len(rel_to_folder.parts) - 1, 0)
        except ValueError:
            indent = ""
        if entry.is_dir():
            lines.append(f"{indent}- {entry.name}/")
        else:
            meta = _file_metadata(entry)
            lines.append(f"{indent}- {entry.name} ({meta})")
    if len(entries) >= limit:
        lines.append("- ...")
    return "\n".join(lines)


def _iter_visible_entries(path: Path, cwd: Path, limit: int) -> list[Path]:
    rg_entries = _rg_files(path, cwd, limit=limit)
    if rg_entries is not None:
        output: list[Path] = []
        seen_dirs: set[Path] = set()
        for rel in rg_entries:
            full = cwd / rel
            for parent in full.parents:
                if parent == cwd or parent in seen_dirs or path not in {parent, *parent.parents}:
                    continue
                seen_dirs.add(parent)
                output.append(parent)
            output.append(full)
        return sorted({p for p in output if p.exists()}, key=lambda p: (not p.is_dir(), str(p)))

    output = []
    for root, dirs, files in os.walk(path):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "__pycache__")
        files = sorted(f for f in files if not f.startswith("."))
        root_path = Path(root)
        for d in dirs:
            output.append(root_path / d)
            if len(output) >= limit:
                return output
        for f in files:
            output.append(root_path / f)
            if len(output) >= limit:
                return output
    return output


def _rg_files(path: Path, cwd: Path, limit: int) -> list[Path] | None:
    try:
        result = subprocess.run(
            ["rg", "--files", str(path.relative_to(cwd))],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired, ValueError):
        return None
    if result.returncode != 0:
        return None
    files = [Path(line.strip()) for line in result.stdout.splitlines() if line.strip()]
    return files[:limit]


def _file_metadata(path: Path) -> str:
    if _is_binary_file(path):
        return f"{path.stat().st_size} bytes"
    try:
        line_count = path.read_text(encoding="utf-8").count("\n") + 1
    except Exception:
        return f"{path.stat().st_size} bytes"
    return f"{line_count} lines"


def _code_fence_language(path: Path) -> str:
    mapping = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".tsx": "tsx",
        ".jsx": "jsx",
        ".json": "json",
        ".md": "markdown",
        ".sh": "bash",
        ".yml": "yaml",
        ".yaml": "yaml",
        ".toml": "toml",
    }
    return mapping.get(path.suffix.lower(), "")
