# Obsidian Apparel Knowledge Implementation Plan

> Execute sequentially in this session; preserve the existing dirty checkout and do not restart the running server automatically.

**Goal:** Use the dedicated Obsidian folder as curated design context for the apparel suite, with source provenance and manual pending-review archives.

**Architecture:** A local, bounded Markdown reader retrieves approved design notes from a configured folder, never the whole vault. New continuous-director drafts pin a knowledge snapshot; resumes retain that snapshot and old drafts remain valid. Sources are reference data, not product facts or instructions. A role-checked endpoint writes selected planning fields to new pending-review notes only.

**Tech Stack:** Python standard library, existing HTTP auth handlers, vanilla JavaScript and existing workbench CSS.

## Tasks

1. Create failing tests in `sku_board/tests/test_obsidian_knowledge.py`: approval gate, scope/category matching, per-page retrieval, symlink containment, size limits, secret exclusion, snapshot stability and exclusive pending-only archive.
2. Implement `sku_board/obsidian_knowledge.py`: local settings, bounded scan, deterministic retrieval/fingerprint, public report, curated archive. No vault-wide crawl, remote calls, image copying or scheduled sync.
3. Integrate `sku_board/jp25_continuous.py`: retrieve on new draft, supply page-specific source IDs, preserve pinned/legacy drafts, expose reports via `apply`. Test at the real author/context/normalize/plan-result seams. Existing authored pages do not receive retroactive citations.
4. Add role-checked archive in `sku_board/backend.py` and `sku_board/server.py`. Allowlisted planning data only; no raw request/history/keys/remote image URLs. A result archive is not promoted by an API call.
5. Add citation/coverage view and manual archive entry to `sku_board/static/jp25-workbench.js` and `sku_board/static/app.js`; preserve visual language, escape note text, disable archive while busy, show pending-review result. Add JS offline tests.
6. Initialize only `<your-vault>/生图策划知识库` with six folders, README/templates and modest generic editorial rules. Configure the dedicated folder via an ignored data settings file. Seed rules are design guidance, not verified commercial evidence.
7. Run focused Python/JS regressions and static syntax checks. Verify real local retrieval and archive round-trip with a clearly labeled implementation-check note. Record deployment caveat: saved code is not proof that the existing server process loaded it; no automatic restart or bulk generation.

## Acceptance

- Unrelated/private vault notes never enter prompts; only approved supported note types participate.
- Product facts, supplied copy, explicit reference identity, white/text-free slots and platform constraints outrank examples.
- Each page receives relevant source IDs or an explicit empty set; source hashes and versions are visible as supplied references, not a claim of model compliance.
- Resuming a draft after note edits does not discard completed pages or change its snapshot.
- Archive creates a new pending-review Markdown file and never overwrites user notes or automatically enters retrieval.
- Missing/disconnected library degrades to existing planning, with an honest status and no extra AI calls.
