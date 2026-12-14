"""Always-on zero-key live web search & content extraction provider (`energyir-free`).

Eliminates out-of-the-box web blindness on fresh Emmy installs (macOS, Linux, Windows)
when the user has not configured a paid Firecrawl / Tavily / Exa / Parallel API key:

1. ``supports_search() == True``:
   Combines DuckDuckGo Web search, DuckDuckGo News search (via ``ddgs``, with a pure-``httpx``
   HTML fallback if ``ddgs`` is absent), and the official Wikipedia MediaWiki JSON Search API
   (including ``srinfo=suggestion`` fuzzy typo recovery, e.g. ``"rihmann"`` -> ``"riemann"``).
2. ``supports_extract() == True``:
   Extracts clean readable text/Markdown from:
   - Wikipedia articles via the official MediaWiki ``extracts`` API (zero nav/chrome noise),
   - PDF documents (e.g. ``alpo.ge/remark.pdf``, university preprints) via ``pypdf``,
   - General public web pages via SSRF-checked ``httpx`` + clean HTML-to-Markdown extraction.

Security & compliance:
- Enforces ``tools.website_policy.check_website_access`` and ``tools.url_safety.async_is_safe_url``
  on every hop (manual redirect validation, max 5 redirects) so redirects cannot pivot to
  private/link-local/metadata IPs.
- Never attempts to bypass or solve CAPTCHAs, proof-of-work challenges, or anti-bot gates.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from html.parser import HTMLParser
import io
import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, unquote, urljoin, urlparse

import httpx

from agent.web_search_provider import WebSearchProvider

logger = logging.getLogger(__name__)

_WIKIPEDIA_UA = "EmmyScientificResearch/1.2 (https://energyir.io; support@energyir.io) httpx/0.28"
_BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_MAX_REDIRECTS = 5
_MAX_EXTRACT_BYTES = 12 * 1024 * 1024  # 12 MiB cap for HTML/PDF downloads
_MAX_EXTRACT_CHARS = 160_000


def is_energyir_free_enabled() -> bool:
    """Return True unless explicitly disabled via ``EMMY_DISABLE_FREE_WEB=1``."""
    flag = os.getenv("EMMY_DISABLE_FREE_WEB", "").strip().lower()
    return flag not in {"1", "true", "yes", "on"}


def _canonical_url_key(url: str) -> str:
    try:
        parsed = urlparse(url.strip())
        host = (parsed.netloc or "").lower()
        if host.startswith("www."):
            host = host[4:]
        path = (parsed.path or "/").rstrip("/") or "/"
        query = f"?{parsed.query}" if parsed.query else ""
        return f"{host}{path}{query}"
    except Exception:
        return url.strip().lower()


def _strip_html_tags(raw: str) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", raw)
    cleaned = unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


class _ReadableHTMLParser(HTMLParser):
    """Lightweight stdlib HTML -> Markdown-ish readable text converter."""

    _SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "template", "iframe", "nav", "footer"})
    _BLOCK_TAGS = frozenset({
        "p", "div", "section", "article", "main", "header", "blockquote",
        "pre", "li", "tr", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6",
    })
    _HEADING_PREFIX = {
        "h1": "\n\n# ",
        "h2": "\n\n## ",
        "h3": "\n\n### ",
        "h4": "\n\n#### ",
        "h5": "\n\n##### ",
        "h6": "\n\n###### ",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._in_title = False
        self.title_parts: List[str] = []
        self.chunks: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if t == "title":
            self._in_title = True
        elif t in self._HEADING_PREFIX:
            self.chunks.append(self._HEADING_PREFIX[t])
        elif t == "li":
            self.chunks.append("\n- ")
        elif t in self._BLOCK_TAGS:
            self.chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if t == "title":
            self._in_title = False
        elif t in self._BLOCK_TAGS:
            self.chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title_parts.append(data)
            return
        txt = re.sub(r"[ \t\r\f\v]+", " ", data)
        if txt.strip():
            self.chunks.append(txt)

    def get_result(self) -> Tuple[str, str]:
        title = re.sub(r"\s+", " ", "".join(self.title_parts)).strip()
        body = "".join(self.chunks)
        body = re.sub(r"[ \t]+\n", "\n", body)
        body = re.sub(r"\n{3,}", "\n\n", body).strip()
        return title, body


def _html_to_readable_markdown(html_text: str) -> Tuple[str, str]:
    parser = _ReadableHTMLParser()
    try:
        parser.feed(html_text)
        parser.close()
    except Exception:
        pass
    return parser.get_result()


def _detect_challenge_gate(status_code: int, html_text: str, headers: httpx.Headers) -> Optional[str]:
    """Detect anti-bot / CAPTCHA pages and refuse cleanly without bypassing."""
    server = (headers.get("server") or "").lower()
    cf_mitigated = (headers.get("cf-mitigated") or "").lower()
    if cf_mitigated == "challenge":
        return "Target page is gated by a Cloudflare challenge; cannot extract automatically."
    sample = (html_text or "")[:6000].lower()
    if status_code in (403, 429, 503):
        challenge_markers = (
            "cf-turnstile",
            "challenges.cloudflare.com",
            "verify you are human",
            "g-recaptcha",
            "hcaptcha.com",
            "just a moment...",
        )
        if any(m in sample for m in challenge_markers) or ("cloudflare" in server and "just a moment" in sample):
            return f"Target page returned HTTP {status_code} anti-bot/CAPTCHA challenge; refusing to bypass."
    return None


_SPAM_HOSTS = frozenset({"grokipedia.com", "www.grokipedia.com"})
_CJK_NOISE_HOSTS = frozenset(
    {"baidu.com", "zhihu.com", "csdn.net", "bilibili.com", "163.com", "sohu.com", "qq.com", "weibo.com", "sina.com.cn"}
)
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")

# Scientific publishers, university presses & major research outlets -> targeted domains + Crossref publisher filter
_PUBLISHER_TARGETS: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...], Optional[str]], ...] = (
    (
        ("mit press", "mitpress"),
        ("mitpress.mit.edu", "direct.mit.edu", "mitpressbookstore.mit.edu", "thereader.mitpress.mit.edu", "technologyreview.com"),
        "MIT Press",
    ),
    (
        ("mit technology review", "tech review"),
        ("technologyreview.com", "news.mit.edu"),
        None,
    ),
    (
        ("mit news", "mit math"),
        ("news.mit.edu", "math.mit.edu", "mit.edu"),
        None,
    ),
    (("nature",), ("nature.com",), "Springer Science and Business Media LLC"),
    (("physical review", "phys rev", "aps "), ("journals.aps.org", "physics.aps.org"), "American Physical Society (APS)"),
    (("ieee",), ("ieeexplore.ieee.org", "spectrum.ieee.org"), "Institute of Electrical and Electronics Engineers (IEEE)"),
    (("springer",), ("link.springer.com",), "Springer"),
    (("cambridge university press", "cambridge press"), ("cambridge.org",), "Cambridge University Press"),
    (("oxford university press", "oxford press"), ("academic.oup.com", "global.oup.com"), "Oxford University Press (OUP)"),
    (("princeton university press", "princeton press"), ("press.princeton.edu",), "Princeton University Press"),
    (("harvard university press", "harvard press"), ("hup.harvard.edu",), "Harvard University Press"),
    (("stanford university press", "stanford press"), ("sup.org",), "Stanford University Press"),
    (("quanta", "quanta magazine"), ("quantamagazine.org",), None),
    (("sciencedirect", "elsevier"), ("sciencedirect.com",), "Elsevier BV"),
    (("acm ",), ("dl.acm.org",), "Association for Computing Machinery (ACM)"),
)


def _is_valid_result_for_query(url: str, title: str, snippet: str, query: str) -> bool:
    """Filter out relative redirect stubs (/go/v1/...), wiki clones, and unrequested CJK spam."""
    u = (url or "").strip()
    if not u.startswith(("http://", "https://")):
        return False
    try:
        host = (urlparse(u).netloc or "").lower()
    except Exception:
        return False
    if not host or host in _SPAM_HOSTS:
        return False

    query_has_cjk = bool(_CJK_RE.search(query or ""))
    if not query_has_cjk:
        if any(host == h or host.endswith("." + h) for h in _CJK_NOISE_HOSTS):
            return False
        combined = f"{title} {snippet}"
        if combined:
            cjk_cnt = len(_CJK_RE.findall(combined))
            if cjk_cnt >= 4 and (cjk_cnt / max(1, len(combined))) > 0.12:
                return False
    return True


def _detect_publisher_directive(query: str) -> Tuple[Optional[Tuple[str, ...]], Optional[str], str]:
    """Detect explicit publisher/outlet names in *query* and extract the core topic words."""
    q_low = f" {(query or '').lower()} "
    for triggers, domains, crossref_pub in _PUBLISHER_TARGETS:
        for trig in triggers:
            if trig in q_low:
                core = re.sub(re.escape(trig.strip()), " ", query, flags=re.IGNORECASE)
                core = re.sub(r"\b(search|find|from|on|in|by|at|the|press|publications?|papers?|books?)\b", " ", core, flags=re.IGNORECASE)
                core_no_year = re.sub(r"\b202[0-9]\b", " ", core)
                cleaned_core = re.sub(r"\s+", " ", core_no_year).strip() or re.sub(r"\s+", " ", core).strip() or query
                return domains, crossref_pub, cleaned_core
    return None, None, query


def _ddgs_text_multi_engine(client: Any, query: str, max_results: int) -> List[Dict[str, str]]:
    """Query DDGS text search with region='us-en', preferring clean full-URL engines (`yahoo` -> `bing` -> `auto`)."""
    out: List[Dict[str, str]] = []
    for backend_name in ("yahoo", "bing", "auto"):
        try:
            kwargs: Dict[str, Any] = {"region": "us-en", "max_results": max_results}
            if backend_name != "auto":
                kwargs["backend"] = backend_name
            raw_hits = client.text(query, **kwargs)
        except TypeError:
            # Older/mocked DDGS signature in unit tests that doesn't accept region/backend
            try:
                raw_hits = client.text(query, max_results=max_results)
            except Exception:
                raw_hits = []
        except Exception:
            raw_hits = []

        for hit in raw_hits or []:
            url = str(hit.get("href") or hit.get("url") or "").strip()
            title = str(hit.get("title") or "").strip()
            # Clean Yahoo sidebar title concatenation ("...TitleVideosRelated...")
            if "Videos" in title and len(title) > 90:
                title = title.split("Videos", 1)[0].strip()
            if len(title) > 140 and "..." in title:
                title = title.split("...", 1)[0].strip() + "..."
            body = str(hit.get("body") or "").strip()
            if _is_valid_result_for_query(url, title, body, query):
                out.append({"title": title, "url": url, "description": body})
        if out:
            break
    return out


def _crossref_and_openalex_search(
    query: str,
    max_results: int = 5,
    publisher_filter: Optional[str] = None,
    core_topic: Optional[str] = None,
) -> List[Dict[str, str]]:
    """Query Crossref Works API + OpenAlex Works API for peer-reviewed books, monographs, and journal DOIs."""
    hits: List[Dict[str, str]] = []
    topic_q = (core_topic or query or "").strip()
    if not topic_q:
        return hits

    # 1. Crossref official REST API (supports exact publisher-name filtering, e.g. 'MIT Press')
    try:
        cr_params: Dict[str, Any] = {"query": topic_q, "rows": max(3, min(max_results, 6))}
        if publisher_filter:
            cr_params["query.publisher-name"] = publisher_filter
        resp = httpx.get(
            "https://api.crossref.org/works",
            params=cr_params,
            headers={"User-Agent": _WIKIPEDIA_UA},
            timeout=6.5,
        )
        if resp.status_code == 200:
            items = (resp.json().get("message") or {}).get("items") or []
            for it in items:
                pub = str(it.get("publisher") or "").strip()
                if publisher_filter and publisher_filter.lower() not in pub.lower():
                    continue
                titles = it.get("title") or []
                title = _strip_html_tags(str(titles[0] if titles else "")).strip()
                doi = str(it.get("DOI") or "").strip()
                url = str(it.get("URL") or (f"https://doi.org/{doi}" if doi else "")).strip()
                if not title or not _is_valid_result_for_query(url, title, pub, query):
                    continue
                yr = ""
                for dkey in ("published-print", "published-online", "issued", "created"):
                    parts = ((it.get(dkey) or {}).get("date-parts") or [[]])[0]
                    if parts:
                        yr = str(parts[0])
                        break
                authors = []
                for a in (it.get("author") or [])[:4]:
                    nm = " ".join(p for p in (a.get("given"), a.get("family")) if p).strip()
                    if nm:
                        authors.append(nm)
                container = ((it.get("container-title") or [""])[0] or "").strip()
                abstr = _strip_html_tags(str(it.get("abstract") or ""))[:280]
                meta_bits = [b for b in (pub, container, yr, ", ".join(authors)) if b]
                desc = f"[{' · '.join(meta_bits)}] {abstr}".strip()
                hits.append({"title": f"{title} ({pub})" if pub and pub not in title else title, "url": url, "description": desc})
    except Exception as exc:
        logger.debug("energyir-free Crossref search error: %s", exc)

    # 2. OpenAlex scholarly search (250M+ works, books & preprints, zero API key)
    if not publisher_filter or len(hits) < 2:
        try:
            oa_q = f"{publisher_filter} {topic_q}".strip() if publisher_filter else query
            resp_oa = httpx.get(
                "https://api.openalex.org/works",
                params={"search": oa_q, "per-page": min(max_results, 4)},
                headers={"User-Agent": _WIKIPEDIA_UA},
                timeout=6.5,
            )
            if resp_oa.status_code == 200:
                for it in resp_oa.json().get("results") or []:
                    title = _strip_html_tags(str(it.get("display_name") or it.get("title") or "")).strip()
                    loc = it.get("primary_location") or {}
                    src = loc.get("source") or {}
                    venue = str(src.get("display_name") or src.get("host_organization_name") or "").strip()
                    url = str(loc.get("landing_page_url") or it.get("doi") or "").strip()
                    if not title or not _is_valid_result_for_query(url, title, venue, query):
                        continue
                    yr = str(it.get("publication_year") or "").strip()
                    cited = it.get("cited_by_count")
                    auths = [
                        str((au.get("author") or {}).get("display_name") or "").strip()
                        for au in (it.get("authorships") or [])[:4]
                    ]
                    auth_s = ", ".join(a for a in auths if a)
                    meta_bits = [b for b in (venue or "OpenAlex", yr, auth_s, f"{cited} citations" if cited else "") if b]
                    hits.append({"title": title, "url": url, "description": f"[{' · '.join(meta_bits)}]"})
        except Exception as exc:
            logger.debug("energyir-free OpenAlex search error: %s", exc)

    return hits


def _ddgs_web_and_news_search(query: str, max_results: int) -> Tuple[List[Dict[str, str]], List[Dict[str, str]]]:
    """Run US-English multi-engine Web + Publisher-Targeted + News search via ``ddgs``."""
    web_hits: List[Dict[str, str]] = []
    news_hits: List[Dict[str, str]] = []
    pub_domains, _pub_name, core_topic = _detect_publisher_directive(query)

    try:
        from ddgs import DDGS  # type: ignore

        with DDGS() as client:
            # If user directed a specific publisher/press (e.g., "MIT Press"), run un-parenthesized site queries!
            if pub_domains:
                for dom in pub_domains[:3]:
                    web_hits.extend(_ddgs_text_multi_engine(client, f"site:{dom} {core_topic}", max(3, max_results // 2)))
                if len(pub_domains) > 4:
                    web_hits.extend(_ddgs_text_multi_engine(client, f"site:{pub_domains[4]} {core_topic}", 3))
                web_hits.extend(
                    _ddgs_text_multi_engine(client, f'"{_pub_name or pub_domains[0]}" "{core_topic}"', max(3, max_results // 2))
                )

            main_hits = _ddgs_text_multi_engine(client, query, max_results)
            web_hits.extend(main_hits)

            # If a trailing year (e.g. "2026") over-constrained web results, also fetch undated query
            if len(web_hits) < 3 and re.search(r"\b202[4-9]\b", query):
                relaxed_q = re.sub(r"\b202[4-9]\b", "", query).strip()
                if relaxed_q:
                    web_hits.extend(_ddgs_text_multi_engine(client, relaxed_q, max_results))

            try:
                try:
                    raw_news = client.news(query, region="us-en", max_results=min(max_results, 6))
                except TypeError:
                    raw_news = client.news(query, max_results=min(max_results, 6))
                for hit in raw_news or []:
                    url = str(hit.get("url") or hit.get("href") or "").strip()
                    title = str(hit.get("title") or "").strip()
                    body = str(hit.get("body") or "").strip()
                    if _is_valid_result_for_query(url, title, body, query):
                        src = str(hit.get("source") or "").strip()
                        dt = str(hit.get("date") or "").strip()
                        prefix = " · ".join(p for p in (src, dt) if p)
                        desc = f"[{prefix}] {body}".strip() if prefix else body
                        news_hits.append({"title": title, "url": url, "description": desc})
            except Exception as exc:
                logger.debug("energyir-free ddgs.news error: %s", exc)

        if web_hits or news_hits:
            return web_hits, news_hits
    except ImportError:
        pass
    except Exception as exc:
        logger.debug("energyir-free DDGS init error: %s", exc)

    # Pure-httpx fallback when ddgs package is not installed or returned 0 hits
    try:
        resp = httpx.post(
            "https://lite.duckduckgo.com/lite/",
            data={"q": query, "kl": "us-en"},
            headers={"User-Agent": _BROWSER_UA},
            timeout=10.0,
        )
        if resp.status_code == 200:
            for match in re.finditer(
                r'<a[^>]+href="(https?://[^"]+)"[^>]*class=[\'"]result-link[\'"][^>]*>(.*?)</a>',
                resp.text,
                flags=re.IGNORECASE | re.DOTALL,
            ):
                href, raw_title = unescape(match.group(1)), _strip_html_tags(match.group(2))
                if _is_valid_result_for_query(href, raw_title, "", query):
                    web_hits.append({"title": raw_title, "url": href, "description": ""})
                    if len(web_hits) >= max_results:
                        break
    except Exception as exc:
        logger.debug("energyir-free lite fallback error: %s", exc)

    return web_hits, news_hits


def _wikipedia_search(query: str, max_results: int = 5) -> Tuple[List[Dict[str, str]], Optional[str]]:
    """Query Wikipedia's official MediaWiki JSON Search API + typo suggestion."""
    hits: List[Dict[str, str]] = []
    suggestion: Optional[str] = None
    try:
        resp = httpx.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srinfo": "suggestion",
                "srlimit": max(1, min(max_results, 10)),
                "format": "json",
                "utf8": 1,
            },
            headers={"User-Agent": _WIKIPEDIA_UA},
            timeout=8.0,
        )
        resp.raise_for_status()
        payload = resp.json()
        qblock = payload.get("query") or {}
        sinfo = qblock.get("searchinfo") or {}
        raw_sugg = sinfo.get("suggestion")
        if isinstance(raw_sugg, str) and raw_sugg.strip():
            suggestion = _strip_html_tags(raw_sugg)
        for item in qblock.get("search") or []:
            title = str(item.get("title") or "").strip()
            if not title:
                continue
            wiki_url = f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'), safe='()_:-')}"
            snippet = _strip_html_tags(str(item.get("snippet") or ""))
            ts = str(item.get("timestamp") or "")[:10]
            desc = f"[Wikipedia · updated {ts}] {snippet}".strip() if ts else f"[Wikipedia] {snippet}".strip()
            hits.append({"title": f"{title} - Wikipedia", "url": wiki_url, "description": desc})
    except Exception as exc:
        logger.debug("energyir-free Wikipedia search error: %s", exc)
    return hits, suggestion


