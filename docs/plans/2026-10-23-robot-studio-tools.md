# Visual Robot Studio Tools Implementation Plan

**Goal:** Add localized image diagnosis, user-drawn region editing and cited live market search to the independent visual robot.

**Architecture:** Keep the existing owner-scoped project and immutable generation tickets. A separate studio module owns private finished-image assets, diagnostic annotations, binary edit masks and live search evidence. Diagnosis/search are bounded dialogue tools; editing requires an explicit prepared-prompt acceptance and separate submit action. A provider result is composited with the original through the saved binary mask before output persistence, preserving decoded original pixels outside the mask.

**Tech Stack:** Existing Python HTTP/SQLite/provider jobs, Pillow, requests, Bing RSS search (fixed endpoint; no arbitrary URL fetch), browser Canvas/SVG and plain JS.

## Decisions

- Prompt-only local edits are insufficient; select a raster mask and lock pixels outside it in the output. No claim of perfect semantic repair or seamless selected-region quality.
- Support reference images and separately uploaded finished-image assets without changing an existing project's product-reference order.
- Diagnostics return numbered approximate normalized boxes, severity, confidence and repair advice; they are review suggestions, not ground truth.
- Search uses explicit public market keywords, titles/snippets/source URLs and retrieval time. Model findings must cite source IDs from real returned results. No fabricated certification, ranking or product evidence; no arbitrary remote source/image fetching.
- Canvas rectangle/brush/erase mask; server validates dimensions, normalizes hard edges, rejects empty/full-canvas selections and stale proposals. The submitted prompt is visible and immutable.
- Existing planner, accepted-page behavior and model routing remain intact. No automatic image submission, process killing or service restart.

## Test-first tasks

1. Add studio tests: private asset ownership/hash, diagnostic schema and source references, query/provider parsing and malicious URLs, exact non-selected pixel preservation and candidate-aspect mismatch.
2. Add the studio module and API routes. Add bounded dialogue tools and public project artifacts.
3. Extend backend dispatch with ticket-bound compositing before persistence; test the real dispatch seam with a synthetic provider candidate.
4. Add diagnostic overlays, mask canvas and cited research panel to the independent workbench. Test actual frontend workflows and no-auto-generate gates.
5. Run focused regressions, live public search and synthetic vision diagnosis. Image generation remains explicit; service activation is checked separately after the user's normal restart.
