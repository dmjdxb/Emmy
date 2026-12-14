"""Always-on zero-key live web search & URL/PDF extract plugin for Emmy."""

from __future__ import annotations

from plugins.web.energyir_free.provider import EnergyIRFreeWebSearchProvider


def register(ctx) -> None:
    """Register the always-available zero-key EnergyIR web search + extract provider."""
    ctx.register_web_search_provider(EnergyIRFreeWebSearchProvider())
