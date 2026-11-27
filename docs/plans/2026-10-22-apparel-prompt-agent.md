# Apparel Prompt Agent Implementation Plan

**Goal:** Add a real image-aware conversation robot to the existing apparel task, exposing global style and independent page briefs/prompts before explicit per-page generation.

**Architecture:** Keep the existing workbench and uploads. An owner-scoped stored chat session calls the configured director with bounded reference images, current requirements, saved analysis and curated Obsidian context. Proposals are normalized to the 34 existing roles and remain unaccepted until the user adopts them. Rendering uses immutable accepted prompt/reference snapshots and the existing background image job transport; chatting never creates an image job.

**Tech Stack:** Existing Python HTTP auth/upload handlers, SQLite artifact store, director transport, image jobs, vanilla JS/CSS. No new dependencies, scheduler, model credentials or separate app.

## Sequential tasks

1. Add failing tests for image-bearing director requests, role/prompt schema, targeted revisions, missing-page preservation, owner isolation, optimistic revision, request-id deduplication, acceptance and immutable render tickets.
2. Implement `sku_board/prompt_agent.py`: bounded history/context, three-page planning batches, optional consultation, saved product/style analysis, source reports, strict requested-page coverage, explicit acceptance and render authorization. Unknown numeric/performance claims stay uncertain; no fake local AI replies.
3. Add authenticated chat/session/accept/render routes in `sku_board/server.py` with wrappers in `sku_board/backend.py`. Use backend image readers and existing async jobs. Verify saved prompt and uploaded-reference hashes again in the real dispatch path; use direct-image-edit mode to prevent generic prompt enhancement, and record the prompt hash on outputs.
4. Add `sku_board/static/prompt-agent.js` and CSS. Embed it in the apparel workbench, reuse task files, show analysis/global style/transcript and each page's scene/mood/effect/Japanese copy/actual renderer prompt. Provide target-page input, plan-missing batches, accept selected, render selected and sync existing jobs. Pausing stops future submissions without claiming to revoke a submitted image.
5. Test actual frontend action routing, exact prompts, durable pending jobs, malformed/partial replies, source isolation, role auth and temporary-port HTTP routes with mocked model/image transports. Run surrounding workbench regressions and syntax checks.
6. Record activation honestly: existing server must be restarted by the normal user launcher; do not repeat the previously denied restart or browser-navigation workaround. No real batch generation or company-site mutation during implementation.

## Design reference

Read-only company task page shows a product-analysis chat, shared style, numbered page concepts and ongoing discussion alongside image outputs. The implementation adopts that interaction pattern, not private backend code, claims of its exact model, or unsupported garment metrics.

## Acceptance criteria

- A director request contains actual uploaded image data and reference-role metadata.
- Only requested pages change; old images and other accepted pages survive chat turns.
- Scene, mood, lighting, effects, copy and actual generation prompt are separately visible.
- User adoption binds a content hash. Client edits, changed references, foreign sessions and unaccepted prompts fail before image submission.
- The background transport receives the displayed resolved prompt, not another automatic rewrite.
- Errors are real, partial progress is retained, and resumed polling does not resubmit jobs.
