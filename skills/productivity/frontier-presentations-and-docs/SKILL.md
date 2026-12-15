---
name: frontier-presentations-and-docs
description: Art-directed executive, investor, consulting, and graduate-seminar standards for PowerPoint (.pptx), Word (.docx), Typst/LaTeX PDF (.pdf), Excel (.xlsx), and HTML5 decks.
version: 2.0.0
platforms: [macos, linux, windows]
metadata:
  hermes:
    tags: [presentation, powerpoint, pptx, docx, pdf, design, investor-pitch, keynote, charts, equations]
---

# Frontier Presentations & Documents Skill (OpenAI / Sequoia / McKinsey / MIT Standard)

Apply these art-direction and structural rules whenever creating `.pptx`, `.docx`, `.pdf`, `.xlsx`, or `.html` deliverables via `create_document`, `create_scientific_paper`, or `create_scientific_figure`.

## 1. Audience-Matched Design Systems (NEVER Stamp Out One Cookie-Cutter Dark Theme)
Match `theme`, `kicker`, and `brand_name` to the audience and purpose:
- **Investor / Venture / Series A / Fundraising (`theme="investor_sequoia"`)**: Dark obsidian-cobalt Hero Cover + crisp warm-alabaster light body slides, elevated white cards, native editable charts, `kicker="INVESTOR PRESENTATION"`.
- **Platform / Product / Software Launch (`theme="openai_swiss"`)**: Minimalist Swiss stone-white architectural hairline grid, indigo & teal accents, `kicker="PLATFORM & ARCHITECTURE BRIEF"`.
- **Executive Strategy / Board / Consulting (`theme="mckinsey_boardroom"`)**: Deep navy top Action-Title banner over crisp white consulting body slides, `kicker="EXECUTIVE STRATEGY BRIEF"`.
- **EnergyIR / PhysIR / MathIR Deep-Tech (`theme="energyir_signature"`)**: Obsidian & gold hero cover + titanium light body slides with gold & emerald verification accents, `brand_name="EnergyIR · PhysIR · MathIR"`.
- **University / Theorem / Physics Seminar (`theme="academic_keynote"`)**: Warm ivory canvas with Stanford/MIT crimson & navy accents and serif headings, `kicker="RESEARCH SEMINAR"`.
- **Climate / Grid / Sustainability (`theme="emerald_climate"`)** or **Narrative Keynote (`theme="editorial_terracotta"`)**.
- **Dark Keynote (`theme="midnight_executive"` or `"teal_research"`)**: Use ONLY when the user explicitly requests a dark presentation.
- **Custom Corporate Branding**: Pass `brand_colors: {"bg": "#...", "card": "#...", "fg": "#...", "accent": "#...", "hero_bg": "#..."}` or `template_path: "/path/to/master.pptx"` whenever the user specifies brand hex colors or a master `.pptx`.

## 2. Slide Layout Variety & Visual Elements (9–12 Slides)
Never repeat `comparison` more than twice in a deck. Combine:
1. **Hero Cover** (`title`, `subtitle`, contextual `kicker`, optional `verification_badge`).
2. **4-Card Bento Executive Thesis (`bento_cards`)**: 4 substantive 18–26 word cards (`"Topic Lead: Concrete mechanism and quantitative impact..."` — never write the literal placeholder `"Bold Lead"`).
3. **Architecture Layer Cake (`architecture_stack`)**: `layers: ["Layer 4 — Applications: ...", "Layer 3 — Formal Kernel: ...", "Layer 2 — Compiler IR: ...", "Layer 1 — Silicon & GPU: ..."]` + `takeaway`.
4. **Native Editable PowerPoint Chart (`split_figure` / `chart`)**: `chart: {"type": "column"|"bar"|"line"|"doughnut", "title": "...", "categories": [...], "series": [{"label": "...", "values": [...]}]}` + left-side analytical `bullets`.
5. **KPI Metrics (`kpi_metrics`)**: 3–4 exact `metrics: [{"value": "...", "label": "...", "delta": "..."}]` + `takeaway` (never invent fake `±` error bars on exact proven bounds).
6. **600-DPI Mathematical Spotlight (`equation_spotlight`)**: Pass clean single-escaped LaTeX in `equations: [r"\frac{\partial u}{\partial t} = ...", r"\|u\|_{L^2} \leq ..."]` (1 equation per list element, NEVER double-escape `\\frac` and NEVER pipe-concatenate `eq1 | eq2`) + `left_title`/`left_bullets` and `right_title`/`right_bullets` explaining every symbol in plain English.
7. **Connected Process Pipeline (`pipeline`)** or **Milestone Roadmap (`timeline`)**: `steps: [...]` or `milestones: ["Q1: ...", "Q2: ...", ...]` + `takeaway`.
8. **Multi-Row Benchmark / Competitive Moat Table (`table`)**: 1 header row + at least 4 complete data rows (`>= 4` columns).
9. **Verified References (`references`)**: Complete real citations (`Author (Year). Title. Venue.`) — never truncate with `...` or guess citations.

## 3. Immediate Clickable Delivery & Cross-Channel Sharing
- Always include the clickable Markdown link (`[filename.ext](file:///abs/path/filename.ext)`) in your reply so the user can open or download it in 1 click without asking *"where is it?"*.
- When the user asks to send a presentation, report, figure, or message to their **WhatsApp** or **Slack**, call `send_message(target="whatsapp", file_path="/abs/path/to/file.pptx", message="Here is your presentation.")` directly.
