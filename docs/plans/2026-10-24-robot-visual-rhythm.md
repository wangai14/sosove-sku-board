# Visual Rhythm Implementation Plan

**Goal:** Make per-page composition and proof genuinely varied while retaining the brand, identity and product.
**Architecture:** A pure module produces a deterministic, purpose-aware allocation and a non-blocking semantic text audit. The robot pins the allocation at a new storyboard attempt and carries it into the signed renderer contract. Existing drafts and output jobs remain untouched.
**Tech Stack:** Python stdlib, current durable robot store, existing JavaScript workspace and Node tests.

1. Add failing tests for near-duplicate scenes missed by exact-string checks, white exceptions, 60-page deterministic allocation and renderer handoff.
2. Implement robot_visual_rhythm.py; add three purposeful layout families to the existing layout-contract module rather than introducing another renderer.
3. Pin allocations in new storyboard attempts, supply chunk-specific directions and read-only completed scene/crop/action context, preserve on resume, and copy per-page instructions into final contracts. Archive the old blueprint on an explicit new replan.
4. Add a read-only report/next-plan six-page preview to public project data and the existing blueprint tab. No new paid automatic workflow; keep version status honest.
5. Save a six-page human-readable proposal for the current project outside execution state; include scene/mood/effect/copy/proof changes and source boundaries, not invented metrics.
6. Run unit/integration/frontend regressions, verify original project hashes/counts, inspect actual frontend and record activation status. Use the existing dirty checkout; do not stage or commit unrelated work.

## Implementation notes

- Added pure allocation/review/context/bind/preview functions. Purpose-aware source/detail slots stay authoritative; extra composition/background suggestions never establish product facts. Added four layout families to the existing renderer contract.
- Current historical prompts are not migrated. New storyboard attempts pin the allocation and knowledge snapshots; partial legacy resumes continue without visualRhythm. Model-selected valid layouts can override recommendations, with an honest majority-family hint rather than a hard error.
- Blueprint row visualDesign is passed in the writer context and into the authoritative renderer contract on initial compilation, alongside exact copy and original source-index remapping. A later deliberate local revision does not silently reapply that initial visualDesign. Read-time reports do not change hashes, adoption or jobs.
- Expanded exact-string duplicate review with explainable scene/action/crop keyword groups. It catches gallery walk 1/21/25, corridor commute 4/11/32 and cafe sitting 13/33 in the saved real project. Warnings are text evidence, not image QA; generic unrecognized scenes remain for human review.
- Workspace card exposes pending activation/history applicability, no-auto-image preview and explicit plan-only replan. Busy reset now retains data-guard-disabled on action buttons. Renderer/actual main-panel handoff continue using the same signed full prompt.
- Six full design/prompt proposals for pages1/4/7/11/26/31 were saved in .scratch and the configured Obsidian pending folder. Source project value is byte-identical before/after; no director/image submissions. Page26 intentionally demonstrates a new detail-chapter purpose and is marked for selling-point-map review.
- Local browser control is disabled in current Work settings; no bypass or live-browser activation claim. No user service restart performed. Actual UI inspection after normal restart and representative-image quality review remain separate activation/acceptance work.
- Verification:252-test full Python run passes with zero errors/failures; final targeted rhythm suite has21 passing tests. Ten Node suites and syntax checks pass. The final completed-page context is bounded to360 scene characters/page plus three visual-design keys; the targeted regression covers continuation after that context-only adjustment.
