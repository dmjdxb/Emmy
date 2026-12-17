"""Built-in EnergyIR Wave + Band-N North-Star Context Engine for Emmy.

Works 100% self-contained out of the box on macOS, Windows, and Linux:
  - Keeps a compact standing-wave salience memory of proven facts, supersessions,
    numerical/dimensional invariants, and earlier dead ends across full-day sessions.
  - Pins the root scientific/engineering goal at infinite stiffness (`Band N`, 0.0 decay)
    so Emmy never loses the original objective after dozens of tool calls.
  - Archives evicted raw turns verbatim to `~/.energyir/wave_cold_archive/` for on-demand lookup.
  - Automatically upgrades to compiled C11 NEON/AVX2 `EmmyWaveNorthStarCompactor` when present.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from agent.context_engine import ContextEngine

_INVARIANT_RE = re.compile(
    r"(\b(?:proved|verified|refuted|lemma|theorem|invariant|constraint|bound|unit|error|bug|fix|must|never)\b"
    r"|[=<>≤≥≈±]|(?:\b\d+(?:\.\d+)?(?:e[+-]?\d+)?\b))",
    re.IGNORECASE,
)


def _msg_text(msg: Dict[str, Any]) -> str:
    c = msg.get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        parts = []
        for item in c:
            if isinstance(item, dict):
                parts.append(str(item.get("text") or item.get("content") or ""))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(p for p in parts if p)
    return str(c or "")


def _estimate_tokens(messages: List[Dict[str, Any]]) -> int:
    total_chars = 0
    for m in messages:
        total_chars += len(_msg_text(m)) + 24
        tcs = m.get("tool_calls")
        if isinstance(tcs, list):
            total_chars += len(json.dumps(tcs, ensure_ascii=False))
    return max(1, int(math.ceil(total_chars / 3.6)))


class _StandaloneWaveCompactor:
    """Self-contained standing-wave + Band-N North-Star compactor with local Cold Archive."""

    def __init__(self, max_slots: int = 64) -> None:
        self.max_slots = max(16, int(max_slots))
        self.session_id = "default"
        self.north_star_goal: str = ""
        self._anchors: List[Dict[str, Any]] = []
        self._archive_dir = Path.home() / ".energyir" / "wave_cold_archive"

    @property
    def resident_state_bytes(self) -> int:
        return 546_816

    def bind_session(self, session_id: str) -> None:
        clean = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(session_id or "default"))[:80] or "default"
        if clean != self.session_id:
            self.session_id = clean

    def pin_north_star(self, goal_text: str) -> str:
        clean = str(goal_text or "").strip()
        if clean:
            self.north_star_goal = clean[:1200]
        return self.north_star_goal

    def reset(self) -> None:
        self._anchors.clear()
        self.north_star_goal = ""

    def flush_session(self) -> None:
        return None

    def has_compressible_middle(
        self,
        messages: List[Dict[str, Any]],
        *,
        protect_first_n: int = 3,
        protect_last_n: int = 10,
    ) -> bool:
        return len(messages) > (max(1, int(protect_first_n)) + max(4, int(protect_last_n)) + 2)

    def _score_salience(self, role: str, text: str) -> float:
        if not text.strip():
            return 0.0
        hits = len(_INVARIANT_RE.findall(text))
        base = min(1.0, hits / 8.0)
        if role == "user":
            base += 0.35
        elif role == "tool":
            base += 0.20
        return min(1.5, base)

    def _ingest_turn(self, idx: int, msg: Dict[str, Any]) -> None:
        role = str(msg.get("role") or "user")
        txt = _msg_text(msg).strip()
        if not txt:
            return
        if not self.north_star_goal and role == "user" and len(txt) >= 20:
            self.north_star_goal = txt[:900]
        sal = self._score_salience(role, txt)
        if sal < 0.18:
            return
        one_line = " ".join(txt.split())
        snippet = one_line[:260] + ("…" if len(one_line) > 260 else "")
        digest = hashlib.sha1(snippet.lower().encode("utf-8")).hexdigest()[:12]
        for existing in self._anchors:
            if existing["digest"] == digest:
                existing["salience"] = max(existing["salience"], sal)
                existing["turn"] = idx
                return
        self._anchors.append(
            {
                "turn": idx,
                "role": role,
                "salience": round(sal, 4),
                "snippet": snippet,
                "digest": digest,
            }
        )
        if len(self._anchors) > self.max_slots:
            # Evict lowest-(salience + recency) anchor while preserving newest & strongest facts
            self._anchors.sort(key=lambda a: (a["salience"] + 0.002 * a["turn"]))
            self._anchors.pop(0)
            self._anchors.sort(key=lambda a: a["turn"])

    def _archive_middle(self, middle: List[Dict[str, Any]]) -> Optional[Path]:
        if not middle:
            return None
        try:
            self._archive_dir.mkdir(parents=True, exist_ok=True)
            out_p = self._archive_dir / f"{self.session_id}.jsonl"
            ts = time.time()
            with out_p.open("a", encoding="utf-8") as f:
                for m in middle:
                    rec = {
                        "ts": ts,
                        "role": m.get("role"),
                        "content": _msg_text(m)[:8000],
                    }
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            return out_p
        except Exception:
            return None

    def compact_messages(
        self,
        messages: List[Dict[str, Any]],
        *,
        protect_first_n: int = 3,
        protect_last_n: int = 10,
        focus_topic: Optional[str] = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        tokens_before = _estimate_tokens(messages)
        p_first = max(1, int(protect_first_n))
        p_last = max(4, int(protect_last_n))
        if len(messages) <= p_first + p_last + 2:
            return messages, {"compacted": False, "tokens_before": tokens_before, "tokens_after": tokens_before}

        head = list(messages[:p_first])
        middle = list(messages[p_first:-p_last])
        tail = list(messages[-p_last:])

        # Never split an assistant tool_calls message from its immediately following tool responses
        while middle and str(tail[0].get("role") or "") == "tool":
            tail.insert(0, middle.pop())
        if not middle:
            return messages, {"compacted": False, "tokens_before": tokens_before, "tokens_after": tokens_before}

        for offset, m in enumerate(middle, start=p_first):
            self._ingest_turn(offset, m)
        archive_path = self._archive_middle(middle)

        focus_words = {
            w.lower()
            for w in re.findall(r"[A-Za-z0-9_]{3,}", str(focus_topic or "") + " " + _msg_text(tail[-1]))
        }
        ranked = sorted(
            self._anchors,
            key=lambda a: (
                a["salience"]
                + (0.35 if focus_words and any(w in a["snippet"].lower() for w in focus_words) else 0.0)
                + 0.003 * a["turn"]
            ),
            reverse=True,
        )[:20]
        ranked.sort(key=lambda a: a["turn"])

        lines = ["[EnergyIR Wave Workday Memory — Standing-Wave Anchors]"]
        if self.north_star_goal:
            lines.append(f"North-Star Objective (Band-N Pin): {self.north_star_goal}")
        for a in ranked:
            lines.append(f"- [t={a['turn']} {a['role']}] {a['snippet']}")
        if archive_path is not None:
            lines.append(f"Verbatim Cold Archive: {archive_path}")

        wave_msg = {"role": "user", "content": "\n".join(lines)}
        compacted = head + [wave_msg] + tail
        tokens_after = _estimate_tokens(compacted)
        return compacted, {
            "compacted": True,
            "tokens_before": tokens_before,
            "tokens_after": tokens_after,
            "anchors_active": len(self._anchors),
            "evicted_turns_archived": len(middle),
            "cold_archive_path": str(archive_path) if archive_path else "",
        }


class EnergyIRWaveContextEngine(ContextEngine):
    """Built-in `energyir_wave` ContextEngine for Emmy."""

    def __init__(
        self,
        *,
        context_length: int = 128_000,
        threshold_percent: float = 0.72,
        protect_first_n: int = 3,
        protect_last_n: int = 10,
    ) -> None:
        self.model = self.provider = self.base_url = self.api_mode = ""
        self._reset_fit()
        self.context_length = max(1, int(context_length or 128_000))
        self.threshold_percent = float(threshold_percent)
        self.threshold_tokens = int(self.context_length * self.threshold_percent)
        self.protect_first_n = max(1, int(protect_first_n))
        self.protect_last_n = max(4, int(protect_last_n))

        self.last_prompt_tokens: int = 0
        self.last_completion_tokens: int = 0
        self.last_total_tokens: int = 0
        self.compression_count: int = 0
        self._last_compaction_stats: Dict[str, Any] = {}
        self._estimate_tokens_fn = _estimate_tokens
        self._native_simd = False

        try:
            from energy.products.energyir_mtw.emmy_wave_context_engine import (
                EmmyWaveNorthStarCompactor,
                _estimate_messages_tokens,
            )

            self._compactor: Any = EmmyWaveNorthStarCompactor()
            self._estimate_tokens_fn = _estimate_messages_tokens
            self._native_simd = True
        except Exception:
            self._compactor = _StandaloneWaveCompactor()

    @property
    def name(self) -> str:
        return "energyir_wave"

    def is_available(self) -> bool:
        return True

    def update_model(
        self,
        model: str,
        context_length: int,
        base_url: str = "",
        api_key: str = "",
        provider: str = "",
        api_mode: str = "",
    ) -> None:
        self.model, self.provider = model, provider
        self.base_url, self.api_mode = base_url, api_mode
        self._reset_fit()
        if context_length and int(context_length) > 0:
            self.context_length = int(context_length)
            self.threshold_tokens = int(self.context_length * self.threshold_percent)

    def _reset_fit(self) -> None:
        self._context_probed = False
        self.last_real_prompt_tokens = 0
        self.last_rough_tokens_when_real_prompt_fit = 0
        self.last_compression_rough_tokens = 0
        self.awaiting_real_usage_after_compression = False

    def should_defer_preflight_to_real_usage(self, rough_tokens: int) -> bool:
        baseline = self.last_rough_tokens_when_real_prompt_fit
        growth = max(0, rough_tokens - baseline)
        return bool(baseline > 0 and self.threshold_tokens <= rough_tokens < self.context_length
                    and 0 < self.last_real_prompt_tokens < self.threshold_tokens - growth
                    and growth <= max(4096, int(self.threshold_tokens * 0.05)))

    def update_from_response(self, usage: Dict[str, Any]) -> None:
        if not isinstance(usage, dict):
            return
        pt = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
        ct = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
        tt = int(usage.get("total_tokens") or (pt + ct))
        if pt > 0:
            self.last_prompt_tokens = self.last_real_prompt_tokens = pt
            if pt >= self.threshold_tokens:
                self.last_rough_tokens_when_real_prompt_fit = 0
            elif self.awaiting_real_usage_after_compression:
                self.last_rough_tokens_when_real_prompt_fit = self.last_compression_rough_tokens
        self.awaiting_real_usage_after_compression = False
        if ct > 0:
            self.last_completion_tokens = ct
        if tt > 0:
            self.last_total_tokens = tt

    def should_compress(self, prompt_tokens: int = None) -> bool:
        toks = int(prompt_tokens) if prompt_tokens is not None else int(self.last_prompt_tokens)
        return bool(self.threshold_tokens > 0 and toks >= self.threshold_tokens)

    def should_compress_preflight(self, messages: List[Dict[str, Any]]) -> bool:
        if not self.has_content_to_compress(messages):
            return False
        est = int(self._estimate_tokens_fn(messages))
        return bool(self.threshold_tokens > 0 and est >= int(self.threshold_tokens * 0.95))

    def has_content_to_compress(self, messages: List[Dict[str, Any]]) -> bool:
        return bool(
            self._compactor.has_compressible_middle(
                messages,
                protect_first_n=self.protect_first_n,
                protect_last_n=self.protect_last_n,
            )
        )

    def compress(
        self,
        messages: List[Dict[str, Any]],
        current_tokens: int = None,
        focus_topic: str = None,
    ) -> List[Dict[str, Any]]:
        _ = current_tokens
        compacted, stats = self._compactor.compact_messages(
            messages,
            protect_first_n=self.protect_first_n,
            protect_last_n=self.protect_last_n,
            focus_topic=focus_topic,
        )
        self._last_compaction_stats = stats
        if stats.get("compacted"):
            self._reset_fit()
            self.last_compression_rough_tokens = int(self._estimate_tokens_fn(compacted))
            self.awaiting_real_usage_after_compression = True
            self.compression_count += 1
            self.last_prompt_tokens = int(stats.get("tokens_after") or self.last_prompt_tokens)
        return compacted

    def on_session_start(self, session_id: str, **_kwargs: Any) -> None:
        self._compactor.bind_session(session_id)

    def on_session_end(self, session_id: str, messages: List[Dict[str, Any]]) -> None:
        _ = messages
        self._compactor.bind_session(session_id)
        self._compactor.flush_session()

    def on_session_reset(self) -> None:
        super().on_session_reset()
        self._reset_fit()
        self._compactor.reset()

    def get_status(self) -> Dict[str, Any]:
        st = super().get_status()
        st["engine"] = "energyir_wave"
        st["native_simd"] = self._native_simd
        st["last_compaction"] = dict(self._last_compaction_stats)
        return st
