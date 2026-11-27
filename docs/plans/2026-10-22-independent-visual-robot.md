# Independent Visual Robot Implementation Plan

> Implementation follows the writing-plans workflow in this session, without delegating or moving the user's dirty checkout.

**Goal:** Create a separate image-aware design robot, rather than wrap the fixed apparel planner in chat.

**Architecture:** A dedicated `/visual-director` workspace owns projects, reference uploads, conversations, analysis artifacts, storyboards and page proposals. A bounded server-side agent routes dialogue to named tools: image analysis, local design knowledge, storyboard planning, page writing and consultation. Image rendering remains an explicit adoption-and-submit action using immutable prompt tickets and the existing provider transport.

**Tech Stack:** Python stdlib HTTP/SQLite, existing configured multimodal director, plain HTML/CSS/JavaScript, existing asynchronous image jobs.

## Observed company behavior (read-only, 2026-10-22)

The visible task has image galleries and a continuous assistant conversation. It shows product classification, per-image SKU observations, shared visual style, and per-page scene/mood/effect/copy/selling points. Its later explanation decomposes finished references into modules, area proportions, exact visible text, hierarchy and visual DNA; revisions distinguish MUST PRESERVE from ONLY CHANGE. These are observed UX/content contracts, not proof of its private implementation or model versions.

## Options and decision

1. Embedded chat around old 34 slots: low effort but repeats the behavior the user rejected.
2. Independent bounded robot with durable artifacts and explicit image tools: selected; separate UI and dynamic page count, reuses only authentication, storage and provider transport.
3. General unrestricted autonomous agent: unnecessary execution/access surface and hard-to-audit image costs.

## Tasks and acceptance

1. Add owner-scoped project creation/list/read with saved reference bytes and selected reference roles. Test cross-owner isolation, idempotency and reference retrieval.
2. Add real tool stages and dialogue routing. Each tool records running/completed/failed status; completed prerequisites survive later failure. Test actual multimodal invocation, strict schemas, missing/duplicate pages and targeted revisions.
3. Add adoption and generation with exact accepted prompt/hash and original bytes. Test stale versions, changed references, retry deduplication and real backend transport seam.
4. Create an independent editorial workspace: project rail, reference desk, dialogue, tool journal, analysis/style/storyboard, per-page prompt editor-by-dialogue, adoption and image results. Provide 1–60 total pages, configurable market/language and own uploads; no dependency on old task context.
5. Add authenticated server routes and main-panel link. Run Python/JS/HTTP regressions and document activation separately from code completion.

## Boundaries

- Local curated knowledge is labeled as such; no invented live web search.
- Company numerical claims, badges and performance assertions are not copied as product facts.
- No bulk rendering from an assistant response. Only explicit user-adopted page versions generate.
- Existing 25/34 planner and embedded prototype remain intact.
- No production server restart attempted; activation uses the user's normal launcher.
