"""Built-in EnergyIR Scientific Cover & Concept Art Image Generation Plugin."""

from __future__ import annotations

from plugins.image_gen.energyir_visual.provider import EnergyIRVisualImageGenProvider


def register(ctx) -> None:
    ctx.register_image_gen_provider(EnergyIRVisualImageGenProvider())
