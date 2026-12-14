"""Zero-Hallucination Scientific Citation & DOI/arXiv/PubMed Verifier for Emmy (`verify_citations`).

Resolves references against live arXiv Atom, Crossref DOI, and PubMed APIs (reusing `tools.science_tools`),
builds canonical `.bib` BibTeX entries, and explicitly flags any unresolvable or offline reference as
`unverified_warning` rather than inventing volume, page, or DOI numbers.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional


def _clean_tex(text: str) -> str:
    s = (text or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s.replace("{", "").replace("}", "").replace("&", r"\&").replace("%", r"\%")


def _make_cite_key(authors: List[str], year: Any, title: str, idx: int) -> str:
    surname = "ref"
    if authors:
        first = str(authors[0] or "").strip()
        parts = [p for p in re.split(r"[\s,]+", first) if p]
        if "," in first and parts:
            surname = re.sub(r"[^A-Za-z]", "", parts[0]).lower() or "ref"
        elif parts:
            surname = re.sub(r"[^A-Za-z]", "", parts[-1]).lower() or "ref"
    yr = re.sub(r"[^0-9]", "", str(year or ""))[:4] or "nd"
    words = [
        re.sub(r"[^A-Za-z0-9]", "", w).lower()
        for w in (title or "").split()
        if len(w) > 3 and w.lower() not in {"with", "from", "into", "over", "under", "about", "using", "based"}
    ]
    kw = words[0] if words else f"item{idx}"
    return f"{surname}{yr}{kw}"


def _entry_to_bibtex(key: str, meta: Dict[str, Any]) -> str:
    authors_list = meta.get("authors") or []
    if isinstance(authors_list, str):
        authors_list = [a.strip() for a in authors_list.split(",") if a.strip()]
    author_field = " and ".join(_clean_tex(str(a)) for a in authors_list[:12]) or "Unknown Author"
    title_field = _clean_tex(str(meta.get("title") or "Untitled"))
    year_field = str(meta.get("year") or "").strip()
    doi = str(meta.get("doi") or "").strip()
    arxiv_id = str(meta.get("arxiv_id") or "").strip()
    pmid = str(meta.get("pmid") or "").strip()
    venue = _clean_tex(str(meta.get("venue") or meta.get("journal") or ""))
    url = str(meta.get("url") or "").strip()

    if not venue and arxiv_id:
        venue = f"arXiv preprint arXiv:{arxiv_id}"

    lines = [
        f"@article{{{key},",
        f"  author = {{{author_field}}},",
        f"  title = {{{{{title_field}}}}},",
    ]
    if venue:
        lines.append(f"  journal = {{{venue}}},")
    if year_field:
        lines.append(f"  year = {{{year_field}}},")
    if doi:
        lines.append(f"  doi = {{{doi}}},")
    if arxiv_id:
        lines.append(f"  eprint = {{{arxiv_id}}},")
        lines.append("  archivePrefix = {arXiv},")
    if pmid:
        lines.append(f"  pmid = {{{pmid}}},")
    if url:
        lines.append(f"  url = {{{url}}},")
    lines.append("}")
    return "\n".join(lines)


def _format_human_citation(meta: Dict[str, Any]) -> str:
    authors = meta.get("authors") or []
    if isinstance(authors, str):
        authors = [a.strip() for a in authors.split(",") if a.strip()]
    if not authors:
        auth_str = "Unknown"
    elif len(authors) == 1:
        auth_str = str(authors[0])
    elif len(authors) == 2:
        auth_str = f"{authors[0]} & {authors[1]}"
    else:
        auth_str = f"{authors[0]} et al."

    title = str(meta.get("title") or "").strip()
    year = str(meta.get("year") or "").strip()
    ident = ""
    if meta.get("doi"):
        ident = f"https://doi.org/{meta['doi']}"
    elif meta.get("arxiv_id"):
        ident = f"arXiv:{meta['arxiv_id']}"
    elif meta.get("pmid"):
        ident = f"PMID:{meta['pmid']}"
    elif meta.get("url"):
        ident = str(meta["url"])

    parts = [p for p in (auth_str, f"\"{title}\"" if title else "", f"({year})" if year else "", ident) if p]
    return ", ".join(parts)


def resolve_verified_bibliography(
    references: List[Any],
    *,
    verify_online: bool = True,
    output_bib_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Resolve and verify a list of references against arXiv, Crossref, and PubMed."""
    entries: List[Dict[str, Any]] = []
    used_keys: set[str] = set()

    resolve_fn = None
    detect_fn = None
    if verify_online:
        try:
            from tools import science_tools as _st

            resolve_fn = getattr(_st, "_resolve_source", None)
            detect_fn = getattr(_st, "_detect_source", None)
        except Exception:
            resolve_fn = None

    for idx, raw_ref in enumerate(references or [], start=1):
        if isinstance(raw_ref, dict):
            query_str = str(
                raw_ref.get("doi")
                or raw_ref.get("arxiv_id")
                or raw_ref.get("pmid")
                or raw_ref.get("source")
                or raw_ref.get("title")
                or ""
            ).strip()
            supplied_meta = dict(raw_ref)
        else:
            query_str = str(raw_ref or "").strip()
            supplied_meta = {"raw": query_str}

        if not query_str:
            continue

        resolved_paper: Optional[Dict[str, Any]] = None
        if verify_online and resolve_fn is not None:
            try:
                cand = resolve_fn(query_str)
                if cand and (cand.get("title") or cand.get("doi") or cand.get("arxiv_id") or cand.get("pmid")):
                    # Guard free-text searches so a completely unrelated paper isn't matched to a fake title
                    kind = detect_fn(query_str)[0] if detect_fn else "query"
                    if kind in {"doi", "arxiv", "pmid"}:
                        resolved_paper = cand
                    else:
                        q_tokens = {
                            w.lower()
                            for w in re.findall(r"[A-Za-z0-9]{4,}", query_str)
                            if w.lower() not in {"arxiv", "https", "http", "paper", "journal", "et", "al"}
                        }
                        t_tokens = {
                            w.lower()
                            for w in re.findall(
                                r"[A-Za-z0-9]{4,}",
                                f"{cand.get('title', '')} {' '.join(cand.get('authors') or [])} {cand.get('year', '')}",
                            )
                        }
                        overlap = len(q_tokens & t_tokens) / max(1, len(q_tokens)) if q_tokens else 1.0
                        if overlap >= 0.35:
                            resolved_paper = cand
            except Exception:
                resolved_paper = None

        if resolved_paper:
            if resolved_paper.get("doi"):
                v_status = "verified_doi"
            elif resolved_paper.get("arxiv_id"):
                v_status = "verified_arxiv"
            elif resolved_paper.get("pmid"):
                v_status = "verified_pmid"
            else:
                v_status = "verified_metadata"
            meta = {
                "title": resolved_paper.get("title") or supplied_meta.get("title") or query_str,
                "authors": resolved_paper.get("authors") or supplied_meta.get("authors") or [],
                "year": resolved_paper.get("year") or supplied_meta.get("year") or "",
                "doi": resolved_paper.get("doi") or "",
                "arxiv_id": resolved_paper.get("arxiv_id") or "",
                "pmid": resolved_paper.get("pmid") or "",
                "url": resolved_paper.get("url") or supplied_meta.get("url") or "",
                "venue": resolved_paper.get("venue") or supplied_meta.get("venue") or "",
            }
        else:
            v_status = "unverified_warning"
            meta = {
                "title": supplied_meta.get("title") or query_str,
                "authors": supplied_meta.get("authors") or [],
                "year": supplied_meta.get("year") or "",
                "doi": "",
                "arxiv_id": "",
                "pmid": "",
                "url": supplied_meta.get("url") or "",
                "venue": supplied_meta.get("venue") or "Unverified reference — check identifier before submission",
            }

        base_key = str(supplied_meta.get("key") or _make_cite_key(meta["authors"], meta["year"], meta["title"], idx))
        cite_key = base_key
        suffix_n = 2
        while cite_key in used_keys:
            cite_key = f"{base_key}_{suffix_n}"
            suffix_n += 1
        used_keys.add(cite_key)

        bib_str = _entry_to_bibtex(cite_key, meta)
        human_str = _format_human_citation(meta)
        if v_status == "unverified_warning":
            human_str = f"{human_str} [UNVERIFIED — confirm DOI/arXiv]"

        entries.append(
            {
                "index": idx,
                "key": cite_key,
                "query": query_str,
                "status": v_status,
                "verified": v_status != "unverified_warning",
                **meta,
                "formatted": human_str,
                "bibtex": bib_str,
            }
        )

    bib_content = "\n\n".join(e["bibtex"] for e in entries) + ("\n" if entries else "")
    saved_bib: Optional[str] = None
    if output_bib_path and str(output_bib_path).strip():
        raw_p = str(output_bib_path).strip()
        if raw_p.startswith("file://"):
            raw_p = raw_p[len("file://") :]
        bp = Path(os.path.expanduser(raw_p)).resolve()
        bp.parent.mkdir(parents=True, exist_ok=True)
        bp.write_text(bib_content, encoding="utf-8")
        saved_bib = str(bp)

    verified_cnt = sum(1 for e in entries if e["verified"])
    return {
        "success": True,
        "total": len(entries),
        "verified_count": verified_cnt,
        "unverified_count": len(entries) - verified_cnt,
        "entries": entries,
        "bibtex": bib_content,
        "bib_path": saved_bib,
    }


