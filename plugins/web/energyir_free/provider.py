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


def _ddgs_web_and_news_search(query: str, max_results: int) -> Tuple[List[Dict[str, str]], List[Dict[str, str]]]:
    """Run DuckDuckGo Web + News search via ``ddgs`` (or httpx Lite fallback if absent)."""
    web_hits: List[Dict[str, str]] = []
    news_hits: List[Dict[str, str]] = []
    try:
        from ddgs import DDGS  # type: ignore

        with DDGS() as client:
            try:
                for hit in client.text(query, max_results=max_results):
                    url = str(hit.get("href") or hit.get("url") or "").strip()
                    if url:
                        web_hits.append(
                            {
                                "title": str(hit.get("title") or "").strip(),
                                "url": url,
                                "description": str(hit.get("body") or "").strip(),
                            }
                        )
            except Exception as exc:
                logger.debug("energyir-free ddgs.text error: %s", exc)

            try:
                for hit in client.news(query, max_results=min(max_results, 6)):
                    url = str(hit.get("url") or hit.get("href") or "").strip()
                    if url:
                        src = str(hit.get("source") or "").strip()
                        dt = str(hit.get("date") or "").strip()
                        prefix = " · ".join(p for p in (src, dt) if p)
                        body = str(hit.get("body") or "").strip()
                        desc = f"[{prefix}] {body}".strip() if prefix else body
                        news_hits.append(
                            {
                                "title": str(hit.get("title") or "").strip(),
                                "url": url,
                                "description": desc,
                            }
                        )
            except Exception as exc:
                logger.debug("energyir-free ddgs.news error: %s", exc)
        return web_hits, news_hits
    except ImportError:
        pass
    except Exception as exc:
        logger.debug("energyir-free DDGS init error: %s", exc)

    # Pure-httpx fallback when ddgs package is not installed
    try:
        resp = httpx.post(
            "https://lite.duckduckgo.com/lite/",
            data={"q": query},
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
                if href and raw_title:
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

        with ThreadPoolExecutor(max_workers=2) as pool:
            fut_ddg = pool.submit(_ddgs_web_and_news_search, clean_query, fetch_k)
            fut_wiki = pool.submit(_wikipedia_search, clean_query, min(fetch_k, 5))
            web_hits, news_hits = fut_ddg.result()
            wiki_hits, suggestion = fut_wiki.result()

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

        # Seed top authoritative Wikipedia match + top web + top news first, then drain remaining
        if web_hits:
            _push(web_hits[0])
        if wiki_hits:
            _push(wiki_hits[0])
        if news_hits:
            _push(news_hits[0])

        max_len = max(len(web_hits), len(wiki_hits), len(news_hits))
        for idx in range(1, max_len):
            if idx < len(web_hits):
                _push(web_hits[idx])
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
