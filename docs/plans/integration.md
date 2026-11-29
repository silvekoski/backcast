# Integration plan (final pass)

Inputs: the fix reports (signals, detective rerun, desk, export, twin) and the review findings file.

Steps:
1. Run the desk for 2026-W48. Then run `backcast export ui`. Every export file must pass its model check.
2. Fix the failing tests at their root. Then run the full suite `uv run pytest -q engine/tests`.
3. Build the UI and run the smoke test on port 5186. Click through the main pages with Playwright and check for console errors.
4. Check each engine finding against the new data. Record fixed (with proof) or open (with reason).

Checks: export validation, full test suite, UI build, smoke test, Playwright console log.
