---
name: dogfood
description: Exercise an authorized product workflow and document reproducible usability and functional failures.
---

Use a disposable test profile with synthetic inputs. Record the build, platform, expected outcome and the shortest reproducible sequence. Check normal use, missing input, restart and recovery. Compare displayed results with saved state.

Use browser_console to correlate errors with user actions. When the user requests screenshots, redact private content and annotate the affected controls. Check keyboard focus, accessible labels and layout at narrow widths. Stop before spending money, publishing data or affecting live users without authorization.

Classify findings using [the taxonomy](references/issue-taxonomy.md) and capture each issue in [the report](templates/dogfood-report-template.md). Repeat the original sequence after a repair and record any remaining uncertainty.
