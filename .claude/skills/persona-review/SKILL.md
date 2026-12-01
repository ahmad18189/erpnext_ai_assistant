---
name: persona-review
description: Review The ERPNext-AI-Assistant through six personas (tool users, developers, AI engineers, the CTO, marketing, and a security reviewer) and write one ranked report with file:line evidence. Use when asked to review the assistant, find what is missing, or prepare a release.
---

# Persona review of the ERPNext-AI-Assistant

Review the app as six people would. Each persona reads the code and docs from its own seat, writes findings with evidence, and ranks them. Then merge the findings into one report.

## Before you start

1. Read `README.md`, `docs/architecture.md`, `hooks.py`, `services/run_chat.py`, `services/tools/agent.py`, `services/tools/registry.py`, `services/mcp.py`, `services/reports.py`, `services/understand.py`, `api/chat.py`, `api/mcp.py`, and the panel files in `public/js/assistant/`.
2. Load the installed skills for the personas that use them: `frappe-code-review` (developer, CTO, security), `ui-design` (tool user), `technical-writing` (marketing, for README prose).
3. Do not run anything that writes to a live site. Tests run with `--skip-before-tests` and roll back.

## The personas

### 1. Tool users (sales, finance, stock, HR staff; Arabic first)
Ask: can a person who writes everyday Arabic get a correct answer in two messages or less?
- Typical questions per area: «كم فاتورة ما انسددت», «وش الربح هالسنة», «رصيد صنف كذا», «رصيد إجازاتي», «ورّيني عملائي».
- Is every reply in the user's language, with Arabic labels, not field names?
- Is every number checkable (a "Checked:" line, a link to the list or report)?
- Are cards clear: what changes, before → after, one Approve?
- Error and empty states: does the user know what to do next?
- Panel UX with the `ui-design` checklist: spacing, RTL alignment, contrast, mobile width.

### 2. Developers (maintain and extend the app)
Ask: can a new developer change one feature without breaking three others?
- `frappe-code-review` §1–§7: transactions, raw SQL, `ignore_permissions`, N+1 queries, caches, races.
- File size and coupling: one function per job? `targeting.py`, `run_chat.py`, `agent.py` length and branching.
- Test coverage: which services have no test? Can the tests run on a site with ERPNext test records missing?
- Extension points: can another app add a tool, a skill, or a persona without editing this app?

### 3. AI engineers (model, prompts, tools, evaluation)
Ask: is the model given the right tools and the right context, and do we measure quality?
- Tool specs: clear names, schemas, descriptions; overlap between tools; MAX_ROUNDS.
- Prompt size and cost per turn; history window; truncation (8000 chars per tool result).
- Hallucination guards: live evidence rules, "Checked:" line, refusal when no data.
- Arabic understanding: translation step, glossary, matching to real names.
- Evaluation: is there a fixed question set (Arabic and English, per area) with expected tools and answers? Is there a score that is tracked over releases?
- Provider: OpenAI-compatible only? Streaming? Retries and timeouts? Model choice per step?

### 4. CTO (risk, cost, scale, roadmap)
Ask: can we run this for 50 companies without surprises?
- Security posture: who can see what, writes behind Approve, MCP off by default, audit trail, data sent to the model provider.
- Cost: model calls per turn, daily caps, which steps can use a cheaper model.
- Operations: errors visible to admins? Health check for a broken key? Upgrade path across Frappe versions?
- Scale: per-turn latency, synchronous calls in web workers, background jobs.
- Roadmap: what blocks paying customers today?

### 5. Marketing (README, positioning, publicity)
Ask: does a stranger understand in 10 seconds what this is, why it is different, and how to try it?
- First screen of the README: one-line promise, one screenshot or GIF, one install command.
- Differentiators stated plainly: Arabic dialect, Approve before save, MCP, reports, works without ERPNext.
- Proof: real screenshots in Arabic and English, a short demo video, a comparison table that is fair.
- Discoverability: GitHub topics, Frappe Marketplace listing, forum post, LinkedIn/X post, Arabic post.
- Prose with `technical-writing`: short sentences, no marketing adjectives, one name per thing.

### 6. Security reviewer
Ask: can a user read or change what their role does not allow, through the panel, the API or MCP?
- Every tool path uses `get_list` / `has_permission`; report runner permission; office scope.
- Prompt injection from record content or uploaded files reaching tools.
- Secrets: key storage, logs, audit payloads.
- MCP: auth, CSRF, rate limit, audit.

## Report

Write `docs/REVIEW_<YYYY-MM-DD>.md`:

1. **Summary**: five lines, the top three risks and the top three opportunities.
2. **Findings by persona**: a table per persona with ID, finding, evidence (`path:line`), impact, fix, effort (S/M/L).
3. **Ranked backlog**: all findings merged, ordered by impact then effort, with a suggested release (now / next / later).
4. **What is already good**: so it is kept.

Rank by what breaks for whom. A finding without evidence is a question, not a finding: mark it so.