VERIFY_CITATIONS_SCHEMA: Dict[str, Any] = {
    "name": "verify_citations",
    "description": (
        "Verify scientific citations against live arXiv, Crossref DOI, and PubMed registries and generate a "
        "zero-hallucination BibTeX (.bib) bibliography. Accepts DOIs, arXiv IDs, PubMed IDs, or title/author queries, "
        "and explicitly flags any fabricated or unresolvable source as 'unverified_warning'."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "references": {
                "type": "array",
                "description": "List of DOI strings, arXiv IDs (e.g. '1706.03762'), PMIDs, or {title, authors, year, doi?} objects.",
                "items": {},
            },
            "output_bib_path": {
                "type": "string",
                "description": "Optional path to write the verified .bib file.",
            },
        },
        "required": ["references"],
    },
}


def handle_verify_citations(args: Dict[str, Any], **kwargs: Any) -> str:
    from path_linker import auto_linkify_local_paths

    try:
        res = resolve_verified_bibliography(
            list((args or {}).get("references") or []),
            verify_online=True,
            output_bib_path=(args or {}).get("output_bib_path"),
        )
        if res.get("bib_path"):
            res["clickable_link"] = auto_linkify_local_paths(f"BibTeX saved to: {res['bib_path']}")
        return json.dumps(res, ensure_ascii=False)
    except Exception as exc:
        return json.dumps({"success": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False)
