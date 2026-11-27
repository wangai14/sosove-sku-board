# Full per-image creative plans implementation plan

Goal: Show complete scene/mood/effects/copy/selling-point briefs during whole-set planning, rather than only after prompt compilation.
Architecture: Version 2 storyboard records are the initial creative source of truth. Write prompts separately; append a deterministic design contract to the immutable submitted prompt. Existing v1 projects remain readable.
Tech stack: Python, SQLite artifact store, vanilla JS/HTML/CSS, unittest and Node contracts.

1. Extend design_robot.py storyboard schema and cleaners; add small checkpoint batches and partial-record retention, diversity warnings, and canonical design contract. Add focused tests in test_robot_creative_plans.py; update existing fixtures.
2. Update visual-director.js/html/css to distinguish input vs output, expose complete plans and progress, add sequential plan-and-prompt control without image submission, and explain old records. Add frontend/workflow assertions.
3. Run focused Python robot/studio/HTTP/provider suites and Node scripts, compile/syntax/diff checks. Use synthetic isolated-store live text/vision smoke if available; zero paid image rendering.
4. Document verification and activation. User manually restarts existing service; never kill or launch a replacement production service.
