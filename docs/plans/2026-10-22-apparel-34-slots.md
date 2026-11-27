# Apparel 34-slot Implementation Plan

**Goal:** New local apparel landing tasks follow the supplied 34-slot order: 20 carousel frames and 14 detail frames.

**Architecture:** Add a versioned, product-neutral slot profile. Use it only for 34-frame apparel plans; preserve explicit legacy 25-frame jobs and their saved images. Carry slot purpose, crop, text policy, human presence and source bindings through planning, normalization, authoring and final rendering. No image-generation API calls during verification.

**Tech Stack:** Python unittest, vanilla JavaScript, Node contract tests.

## Tasks
1. Add failing profile tests covering exact order, 20/14 sections, source routing, white-background text/human policy and legacy compatibility.
2. Implement `sku_board/jp34_slots.py`; connect backend construction/source binding and persist profile metadata.
3. Route storyboard, creative context and final contract by slot; remove legacy all-pages-copy requirements for this profile only.
4. Default new UI/API tasks to 34; preserve selected legacy counts. Display actual role/section and 34-slot guidance.
5. Run Python/Node regressions and syntax checks; inspect local HTTP/UI without submitting paid jobs. Record any unverified live-generation behavior.

## Acceptance
- 01–20 main, 21–34 detail; screenshot names preserved (copy names are independent slots).
- White-background slots are product-only and text-free; material/structure/lifestyle have distinct production instructions.
- Source binding never changes the slot purpose or invents claims for trust/color/white slots.
- Old 25-frame plans retain their route and saved output.

## Verification (2026-10-22)
- New profile: 13 Python tests pass, including actual backend dispatch with a mocked provider (white slot 18 sends no-human/no-text prompt).
- Targeted profile/count/storyboard/carousel/continuous-director suite: 87 tests pass.
- 15 existing JP frontend scripts plus the new 34-slot script pass; JS and Python syntax checks pass.
- Broader JP regression: 307 tests, one skipped, one error in `test_jp25_content_boundary.ContentBoundaryTests.test_real_dispatch_uses_text_identity_and_person_only_without_other_point` (legacy source revalidation). It also reproduces when temporarily configuring the old default count of 25 in the test process. No claim of a fully green broader suite.
- Local service restarted with `--skip-startup-cleanup`; no active local image jobs were present. Browser confirms new 34-frame draft and 20/14 monitor; prior 25-frame tasks remain visible.
- No real image-generation or director-model request was submitted. Final visual quality still needs sample generation with actual product inputs.
