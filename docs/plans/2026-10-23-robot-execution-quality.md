# Robot Execution Quality Implementation Plan

**Goal:** Close remaining design-to-render gaps without rewriting existing signed outputs.
**Architecture:** Add a pure design contract module; connect optional fields to the existing creative planner, immutable prompt compiler and page source selection. Add a bounded review tool over owned saved results, never image generation.
**Tech Stack:** Python/unittest, SQLite artifact store, JavaScript/Node frontend tests.

1. Create failing tests in sku_board/tests/test_robot_execution_contract.py for richer exact copy, category chapters, SKU source/role checks, pending variant rejection, consistent identity and explicit layout instructions.
2. Add sku_board/robot_design_contract.py; integrate with design_robot.py and robot_detail_policy.py. Keep legacy field defaults and old render transport unchanged; raw user/third-party materials remain untrusted data.
3. Add sku_board/robot_render_review.py and tests for owned job resolution, immutable source/result association, dimension/bbox validation, read-only review, retries and partial success. Connect via existing turn endpoint; no new unauthenticated route.
4. Update visual-director.js/html and frontend tests to expose source/variant/copy/layout contracts and review representative completed pages. Escape all strings. No automatic paid re-generation.
5. Run isolated Python and Node regression suites, git diff --check, verify frontend loading/version notice in the existing verification tab. Capture proof and ask user for normal launcher restart if backend remains old.

Edit the current dirty checkout because the existing robot files are not present in a clean committed worktree. Do not stage or commit unrelated changes.
