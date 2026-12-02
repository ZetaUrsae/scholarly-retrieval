# WosExport

- [x] Verify workspace instructions file exists.
- [x] Clarify project requirements: Python CLI; authenticated, chunked WOS full-record text export.
- [x] Scaffold project: source package, tests, configuration, and VS Code debug profile.
- [x] Customize project: implemented the configurable Playwright workflow, batch planning, downloads, and resume manifest.
- [x] Install required extensions: Python is already installed; Python Environments installation was unavailable.
- [x] Compile/test project: created `.venv`, installed dependencies and Chromium; pytest passed (5 tests).
- [x] Create and run task: not required for this small CLI.
- [x] Launch project: validated the CLI with a dry run; a real run requires the user's authenticated WOS session.
- [x] Ensure documentation is complete: README contains setup, usage, selector configuration, and limitations.

## Guardrails

- Use only a session for which the user is authorized.
- Never collect/store credentials or attempt to bypass access controls, CAPTCHAs, or rate limits.
- Keep browser selectors configurable because the WOS interface can change.
