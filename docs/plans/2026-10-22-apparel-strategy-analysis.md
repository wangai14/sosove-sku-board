# Apparel strategy-analysis implementation plan

**Goal:** Extend the existing creative-brief turn with customer, visual-style,
main-carousel and detail-page strategies that actually guide page authorship.

**Architecture:** A small versioned strategy object lives inside creativeBrief.
Normalize four bounded blocks, display missing coverage honestly, pass the whole
brief to the existing page author and compile a section-specific summary into
the actual prompt. No additional model pass, fake market research or image
generation is introduced. Legacy/partial strategies do not invalidate otherwise
valid saved work. A new context version applies on the next requested planning.

**Tech stack:** Python, unittest, existing JS workbench, Node tests.

## Tasks

1. Red tests for schema, old-brief compatibility, malformed/partial responses,
   main/detail routing and compiled-prompt roundtrips.
2. Add `sku_board/jp25_strategy.py` with strict bounded text/list normalization,
   coverage reporting and a concise section-specific production block.
3. Extend `jp25_workbench.py` and `jp25_continuous.py` to request the four blocks
   in the existing brief turn; keep product facts and creative hypotheses separate.
4. Preserve the strategy through backend page normalization; retain source-point
   priority in prompt budgets and do not print internal strategy text as copy.
5. Render four clearly labelled cards with proposed/partial/legacy notices.
   Test escaping and actual HTML output, not just source-string existence.
6. Run regressions. No automatic service restart after its previous policy
   rejection; report the backend reload and live generation as pending.

## Acceptance

- No additional director invocation solely for the new strategy fields.
- Strategies route through actual section metadata (34 = 20/14; legacy = 10/15).
- White/product-only pages never acquire a human or marketing text from strategy.
- Explicit user/reference identity, source facts and approved literal copy win.
- Missing fields show pending and do not silently produce a complete-analysis badge.
- No verified consumer research, material test or customer-review claims are invented.

## Verification

- 161 targeted Python tests passed; all 18 JP frontend Node scripts passed.
- Nine strategy tests include normalization, partial/legacy coverage, identical
  section strategies, same-turn author invocation count, white-frame isolation,
  final prompt/serialization and the public plan-result-to-panel boundary.
- Old complete creative caches are routed to the resumable cached-analysis path
  when their author context lacks current policies. Product analysis is retained;
  the outdated creative prompts are not silently returned as the enhanced plan.
- UI strings are escaped and four cards collapse to one column on narrow screens.
- No live model requests or image generation were submitted. Backend reload and
  live render quality remain unverified; the earlier restart rejection is respected.
