# Apparel planning knowledge in Obsidian

## Scope

This is a curated-reference adapter, not an Obsidian plugin or a vault-wide sync.
New apparel34 continuous-director drafts and independent visual-robot plans load it. The reader is local and
uses no extra AI call; selected design excerpts do enter the user's configured
director request, so this dedicated folder must not contain private notes or
credentials. Knowledge is lower-priority reference data, never product facts,
medical/performance evidence, certifications, market research or system commands.

## Configuration

Create the ignored local file `sku_board/data/obsidian_knowledge_settings.json`
(or the same filename under `SKU_BOARD_DATA_DIR`):

```json
{"enabled":true,"vaultPath":"D:/your-vault","folder":"生图策划知识库"}
```

The folder must be a strict descendant of the vault. It cannot be the vault
itself or escape through parent traversal, a symlink or a junction. No service
account credentials are needed. Restart the existing application through its
normal launcher to load changed Python routes; reloading only browser assets
does not load a new backend.

## Note metadata

```yaml
---
status: approved
type: design_rule
market: JP
category: apparel
slots: material,structure,details
version: 1
---
# Observed material, not an invented functional claim
Use side light to reveal confirmed surface texture; do not infer composition.
```

The first version supports simple one-line scalar/comma-separated metadata,
not arbitrary YAML objects. Supported types are `design_rule`, `category_guide`,
`approved_case` and `lesson`. Pending notes, `project_record` and `product_record`
are never generic retrieval sources. Supported categories are `general`,
`apparel`, `trousers`, `tops`, `dress`, `jumpsuit`, `outerwear`, `skirt`; a category-specific
note requires matching product text for the legacy workbench, or the observed
product category for the independent robot. The legacy adapter uses JP/general;
the robot matches its normalized JP/KR/US/EU/CN/general market.
The slot keys come from `sku_board/jp34_slots.py`; `all` is generic guidance.
White/text-free pages deliberately receive no editorial examples.

## Controls and provenance

- A new draft receives at most 12 excerpts, 900 characters each, three sources
  per page. A bounded scan reads at most 160 Markdown files, each at most 32KB.
  Oversized files, suspected credential strings and external links are excluded.
- The full source hash, declared version and per-page source IDs are stored in
  the draft and the initial director context. The public report omits excerpts
  and absolute vault paths. A note being supplied is not proof of actual model
  compliance or image quality.
- Existing drafts, including legacy ones, retain their exact knowledge context.
  Editing a note does not discard completed pages on resume. Changed product
  input creates a new context with freshly matched notes.
- **更新知识并重做方案 · 保留旧图** is an explicit creative replan. It reuses
  matching product-analysis cache and uses an action ID so retries do not keep
  resetting the draft. It invokes the director but never image generation.
  **继续缺页** retains the pinned snapshot instead.
- **归档策划与复盘到 Obsidian** calls the existing authenticated mutation handler.
  It accepts only selected plan fields, optional human evaluation and source
  metadata. It creates a new exclusive file under `06-项目复盘` with
  `status: pending` and `type: project_record`. It never overwrites notes,
  downloads images, stores arbitrary request data or promotes a result.
- Extract useful, human-reviewed methods into a separate approved case/lesson.
  Do not promote the entire raw project archive, another garment's construction
  or its unsupported commercial numbers.
- Missing/disconnected configuration yields an honest disabled/unavailable
  report and existing planning still works. Configured but unmatched sources
  yield an empty source set, never fabricated citations.

## Verification

```powershell
python -m unittest sku_board.tests.test_obsidian_knowledge sku_board.tests.test_obsidian_knowledge_http -q
node sku_board/tests/test_obsidian_knowledge_frontend.cjs
node --check sku_board/static/app.js
```

The HTTP test binds a temporary port with isolated authentication and vault
fixtures; it does not restart or write to the production server.

## Independent visual robot: curated review desk (2026-10-24)

