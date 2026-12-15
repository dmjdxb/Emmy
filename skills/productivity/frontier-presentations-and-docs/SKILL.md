---
name: frontier-presentations-and-docs
description: "Author executive & graduate-research-grade .pptx presentations, .docx reports, .pdf manuscripts, .xlsx workbooks, and .html decks with 600-DPI equations, inline data charts, vector flowcharts, styled tables, verified citations, and closed-loop visual QA."
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [pptx, docx, pdf, xlsx, presentation, slides, whitepaper, report, scientific-publishing, keynote, openai-standard]
---

# Frontier Presentations & Documents Studio (`create_document` + `inspect_document_visuals`)

Use this skill whenever creating, upgrading, or auditing **any** `.pptx`, `.docx`, `.pdf`, `.xlsx`, or `.html` deliverable. Never produce shallow slogan bullets, repetitive 2-box slides, missing equations, or unverified `...` citations.

## 1. Non-Negotiable Quality Bar (OpenAI / Graduate Seminar Standard)

1. **Bridge Accessible Intuition to Exact Formalism**:
   - Even when asked for a "layman's" or executive guide, NEVER dumb science down into vague clichés or misstate open vs. solved problems (e.g., distinguish solved 2D Navier–Stokes global regularity [Leray 1934; Ladyzhenskaya 1959] where vortex stretching vanishes $(\boldsymbol{\omega}\cdot\nabla)\mathbf{u}\equiv 0$, from the open 3D Clay Millennium Problem [Fefferman 2000], from computer-assisted Banach-space radii-polynomial smoothness proofs in bounded parameter regimes).
   - Pair every physical analogy with exact governing equations, physical units, and concrete mechanisms (18–28 words per bullet/card, starting with a `Bold Lead:`).
2. **Mandatory Visual Diversity Across `.pptx` Decks (`8–12` slides)**:
   - Choose a topic-matched theme: `midnight_executive`, `oxford_navy`, `teal_research`, `nature_ivory`, `dark`, or `light`.
   - Vary layouts deliberately — NEVER repeat `comparison` more than twice consecutively:
     - **Equation Decomposition (`equation` / `equations` + `left_bullets` / `right_bullets`)**: Full-width 600-DPI LaTeX banner on top + Left-Hand Side vs. Right-Hand Side term cards below.
     - **Quantitative Chart Slide (`chart` or `function_plot` + `bullets`)**: Inline 600-DPI Matplotlib figure on the right (`type: "line" | "bar" | "scatter"`, real computed `x` and `series` arrays, `x_label`, `y_label`) + physical interpretation on the left!
     - **KPI Metric Callouts (`metrics` + `takeaway`)**: 3–4 hero stat cards (`{value, label, delta}`) + synthesis takeaway.
     - **Vector Process Flow (`steps` + `takeaway`)**: 3–5 connected stages (`["Stage 1: ...", "Stage 2: ...", ...]`) rendered with vector arrow connectors.
     - **Executive Data Matrix (`table` + `takeaway`)**: 2D list-of-lists `[["Header 1", "Header 2", "Header 3"], ["Row 1...", ...]]` with concrete quantitative comparisons.
     - **2×2 Bento Feature Grid (`bullets` of 4 `"Lead: Detailed explanation..."` items)**.
     - **Verified References (`layout: "references"`, `bullets` or top-level `references`)**: Complete, real bibliographic citations (author, year, full title, venue/DOI) — ZERO truncated `...` strings!
3. **Executive `.docx` & `.pdf` Standards**:
   - Structure `.docx` and `.pdf` deliverables into 6–10 substantive sections with multi-sentence analytical `paragraphs`, shaded `callout` / `theorem` boxes, 600-DPI LaTeX `equations`, inline quantitative `chart`s with `caption`s, 2D `table`s, and verified `references`.
4. **Closed-Loop Visual & Structural QA**:
   - Inspect `qa_audit` returned by `create_document` (or call `inspect_document_visuals(path=...)` which rasterizes every `.pptx` slide to `1333x750` PNGs + `contact_sheet.png`).
   - If `qa_audit.passed` is `false` or `qa_audit.issues` is non-empty, fix every flagged slide/section and re-run `create_document` before presenting the final link to the user.