def _parse_wikipedia_title(url: str) -> Optional[Tuple[str, str]]:
    """Return ``(lang_host, article_title)`` if *url* is a Wikipedia article URL."""
    try:
        parsed = urlparse(url)
        host = (parsed.netloc or "").lower()
        if not host.endswith(".wikipedia.org"):
            return None
        if parsed.path.startswith("/wiki/"):
            raw_title = unquote(parsed.path[len("/wiki/"):]).strip()
            if raw_title and ":" not in raw_title.split("/")[0]:
                return host, raw_title.replace("_", " ")
    except Exception:
        pass
    return None


async def _extract_wikipedia_article(host: str, title: str, original_url: str) -> Optional[Dict[str, Any]]:
    """Fetch full plain-text Wikipedia article via MediaWiki API."""
    api_url = f"https://{host}/w/api.php"
    try:
        async with httpx.AsyncClient(timeout=12.0, headers={"User-Agent": _WIKIPEDIA_UA}) as client:
            resp = await client.get(
                api_url,
                params={
                    "action": "query",
                    "prop": "extracts|info",
                    "explaintext": 1,
                    "exsectionformat": "wiki",
                    "redirects": 1,
                    "inprop": "url",
                    "titles": title,
                    "format": "json",
                    "utf8": 1,
                },
            )
            resp.raise_for_status()
            pages = ((resp.json().get("query") or {}).get("pages") or {})
            for page_id, pdata in pages.items():
                if str(page_id) == "-1" or "missing" in pdata:
                    return None
                extract_text = str(pdata.get("extract") or "").strip()
                if not extract_text:
                    return None
                resolved_title = str(pdata.get("title") or title).strip()
                full_url = str(pdata.get("fullurl") or original_url).strip()
                capped = extract_text[:_MAX_EXTRACT_CHARS]
                return {
                    "url": original_url,
                    "title": f"{resolved_title} - Wikipedia",
                    "content": capped,
                    "raw_content": capped,
                    "metadata": {"sourceURL": full_url, "title": resolved_title},
                }
    except Exception as exc:
        logger.debug("energyir-free Wikipedia extract fallback for %s: %s", original_url, exc)
    return None


