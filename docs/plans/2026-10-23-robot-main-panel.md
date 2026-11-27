# Main-panel visual robot bridge implementation plan
Goal: Reuse the original Japanese apparel image panel, but require robot-authored prompts for future planning runs.
Architecture: Owner-scoped bridge bindings around design_robot plus a small main-panel JS adapter. Bounded steps/checkpoints avoid long all-pages HTTP requests. The robot's existing accept/render endpoints supply immutable provider tickets.
Tech stack: Python SQLite, existing authenticated HTTP upload/mutations, vanilla JS/Node tests.
1. Build bridge create/step/view with signature/idempotency/owner guards and bounded storyboard yield; no image jobs from planning.
2. Add frontend adapter for plan/create/resume, actual progress and per-page renderer submission/poll-result mapping; preserve originals, stale checks and saved settings.
3. Connect actual app.js planning/generation paths before legacy authoring; readiness, JP workbench and cancellation compatibility; show robot provenance and deep link.
4. Test actual call seams with fake provider/model, HTTP authentication, frontend orchestration and transport exactness; run robot/JP suites. Preserve active production jobs; request normal service restart for activation.

## Implemented / verified
- Authenticated suite-create / suite-step / suite-state wrap the independent design robot; four storyboard pages or three prompt pages per bounded call, with persisted idempotency keys.
- Main Japanese apparel planning branches to RobotSuiteBridge before the legacy planner. Generation adopts the current spec and uses robot/render tickets; original front polling, materials, model/quality/node settings remain.
- Robot source identity, original-file SHA256, stale plan rejection, exact resolvedPrompt, request deduplication, operation cancellation and terminal retry rules are covered by tests. Explicit manual prompt edits are carried as additional user requirements; generated template boilerplate is not another prompt author.
- Main panel shows tool provenance, analysis, global direction, per-image scene/mood/effects/copy/selling points and exact provider text. Same-project deep link opens the independent studio. Old images are archived on a new binding; a changed robot spec invalidates prior page output.
- UI read-only check: new flow banner and visual-robot director label are visible on localhost. No user planning/image request was submitted, existing user cancellation/task state was not changed.
- New backend routes require the user's normal service restart. No process was stopped/restarted by this task. This is an integration regression result, not a claim of production 34-image output quality.
