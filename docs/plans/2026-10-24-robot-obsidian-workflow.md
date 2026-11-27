# Robot Obsidian Workflow Implementation Plan

**Goal:** Make the existing local vault a curated design memory with draft export, human review and real per-page retrieval.
**Architecture:** Extend bounded knowledge retrieval with an optional robot page scope, add owner-scoped archive/review helpers, connect existing authenticated robot endpoints and a dedicated UI tab. Product records remain excluded from general method retrieval. Saved designs and image submission are unchanged.
**Tech Stack:** Python standard library, SQLite artifact store, existing Markdown reader, vanilla JavaScript/Node tests.

1. Add failing tests for empty-page retrieval fix, 60-page/market/category scoping, pinned snapshots and legacy compatibility.
2. Implement robot_knowledge.py: safe paths, idempotent allowlisted pending drafts, explicit human-approved method creation, no secret/image/log leakage, source-archive and role checks.
3. Connect design_robot.py turn planning and authenticated knowledge-state/refresh/archive/review actions in backend.py/server.py. No automatic AI or image submission.
4. Add knowledge UI and pure frontend tests for honest activation, approval controls and escaping. Keep execution UI and old source display compatible.
5. Initialize only the configured vault subfolder: pending inbox, templates, entry note; preserve existing files. Export a pending real-project snapshot, verify it remains outside retrieval.
6. Run robot/knowledge/HTTP/frontend regressions, inspect the live static UI and save proof. Normal user restart activates Python changes; do not stop the existing service from tools.

Edit the current dirty checkout in place because the prior robot code is uncommitted; do not stage/revert unrelated files.

## Implemented and checked

- robot_knowledge.py keeps archive data owner-scoped and pending, protects human edits, requires explicit reviewer confirmation, checks genuine saved result provenance for cases, and prepares only the next planning snapshot.
- Reader keeps legacy 34-page defaults; the independent robot opts into 60-page and strict observed-category/market scopes. Actual source/detail slot purposes replace the empty lookup. New storyboard attempts pin the snapshot; continuation and refresh preserve old signed pages.
- Added four backend actions, an additive capabilities field, knowledge UI module and tab, styles, source reports and bounded archive/review forms. Request IDs survive network retries. Changing method text invalidates the review checkbox.
- Isolated real-HTTP tests cover authentication, owner isolation, reviewer role, explicit checkbox, malformed payloads, pending-only export, refresh and no AI/image call. Unit tests also cover partial disk writes, edited-file preservation, credentials, successful-result binding, 60-page scope, wrong-category filtering, immutable resume and recent-20 idempotency.
- Vault initialization creates only new files. Entry and templates are readable Markdown; the selected live project drafts include exact saved final prompts plus source hashes. No approved method was fabricated from those drafts.
- Final Python regression: 231 tests, zero errors/failures (python-tests-confirmed.log). Final knowledge unit suite: 26 passing tests; nine Node suites and syntax checks pass. An earlier full run encountered one WinError 10053 local abort in the legacy HTTP test; its isolated HTTP rerun and the final full suite pass. The failed earlier log is preserved separately.
- Browser proof shows 34/34 unchanged and 08 知识库. The live backend is the old process; actions remain disabled with truthful pending copy. User explicitly chose “稍后重启”. Activation and live new-route verification are deferred; no service restart or scheduled sync was performed.