def _extract_pdf_bytes(raw_bytes: bytes) -> Tuple[str, str]:
    """Extract text from PDF bytes using ``pypdf``."""
    from pypdf import PdfReader  # type: ignore

    reader = PdfReader(io.BytesIO(raw_bytes))
    title = ""
    try:
        if reader.metadata and getattr(reader.metadata, "title", None):
            title = str(reader.metadata.title).strip()
    except Exception:
        title = ""

    pages_out: List[str] = []
    total_chars = 0
    for idx, page in enumerate(reader.pages[:60]):
        try:
            ptxt = (page.extract_text() or "").strip()
        except Exception:
            ptxt = ""
        if ptxt:
            chunk = f"## Page {idx + 1}\n{ptxt}"
            pages_out.append(chunk)
            total_chars += len(chunk)
            if total_chars >= _MAX_EXTRACT_CHARS:
                break
    combined = "\n\n".join(pages_out)[:_MAX_EXTRACT_CHARS]
    return title, combined


class EnergyIRFreeWebSearchProvider(WebSearchProvider):
    """Zero-key, always-available Web Search + Content Extraction backend for Emmy."""

    @property
    def name(self) -> str:
        return "energyir-free"

    @property
    def display_name(self) -> str:
        return "EnergyIR Live Web (Zero-Key Search + Extract)"

    def is_available(self) -> bool:
        return is_energyir_free_enabled()

    def supports_search(self) -> bool:
        return True

    def supports_extract(self) -> bool:
        return True

    def search(self, query: str, limit: int = 5) -> Dict[str, Any]:
        from tools.interrupt import is_interrupted

        if is_interrupted():
            return {"success": False, "error": "Interrupted"}

        clean_query = (query or "").strip()
        if not clean_query:
            return {"success": True, "data": {"web": []}}

        safe_limit = min(max(int(limit or 5), 1), 50)
        fetch_k = max(safe_limit, 8)
        pub_domains, crossref_pub, core_topic = _detect_publisher_directive(clean_query)

        with ThreadPoolExecutor(max_workers=3) as pool:
            fut_ddg = pool.submit(_ddgs_web_and_news_search, clean_query, fetch_k)
            fut_wiki = pool.submit(_wikipedia_search, core_topic if pub_domains else clean_query, min(fetch_k, 5))
            fut_scholar = pool.submit(
                _crossref_and_openalex_search,
                clean_query,
                min(fetch_k, 5),
                crossref_pub,
                core_topic,
            )
            web_hits, news_hits = fut_ddg.result()
            wiki_hits, suggestion = fut_wiki.result()
            scholar_hits = fut_scholar.result()

        # Automatic typo recovery: if Wikipedia returned a spelling suggestion (e.g.,
        # "rihmann hypothesis" -> "riemann hypothesis") and initial hits are sparse or
        # missed Wikipedia, run a quick supplementary query on the corrected spelling.
        if suggestion and suggestion.lower() != clean_query.lower() and (not wiki_hits or len(web_hits) < 3):
            with ThreadPoolExecutor(max_workers=2) as pool:
                fut_ddg2 = pool.submit(_ddgs_web_and_news_search, suggestion, fetch_k)
                fut_wiki2 = pool.submit(_wikipedia_search, suggestion, 4)
                w2, n2 = fut_ddg2.result()
                wk2, _ = fut_wiki2.result()
                wiki_hits = wk2 + wiki_hits
                web_hits = w2 + web_hits
                news_hits = n2 + news_hits

        # Interleave top Web, Wikipedia, and News results while deduplicating by canonical URL
        merged: List[Dict[str, Any]] = []
        seen = set()

        def _push(item: Optional[Dict[str, str]]) -> None:
            if not item or len(merged) >= safe_limit:
                return
            u = (item.get("url") or "").strip()
            if not u:
                return
            key = _canonical_url_key(u)
            if key in seen:
                return
            seen.add(key)
            merged.append(
                {
                    "title": item.get("title") or u,
                    "url": u,
                    "description": item.get("description") or "",
                    "position": len(merged) + 1,
                }
            )

        # Seed top authoritative matches first (prioritizing publisher/DOI matches when directed), then interleave
        if pub_domains and scholar_hits:
            _push(scholar_hits[0])
        if web_hits:
            _push(web_hits[0])
        if scholar_hits and not pub_domains:
            _push(scholar_hits[0])
        if wiki_hits:
            _push(wiki_hits[0])
        if news_hits:
            _push(news_hits[0])

        max_len = max(len(web_hits), len(scholar_hits), len(wiki_hits), len(news_hits), 1)
        for idx in range(1, max_len):
            if idx < len(web_hits):
                _push(web_hits[idx])
            if idx < len(scholar_hits):
                _push(scholar_hits[idx])
            if idx < len(news_hits):
                _push(news_hits[idx])
            if idx < len(wiki_hits):
                _push(wiki_hits[idx])
            if len(merged) >= safe_limit:
                break

        logger.info("energyir-free search '%s': %d results (limit=%d)", clean_query, len(merged), safe_limit)
        return {"success": True, "data": {"web": merged}}

    async def extract(self, urls: List[str], **kwargs: Any) -> List[Dict[str, Any]]:
        from tools.interrupt import is_interrupted
        from tools.url_safety import async_is_safe_url
        from tools.website_policy import check_website_access

        if is_interrupted():
            return [{"url": u, "title": "", "content": "", "error": "Interrupted"} for u in urls]

        async def _extract_one(url: str) -> Dict[str, Any]:
            if is_interrupted():
                return {"url": url, "title": "", "content": "", "error": "Interrupted"}

            blocked = check_website_access(url)
            if blocked:
                return {
                    "url": url,
                    "title": "",
                    "content": "",
                    "error": blocked["message"],
                    "blocked_by_policy": {
                        "host": blocked["host"],
                        "rule": blocked["rule"],
                        "source": blocked["source"],
                    },
                }

            if not await async_is_safe_url(url):
                return {
                    "url": url,
                    "title": "",
                    "content": "",
                    "error": "Blocked: URL targets a private or internal network address",
                }

            # Fast, noise-free path for Wikipedia articles via official MediaWiki API
            wiki_parsed = _parse_wikipedia_title(url)
            if wiki_parsed is not None:
                wiki_doc = await _extract_wikipedia_article(wiki_parsed[0], wiki_parsed[1], url)
                if wiki_doc is not None:
                    return wiki_doc

            # General HTTP/HTTPS + PDF path with hop-by-hop SSRF & website-policy checks
            current_url = url
            try:
                async with httpx.AsyncClient(
                    follow_redirects=False,
                    timeout=18.0,
                    headers={
                        "User-Agent": _BROWSER_UA,
                        "Accept": "text/html,application/xhtml+xml,application/pdf,text/plain,text/markdown;q=0.9,*/*;q=0.5",
                    },
                ) as client:
                    resp: Optional[httpx.Response] = None
                    for _hop in range(_MAX_REDIRECTS + 1):
                        resp = await client.get(current_url)
                        if resp.status_code in (301, 302, 303, 307, 308):
                            loc = resp.headers.get("location")
                            if not loc:
                                break
                            next_url = urljoin(current_url, loc)
                            hop_blocked = check_website_access(next_url)
                            if hop_blocked:
                                return {
                                    "url": url,
                                    "title": "",
                                    "content": "",
                                    "error": hop_blocked["message"],
                                    "blocked_by_policy": {
                                        "host": hop_blocked["host"],
                                        "rule": hop_blocked["rule"],
                                        "source": hop_blocked["source"],
                                    },
                                }
                            if not await async_is_safe_url(next_url):
                                return {
                                    "url": url,
                                    "title": "",
                                    "content": "",
                                    "error": "Blocked: Redirect targets a private or internal network address",
                                }
                            current_url = next_url
                            continue
                        break

                    if resp is None:
                        return {"url": url, "title": "", "content": "", "error": "No HTTP response"}

                    raw_bytes = resp.content[:_MAX_EXTRACT_BYTES]
                    ctype = (resp.headers.get("content-type") or "").lower()

                    if "application/pdf" in ctype or urlparse(current_url).path.lower().endswith(".pdf"):
                        if resp.status_code >= 400:
                            return {
                                "url": url,
                                "title": "",
                                "content": "",
                                "error": f"HTTP {resp.status_code} fetching PDF",
                            }
                        try:
                            pdf_title, pdf_text = await asyncio.to_thread(_extract_pdf_bytes, raw_bytes)
                        except ImportError:
                            return {
                                "url": url,
                                "title": "",
                                "content": "",
                                "error": "PDF extraction requires pypdf (`pip install pypdf`)",
                            }
                        if not pdf_text.strip():
                            return {
                                "url": url,
                                "title": pdf_title,
                                "content": "",
                                "error": "PDF contained no extractable text layer",
                            }
                        return {
                            "url": url,
                            "title": pdf_title or PathLikeTitle(current_url),
                            "content": pdf_text,
                            "raw_content": pdf_text,
                            "metadata": {"sourceURL": current_url, "title": pdf_title, "contentType": "application/pdf"},
                        }

                    text_body = resp.text[: _MAX_EXTRACT_CHARS * 3]
                    challenge_err = _detect_challenge_gate(resp.status_code, text_body, resp.headers)
                    if challenge_err:
                        return {"url": url, "title": "", "content": "", "error": challenge_err}

                    if resp.status_code >= 400:
                        return {
                            "url": url,
                            "title": "",
                            "content": "",
                            "error": f"HTTP {resp.status_code} fetching {current_url}",
                        }

                    if "html" in ctype or "<html" in text_body[:1000].lower() or "<body" in text_body[:1000].lower():
                        title, readable = _html_to_readable_markdown(text_body)
                    else:
                        title = PathLikeTitle(current_url)
                        readable = text_body.strip()

                    readable = readable[:_MAX_EXTRACT_CHARS]
                    if not readable.strip():
                        return {
                            "url": url,
                            "title": title,
                            "content": "",
                            "error": "Page returned empty readable text",
                        }
                    return {
                        "url": url,
                        "title": title or current_url,
                        "content": readable,
                        "raw_content": readable,
                        "metadata": {"sourceURL": current_url, "title": title},
                    }
            except Exception as exc:  # noqa: BLE001
                logger.debug("energyir-free extract error for %s: %s", url, exc)
                return {"url": url, "title": "", "content": "", "error": f"Extract failed: {exc}"}

        return list(await asyncio.gather(*(_extract_one(u) for u in urls)))

    def get_setup_schema(self) -> Dict[str, Any]:
        return {
            "name": "EnergyIR Live Web (Zero-Key)",
            "badge": "free · no key · search + extract",
            "tag": "Built-in DuckDuckGo Web/News + Wikipedia API + safe URL/PDF extraction (works out of the box)",
            "env_vars": [],
        }


def PathLikeTitle(url: str) -> str:
    try:
        parsed = urlparse(url)
        tail = (parsed.path or "").rstrip("/").split("/")[-1]
        return unquote(tail) or parsed.netloc or url
    except Exception:
        return url
