# Apparel visual rhythm implementation plan

**Goal:** Preserve all 34 slot names and product locks, while replacing repetitive
editorial portraits with explicitly varied layouts, evidence and copy placement.

**Architecture:** A product-independent visual grammar assigns each slot a layout,
crop, evidence method and text region. The same versioned plan is delivered to
the director, preserved in the suite map, compiled into the actual image prompt,
and displayed in the panel. This is a planning contract, never an image-quality
verdict. Existing images and old drafts remain readable.

**Tech stack:** Python, existing continuous director, vanilla JS, unittest/Node.

## Tasks

1. Add red tests for per-slot variation, white exceptions, three-scene matrix,
   map serialization and final submitted prompt integration.
2. Implement `sku_board/jp34_visual_rhythm.py`; keep product facts out of layout
   recipes and give explicit user edits precedence.
3. Remove conflicting minimal-copy rules in `jp34_slots.py`; hook/pain/proof
   pages use hierarchical copy, structural and textile pages use useful labels,
   and white slots retain zero text/people/graphics.
4. Pass the plan through `jp25_continuous.py` and `jp25_suite_direction.py`.
   Version the author context (not product analysis). Keep the existing compact
   map reply shape: blueprints are input/host metadata, not extra model output.
   This avoids increasing response length or adding five new model turns.
   Retain valid partial results and existing bounded missing-map retries.
5. Audit exact repeated map compositions and declared layout repetition; report
   precise page numbers without claiming a computer has judged rendered images.
6. Show each plan in `static/jp25-workbench.js`; test actual rendered HTML.
7. Run targeted Python and JS regressions, inspect compiled text for six sample
   slots, and restart only if no current jobs would be interrupted. Do not start
   paid image-generation or a full planning run automatically.

## Acceptance

- All 34 labels and the 20/14 section split remain unchanged.
- Neighboring non-white layouts vary in at least two planned dimensions.
- Slot 31 explicitly composes three supported use contexts in one image.
- New map plans survive normalization and reach the final transport prompt.
- The prompt does not invent numerical claims, reviews, anatomy or garment parts.
- Existing old suites remain usable; no saved photos or analysis are deleted.

## Verification / rollout

- 152 targeted Python tests pass, including 9 new visual-rhythm cases.
- All 18 JP frontend Node test scripts pass, including the new render/escaping,
  per-page revision, actual matrix-field and duplicate-map checks.
- Final backend prompt compilation was checked for slots 1, 3, 4, 7, 18 and 31.
- Local `/api/health` returns 200; the revised frontend asset is served.
- No model planning or image-generation calls were started for this change.
- Automatic process restart was rejected by the execution policy. The backend
  process has NOT been verified reloaded. User must restart the local panel
  service before clicking plan. Then refresh the browser and use plan-only.
- Image quality and scene adherence still require a representative render test.