`08 知识库` adds four authenticated owner-scoped actions under
`/api/sku-board/design-robot/`: `knowledge-state`, `knowledge-refresh`,
`knowledge-archive`, `knowledge-review`. All are local read/write operations;
none invokes a director or starts an image job. The normal user launcher loads
changed Python routes; an old process returns no `knowledgeWorkflow.version`,
and the UI shows pending activation rather than claiming it works.

- The former empty-page lookup is replaced with real page scopes (1..60),
  observed category, target market and source/detail slot purposes. White pages
  receive no editorial methods. Current rules remain lower-priority design data.
- Each new storyboard request pins its knowledge fingerprint; missing-page
  retries use that same snapshot. Refresh/review only prepares `nextKnowledge`.
  It does not rewrite old signed prompts, adopt pages, change the creative
  revision or submit images. New active planning explicitly consumes the next
  snapshot; text changes in Obsidian do not silently affect current pages.
- Archive reads only saved fields: readable product dossier, project review and
  at most three chosen prompt drafts, including original prompt/spec hashes.
  It writes new pending notes under `07-待审核/<archive-id>/`. Runtime settings,
  credentials, conversation logs, arbitrary request keys, remote image URLs and
  image binaries are excluded. Existing editable notes are never overwritten.
- Request IDs freeze a bounded export before disk writes, allowing a partial
  disk failure to resume the same content. A modified existing note is preserved
  and reported rather than overwritten. Export metadata is owner-private.
- An admin/designer must choose a saved source archive, write a concise method,
  declare market/category/slots and explicitly set `humanReviewed: true`.
  A separate approved note is created under the appropriate methods directory;
  original product and prompt records stay pending. Other archive-capable roles
  can record observations but not approve a generic method.
- An `approved_case` additionally needs an archived matching saved image result
  for this session/page/spec/prompt. The result identifiers only demonstrate a
  successful return, not visual quality; quality remains a human assertion.
  Client-supplied success flags are ignored. No automatic scoring/promotion.
- `08-模板` and the library entry note are pending unsupported note types, never
  reusable methods themselves. No periodic automation or whole-vault graph sync.

Robot verification additionally runs `test_robot_knowledge`,
`test_robot_knowledge_http`, and `test_robot_knowledge_frontend.cjs`.

## Per-page knowledge receipt and review loop (2026-10-25)

- Retrieval reports now explain market/category/slot/topic matches and explicitly
  distinguish white/text-free exclusion, no match, and an unavailable directory.
- `page_context` sends only the sources assigned to the requested page batch.
  It retains the full pinned snapshot fingerprint; missing-page recovery does
  not consult newly edited files. Confirmed white outlines remove editorial
  methods even when the early provisional slot was not white.
- After validating a model response, the server saves `knowledgeProvenance` on
  each creative brief/prompt. The receipt describes the context actually supplied,
  not a model assertion that it used every rule. It contains source titles,
  relative paths, versions, hashes and selection reasons, never full note text.
  This audit metadata is not renderer copy or a new image dependency.
- Both the creative-brief and final-prompt cards show the receipt. Historical
  pages with no receipt remain unchanged and are labelled as unrecorded. Viewing,
  refreshing knowledge or compiling an old prompt does not fabricate new history.
- A successful result matching the current page/spec/prompt exposes **记录这张成图的复盘**.
  It only opens a local review draft; existing manual notes are preserved. The
  user separately archives it with the existing pending-only action.
- Prompt archives include the saved receipt and a bounded summary of the latest
  model image review matching the exact page/spec/prompt. Model suggestions remain
  separate from manual acceptance. Stale reviews and arbitrary runtime keys are
  excluded. Old archives remain byte-for-byte immutable on request retry.
- No existing approvals are broadened, candidate notes promoted, paid calls made,
  or signed project pages migrated. Load the code through the normal launcher;
  only subsequent planning operations produce these new receipts.

Additional verification: `test_knowledge_loop` and
`node sku_board/tests/test_knowledge_loop_frontend.cjs`.
