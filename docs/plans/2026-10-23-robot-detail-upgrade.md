# Apparel Robot Detail Upgrade Implementation Plan

**Goal:** Turn the existing apparel robot into an evidence-led detail-page planner with precise per-page source selection.

**Architecture:** Add a pure policy module used by the existing analysis, storyboard and writer; keep immutable prompt adoption and render ticket verification. Existing signed projects and jobs remain unchanged unless explicitly replanned. Edit in the existing dirty checkout because the current robot implementation is uncommitted and absent from a clean worktree; do not stage unrelated work.

**Tech Stack:** Python, unittest, existing SQLite artifact store; JavaScript/Node frontend checks.

## Task 1 — Lock down policy and reference behavior
Create sku_board/tests/test_robot_detail_policy.py. Assert 14/20 decision roadmaps, auto usage vs selected identity, per-page source subset and exact renderer numbering, preservation of legacy source transport, unsupported metric/testimonial checks, and unchanged saved artifacts. Run the new tests red.

## Task 2 — Implement deterministic policy
Create sku_board/robot_detail_policy.py. Add decision chapters, source-role resolution, reference selection/remapping, source numeric claim validation, and observable quality warnings. No image API calls.

## Task 3 — Connect existing planner and renderer
Modify sku_board/design_robot.py and robot_main_panel.py. Supply policy contexts; preserve creative fields and exact copy; select image bytes in matching immutable-ticket order; expose review/version. Keep old prompts readable and renderable as signed.

## Task 4 — Show evidence in UI
Modify visual-director.js/html and tests: policy activation state, page source bindings, buying-question/evidence/quality warnings. Escape every dynamic value. No paid generation or automatic replanning.

## Task 5 — Regression and activation
Run robot, creative, bridge, studio and global-style Python tests; run real 34-page merge/scheduler and frontend tests. Verify a local preview without touching production state. Backend changes activate only after normal user launcher restart; do not kill the service. Record exact test outcomes and remaining activation step.
