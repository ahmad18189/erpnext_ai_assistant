# Contributing

Thank you for helping. This project gets better with more people working on it, and you do not need to write code to be useful.

## Ways to help

- **Try it and report what broke.** Install it on a test site and tell us what you asked and what the assistant replied.
- **Add real questions.** The questions your users type, especially in Arabic dialect, are the best test data. See [#7](https://github.com/ahmad18189/erpnext_ai_assistant/issues/7).
- **Translate or improve the Arabic.** Labels are in `erpnext_ai_assistant/translations/ar.csv`.
- **Write code.** Pick an issue below.

## Find something to do

- [Good first issues](https://github.com/ahmad18189/erpnext_ai_assistant/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22): small, with clear steps.
- [Help wanted](https://github.com/ahmad18189/erpnext_ai_assistant/issues?q=is%3Aissue+is%3Aopen+label%3A%22help+wanted%22): bigger pieces.
- The [roadmap](README.md#roadmap) and the ranked list in [`docs/REVIEW_2026-12-01.md`](docs/REVIEW_2026-12-01.md) show where the project is going.

Leave a comment on an issue before you start, so two people do not do the same work. For a new idea, open an issue first and describe it.

## Set up a test site

You need a working [bench](https://github.com/frappe/bench). Use a test site, never a production site.

```bash
cd /path/to/frappe-bench
bench get-app https://github.com/<your-username>/erpnext_ai_assistant.git
bench --site your.site install-app erpnext_ai_assistant
bench --site your.site migrate
bench build --app erpnext_ai_assistant
bench --site your.site clear-cache
```

- `main` is for Frappe v16. For Frappe v15, use the `version-15` branch.
- ERPNext, HR and CRM are optional. Install them if your change touches their records.
- Add a model key in **ERP AI Settings**, or in `site_config.json` as `erp_ai_openai_api_key`. Never commit a key.

## Run the tests

```bash
bench --site your.site run-tests --app erpnext_ai_assistant
```

To run one module:

```bash
bench --site your.site run-tests --app erpnext_ai_assistant --module erpnext_ai_assistant.test_reports
```

The tests run against the site you name, so use a test site. Add or update a test with every change in behaviour. A test must not need a real model key: mock the model, as `test_understand.py` does.

## Rules every change must keep

These are what make the assistant safe to put in front of a company's data. A pull request that breaks one of them will not be merged.

1. **Read as the signed-in user.** Use `frappe.get_list` for business records. Do not use `get_all` or `ignore_permissions` to read them.
2. **Nothing is saved without Approve.** Every create, update, submit, cancel, delete and import goes through a card (`propose_write`, `services/writes.py`) and waits for the user to approve it.
3. **Numbers come from the site, not the model.** Counts and totals come from a tool or a report, and the answer shows a "Checked:" line. The model does not add things up.
4. **No raw HTML from records or the model.** Answer text is built as text nodes. Only links to the same site are clickable, and the server builds them (`services/desk_link.py`).
5. **Arabic and English together.** Every user-facing string needs both. Check right-to-left layout for panel changes.
6. **The panel stays plain JavaScript and CSS.** No framework and no rebuild of the host site.
7. **State changes are POST only**, and no secrets go into the repository.

## Where things live

The README has the full [package layout](README.md#package-layout). The short version:

| Path | What it holds |
|---|---|
| `erpnext_ai_assistant/services/run_chat.py` | The steps one message goes through |
| `erpnext_ai_assistant/services/tools/` | The tools the model may call, and the checks around them |
| `erpnext_ai_assistant/services/reports.py` | Finding and running reports |
| `erpnext_ai_assistant/services/mcp.py` | The MCP server |
| `erpnext_ai_assistant/skills/seed.py` | Skills seeded on install |
| `erpnext_ai_assistant/public/js/assistant/` | The panel |
| `docs/` | Plans, reviews and the architecture |

## Send a pull request

1. Fork the repository and create a branch from `main`.
2. Keep the change to one topic. Small pull requests are reviewed faster.
3. Start commit messages with `fix:`, `feat:`, `docs:` or `test:`, like the existing history.
4. In the pull request, say:
   - which issue it closes (`Closes #12`)
   - how you tested it: Frappe version, and whether ERPNext, HR or CRM were installed
   - for panel changes, a screenshot in Arabic and one in English
5. If the change also matters for Frappe v15, say so.

## Report a bug

Open an issue with your Frappe version, the question you asked, and what the assistant replied. Leave API keys and customer data out.

## License

The project is MIT licensed. By contributing, you agree that your contribution is released under the same license.
