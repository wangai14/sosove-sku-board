# Global style implementation plan

Goal: Separate global art direction from individual image plans and keep it visible during partial planning.
Architecture: Draft and adopted style are project-scoped. An authenticated style-save mutation activates six exact fields; saved direction supersedes model echoes. Existing immutable per-image design contract carries the direction. Stale artifacts are retained rather than silently regenerated.
Tech stack: Python/SQLite, existing authenticated server, vanilla JS/HTML/CSS, unittest/Node.

1. Add style snapshot, AI draft action and owner/revision/idempotent save; invalidate adoption on real changes; preserve historical partial map.
2. Reuse pinned storyboard header on continuation, force adopted style, compact style/rhythm guidance, flag repetitive role runs.
3. Add separate global style tab/editor with explicit draft/save, version guard, unsaved input retention and copyable company-like summary. Show pinned direction before map completes.
4. Add mock/HTTP/JS regressions; run focused suites and syntax checks. Document actual activation and ask user to restart through existing launcher after backend changes.
