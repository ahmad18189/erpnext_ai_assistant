# The ERPNext-AI-Assistant

[![Frappe](https://img.shields.io/badge/Frappe-v16-0089FF)](https://frappeframework.com)
[![ERPNext](https://img.shields.io/badge/ERPNext-optional-2E7D32)](https://erpnext.com)
[![Arabic](https://img.shields.io/badge/Arabic-and%20English-0F766E)](#what-you-can-do-today)
[![License: MIT](https://img.shields.io/badge/License-MIT-111827)](license.txt)
[![Support](https://img.shields.io/badge/Support-ahmad18189%40gmail.com-111827)](mailto:ahmad18189@gmail.com)

**Ask your Frappe site in Arabic or English, from the Desk you already use.**

Count customers, open Data Import, sketch a chart, or prepare a new record. The answer uses the records your login can already open. A new record, a change, or an import waits until you press Approve.

Made by **Ahmed Abdelrahman**. Support: [ahmad18189@gmail.com](mailto:ahmad18189@gmail.com).

`#frappe` `#erpnext` `#arabic` `#ai-assistant` `#hrms` `#crm` `#data-import` `#rtl` `#openai` `#desk`

## A chat panel on your site

Staff stay in Desk. The panel sits on the page, in Arabic or English, and follows the apps you have installed. A site with only Frappe can still ask about tasks, events, and notes. When ERPNext, HR, CRM, or your own app is installed, the same panel can talk about those records too.

Guests stay out. Each person sees the records their role already allows.

<img src="docs/images/assistant-ask-en.png" alt="English assistant panel with a question ready to send" width="280">

*The English panel, ready to ask for a chart. Switch to Arabic with one button.*

## See it work

Ask a question, get a number you can check, then one click to see the records, a chart, or the same list in Desk.

| 1. Ask | 2. Show the list | 3. Chart |
|---|---|---|
| <img src="docs/images/assistant-count-en.png" alt="The assistant answers how many overdue sales invoices with 4, and offers Show the list, Chart, and Export to Excel buttons" width="260"> | <img src="docs/images/assistant-list-en.png" alt="The four overdue invoices in a table with number, customer, date, total, and status, an Open the Sales Invoice list button, and more next steps" width="260"> | <img src="docs/images/assistant-chart-en.png" alt="A pie chart of the overdue invoices by customer with amounts in the legend" width="260"> |

**4. Open the same list in Desk.** "Open the Sales Invoice list" lands on the filtered list, with the conversation still open beside it:

<img src="docs/images/assistant-open-list-en.png" alt="ERPNext Sales Invoice list filtered to Overdue, opened from the assistant panel" width="720">

**In Arabic.** The panel opens in the user's ERPNext language. "كم عدد الفواتير المتأخرة" then "عرض القائمة":

<img src="docs/images/assistant-list-ar.png" alt="The Arabic panel listing the four overdue invoices after the Show the list button" width="260">

*Screenshots from a demo company on Frappe 16.53 / ERPNext 16.52.*

## What you can do today

| You say | What you get |
|---|---|
| كم عدد الفواتير المتأخرة / How many overdue invoices? | "4 (overdue)", the count your login can see, with buttons: **Show the list · Chart · Export to Excel** |
| Show the list (one click) | The invoices themselves: number, customer, date, total, status, and a button that opens the same filtered list in Desk |
| How many submitted sales orders? | Status words count: submitted, draft, cancelled, overdue, paid, unpaid, open, completed, in Arabic and English |
| Show a chart of sales invoices by customer | A chart grouped by the field you named, with the numbers written out |
| Create a quotation for Delta Systems for 2 laptops and 1 printer | A ready card: customer, item lines with prices, total, and company, currency and price list filled in for you. Approve saves it |
| أنشئ عرض سعر لشركة الأفق لعدد 3 كراسي مكتب | The same in Arabic, Arabic plurals included |
| Submit the draft invoice for مؤسسة النور | A card for that real invoice. If there is no matching draft, it says so instead of guessing |
| Show them / اعرضها / which one is biggest? | Follow-ups keep the previous question's filters |
| cancel / إلغاء | Drops a half-finished draft |
| Open the import tool / افتح أداة الاستيراد | A button that opens Data Import on this site |
| Here is my spreadsheet | A check of the columns, then an import after you approve |

Today the assistant can:

- Answer a work question about this site. Ask in Arabic and the reply comes back in Arabic. The panel itself opens in your ERPNext language.
- Count and list records your role can read, understand status words and "for <customer>", and draw a chart grouped the way you ask.
- Offer one-click next steps after a count: the records themselves, a chart, or an Excel file.
- Prepare a quotation or order from one sentence. The customer and items come from your words; company, currency, price list, series and exchange rates are filled the way the Desk form fills them. Delivery dates are asked for, never guessed.
- Change, submit, cancel, or delete a record through a card that names the real record, shows before → after, and checks it is in the right state and that you may change it.
- Keep the thread: "show them", "export them", "which one is biggest" continue the last question.
- Show its work while it runs: the steps appear live under your question.
- Open a Desk page, such as Data Import.
- Read a spreadsheet, line the headers up, and start the import after you approve.
- Explain a how-to step from the ERPNext manual when ERPNext is installed.
- Remember a fact about you after you tick confirm.

You bring an OpenAI-compatible key and keep it in ERP AI Settings. On Frappe v16.60 or later the panel can use a model already connected in [Frappe Flow](#frappe-flow) instead. The panel runs on your site.

## Four ways to talk to it

| Where | Who it suits | How |
|---|---|---|
| **The panel in Desk** | Everyone who signs in to Desk | Click the assistant button on any Desk or app page. Type or paste in Arabic or English, attach a file, press Approve on a card. |
| **Claude, ChatGPT, Cursor and other MCP clients** | People who already work in an AI app, and developers | Connect the app to `https://<your site>/api/method/erpnext_ai_assistant.api.mcp.handle`. The AI app uses the same tools as the panel, as you, and any change waits for Approve in the panel. See [Connect over MCP](#connect-over-mcp-claude-chatgpt-cursor). |
| **Frappe Flow** (Frappe v16.60+) | Teams that already chat in Flow | Pick the agent **ERP Assistant** in a Flow chat. It uses the same tools as the panel, as you, and any change waits for Approve in the panel. See [Frappe Flow](#frappe-flow). |
| **The HTTP API** | Your own scripts, bots and apps | `POST /api/method/erpnext_ai_assistant.api.chat.run` with `message`, using a Frappe API key. See [API surface](#api-surface-session-user). |

All four run as the signed-in user, with that user's roles. None of them can save a record without the person pressing Approve.

## What it covers in each area

Seeded skills tell the model the right DocTypes and fields for each area. A skill appears only when its app is installed and the user has one of its roles.

| Area | You can ask | DocTypes it knows |
|---|---|---|
| **Any Frappe site** | "my tasks today", "أنشئ مهمة لمراجعة العقد غداً", "what apps are installed?" | ToDo, Event, Note, installed apps and modules |
| **Sales and CRM** | "ورّيني عملائي", "كلمت أحمد، خله مؤهل", "remind me to call him tomorrow", "حوّل إلى صفقة", "create a quotation for Delta for 2 laptops" | CRM Lead, CRM Deal, CRM Task, Customer, Quotation, Sales Order |
| **Finance** | "how many overdue invoices?", "total outstanding by customer", "submit the draft invoice for مؤسسة النور" | Sales Invoice, Purchase Invoice (totals, outstanding, status, taxes) |
| **Stock** | "how many items in group Laptops?", "stock of item X" | Item, Bin (`actual_qty`), Stock Ledger Entry |
| **HR** | "how many leave applications are open?", "salary slips this month" (HR roles only) | Employee, Salary Slip, Leave Application, Attendance |
| **How-to** | "كيف أعمل فاتورة مرتجع؟" | The official ERPNext manual on docs.frappe.io, quoted with a link |
| **Files** | "here is my customer list" (CSV/XLSX) | Any DocType you may import, through Data Import |
| **Reports** | "who owes us the most?", "profit this year", "General Ledger for last month", "تقرير رصيد المخزون" | Every report you may open in Desk: Query and Script reports (Accounts Receivable, General Ledger, Profit and Loss, Stock Balance, …), Custom Reports and saved Report Builder views |

Your own apps are in scope too: the assistant reads their DocTypes, labels and translations from the site.

### Everyday Arabic

People write the way they speak: «كم فاتورة ما انسددت للحين؟», «وش الربح هالسنة؟», «طلّع لي الزباين اللي عليهم فلوس». Before answering an Arabic message, the assistant:

1. **Translates it.** One small model call turns the message (Saudi, Gulf, Egyptian, Levantine or formal) into plain English with ERPNext's own terms, and lists each Arabic term with its English meaning. Names of people, companies and items stay exactly as written.
2. **Matches the words to what exists.** Each English term is checked against the DocTypes and reports this user may open, with their Arabic labels. Only names that exist are offered to the tools.
3. **Answers in Arabic.** The tools run with the English names; the reply uses the user's tone and the site's Arabic labels. The panel shows the translation as the step «فهم الطلب وترجمته».

Turn it off under ERP AI Settings → Model → **Understand Everyday Arabic**. It adds one call per Arabic message to **Max Calls Per User Per Day**.

Without a working model key, the fixed rules still understand common dialect for status (ما انسددت، مو مدفوعة، عليهم فلوس = unpaid), and the abuse filter matches whole words only, so «الزباين» (customers) is never read as an insult.


The assistant answers from the site's own reports instead of adding up records itself. It covers all four Report types:

| Type | Example | What the tool does |
|---|---|---|
| Query Report / Script Report | Accounts Receivable, General Ledger, Profit and Loss Statement | Reads the filters from the report's script (including ERPNext's shared financial statement filters), applies Desk's defaults, runs it with Frappe's report runner |
| Custom Report | "My receivables" saved from Accounts Receivable with fewer columns | Uses its saved columns and filters, and the base report's filter list |
| Report Builder | "Item-wise Price List Rate", any saved Report View | Runs the saved DocType, columns, filters, group by and totals as you, plus any filters you add |

- **Same rules as Desk:** a report appears only if one of your roles may open it and you have report permission on its DocType; Link filter values you cannot read are refused.
- **Defaults are named:** filters you leave out take Desk's defaults, and the answer says which company and period it used. A required filter with no default is asked for.
- **Heavy reports:** a "prepared" report is queued in the background, as Desk does; ask again in a minute for the result.
- **Checked numbers:** in the panel, a number from a report is followed by "Checked: report …" with the filters used.

## Roadmap

A companion for the Frappe site a company already runs: ask in the language you work in, get an answer you could have opened yourself. Your role decides what you can see, and Approve decides what gets saved.

**Shipped (December 2026)**

- Everyday Arabic: Saudi, Gulf, Egyptian and Levantine wording is translated and matched to the DocTypes and reports on your site.
- Reports: find, describe and run Query, Script, Custom and Report Builder reports as the user.
- MCP server: Claude, Cursor and other MCP clients use the same tools, with writes still waiting for Approve.
- Frappe Flow (Frappe v16.60+): the panel can use a model connected in Flow, and Flow chats can use the assistant's tools and agent.
- A Test model key button and an alert to System Managers when the provider rejects the key.
- Retention settings that delete old chats, audit rows and abuse events on a schedule.

**Next**

- Employee self-service: own leave balance, salary slips, leave and check-in cards.
- Finance actions: record a payment, email an invoice, send a customer statement.
- Stock answers per warehouse, reorder levels, and Material Request cards.
- A fixed Arabic and English question set that scores every release.
- Retries, streaming answers, and a cheaper model for translation and routing.

The full ranked list is in [docs/REVIEW_2026-12-01.md](docs/REVIEW_2026-12-01.md).

Want to help build it? See [Contributing](#contributing).

## The open-source assistants beside this one

Thank you to the people building chat for Frappe and ERPNext in the open. [ChangAI](https://github.com/ERPGulf/changai), [Frappe Assistant Core](https://github.com/buildswithpaul/Frappe_Assistant_Core), [Frappe AI](https://github.com/vyogotech/frappe_ai), and [LazyChat](https://github.com/soumyasethy/lazychat-erpnext) are real projects, with real maintainers, and this app is glad they exist. Try them. File an issue. Translate a screen. Send a pull request to the one you use. A fix in any of these projects makes the whole community better.

The table is a way to choose, from each project's public page in 2026. Install the one that matches the site you have, use it on real work, and tell that project what should come next.

| | This app | [ChangAI](https://github.com/ERPGulf/changai) | [Frappe Assistant Core](https://github.com/buildswithpaul/Frappe_Assistant_Core) | [Frappe AI](https://github.com/vyogotech/frappe_ai) | [LazyChat](https://github.com/soumyasethy/lazychat-erpnext) |
|---|---|---|---|---|---|
| Where you talk | A panel on your Desk, plus MCP for Claude, ChatGPT and Cursor | Inside ERPNext | Free connection for Claude, ChatGPT, or Cursor. The in-Desk chat is their cloud plan | A Desk sidebar that calls an agent you host | Inside ERPNext |
| Frappe without ERPNext | Yes. Tasks, events, and notes still work | Built for ERPNext | Built for ERPNext and Frappe data | Frappe and ERPNext | ERPNext |
| Arabic and English | Both, with a button on the panel | English and Arabic | The cloud chat can speak in your language | Your agent decides | Your model decides |
| Who pays for the model | Your OpenAI-compatible key | Gemini, Claude, or a server you run | Your key for the free connection. A subscription for the in-Desk chat | The agent service you run | Your own model key |
| Saving records | You press Approve | Questions first. Actions are still growing | The cloud chat shows the change and waits | Depends on the agent you connect | You apply each change |
| License | MIT | MIT | AGPL-3.0 for the open core | MIT | MIT |

A good fit looks like this:

- **This app** when you want Arabic and English on your own Desk, including a Frappe site that has not installed ERPNext, and you want to press Approve before a record is saved.
- **ChangAI** when you want plain-language questions on ERPNext, including Arabic, with Gemini or a server you run.
- **Frappe Assistant Core** when your team already works in Claude, ChatGPT, or Cursor and wants the site connected there. Their in-Desk chat is a separate cloud plan.
- **Frappe AI** when you want a Desk sidebar and you are ready to host the agent yourself.
- **LazyChat** when you want an ERPNext chat on your own model and you want to apply each change yourself.

Use one this week. If it is the right home for a bug or an idea, contribute it there. If a later week needs a different shape, try the next project and contribute there too.

## Questions people ask

**Does it work without ERPNext?**  
Yes. Tasks, events, and notes are enough for a Frappe-only site.

**Will a record change while I am still reading the answer?**  
Creates, updates, and imports wait until you press Approve.

**Can I use it from Claude or ChatGPT instead of the panel?**  
Yes. Turn on the MCP server and connect the app (see [Connect over MCP](#connect-over-mcp-claude-chatgpt-cursor)). Reads answer right away; a change still waits for Approve in the panel.

**Which languages does it speak?**  
Arabic and English. One button switches the panel. An Arabic question gets an Arabic reply.

**Who is it for?**  
Companies that already use Frappe or ERPNext and want staff to ask from the Desk they open every day.

**Do I need another subscription for the chat?**  
You need a model: your own key, or on Frappe v16.60 or later a model already connected in Frappe Flow. The panel itself is part of this app.

**Frappe now has its own assistant, Flow. Does this app still work?**  
Yes. The panel works as before on any Frappe v16 site. Where Flow is present the two share models and tools: see [Frappe Flow](#frappe-flow).

## Support

**Ahmed Abdelrahman**  
Email: [ahmad18189@gmail.com](mailto:ahmad18189@gmail.com)

Write with your Frappe version, the question you asked, and what the assistant replied. Leave the API key out of the email.

## Install

Frappe v16. ERPNext, HR, and CRM are optional. On Frappe v15, install the `version-15` branch instead: `bench get-app --branch version-15 https://github.com/ahmad18189/erpnext_ai_assistant.git`. It has the same features except Frappe Flow, which needs Frappe v16.60 or later.

```bash
cd /path/to/frappe-bench
bench get-app https://github.com/ahmad18189/erpnext_ai_assistant.git
bench --site your.site install-app erpnext_ai_assistant
bench --site your.site migrate
bench build --app erpnext_ai_assistant
bench --site your.site clear-cache
```

A new site gets a working starting point: settings, the Frappe helper, and the core skill. A value you already saved stays as you left it. Extra skills for ERPNext, CRM, HR, stock, and finance appear only when that app is installed.

### Add your key

1. Desk: ERP AI Settings → API Key
2. Or on the server, in `site_config.json`:

```json
{
  "erp_ai_openai_api_key": "YOUR_OPENAI_API_KEY"
}
```

3. Or the environment variables `OPENAI_API_KEY` or `ERP_AI_API_KEY`

Keep the key on the server. It does not belong in this repository. Install never writes the key, and it never overwrites a value you already saved, including a daily call cap of 0.

Optional Settings fields: `provider_base_url` (default OpenAI), `model` (default `gpt-4o-mini`), temperature, max tokens, panel title and hints, Overlay Pages, and abuse thresholds.

On Frappe v16.60 or later with a model connected in Frappe Flow, you can skip the key: see [Frappe Flow](#frappe-flow).

The panel opens on `/desk`, `/app`, and each installed app route from `add_to_apps_screen` or `app_icon_route`. Add or hide a path under ERP AI Settings → Overlay Pages.

## Connect over MCP (Claude, ChatGPT, Cursor)

MCP (Model Context Protocol) is the standard way AI apps connect to tools. With it, Claude Desktop, Claude Code, ChatGPT, Cursor, VS Code and other MCP clients can use this assistant's tools on your site, signed in as you.

**What the AI app gets:** the same tools the panel's model uses, with the same checks.

| Tool | What it does | Changes data? |
|---|---|---|
| `list_doctypes` | Find a DocType from Arabic or English words | No |
| `describe_doctype` | Required fields, types and child tables | No |
| `lookup_field` | Turn a label, including Arabic, into the real field name | No |
| `count_records` | A total after filters, with Arabic and English status words | No |
| `query_records` | One page of rows plus the full filtered total | No |
| `list_installed_apps` · `list_modules` | What is installed on the site | No |
| `search_knowledge` | The site's help text, filtered by role | No |
| `search_manual` | How-to steps from the ERPNext manual (when ERPNext is installed) | No |
| `list_reports` | Find a report you may open, by Arabic or English words, type or module | No |
| `describe_report` | A report's filters, which are required, and the default Desk would use; or a Report Builder view's columns, filters and group by | No |
| `run_report` | Run the report as you: columns, one page of rows, the total row and the summary. Filters you leave out take Desk's defaults (your company, today, the fiscal year), listed in `defaults_applied` | No (a heavy "prepared" report is queued in the background, as in Desk) |
| `propose_write` | Prepare a create, update, submit, cancel or delete as a card | **No.** The card waits for Approve |
| `list_my_requests` | Your MCP cards and whether each was approved, rejected or failed | No |

**How a change works over MCP**

1. You ask Claude (or another client): "Create a quotation for Delta Systems for 2 laptops."
2. Claude calls `propose_write`. The server checks the fields and your permission and makes a card. Nothing is saved.
3. Open the assistant panel in Desk → History → **MCP requests**. The card names the client that asked for it.
4. Tick the box and press Approve, or Reject. Claude can call `list_my_requests` to see the outcome.

### Turn it on

1. Desk → **ERP AI Settings** → **MCP** tab → tick **Enable MCP Server**. Then run `bench --site your.site migrate` once after updating the app, so the tab exists.
2. Optional: clear **Allow Change Requests Over MCP** for read-only access, and set **Max MCP Tool Calls Per User Per Day** (default 1000, 0 = no limit).
3. Choose how clients sign in:
   - **OAuth** (Claude Desktop, Claude.ai and ChatGPT connectors): Desk → **OAuth Settings**. Tick **Show Auth Server Metadata**, **Show Protected Resource Metadata** and **Enable Dynamic Client Registration**. The client then opens your site's login page and asks you to allow access.
   - **API key** (Claude Code, Cursor, scripts): Desk → your **User** → Settings → **API Access** → Generate Keys. Send `Authorization: token <api_key>:<api_secret>`.

Only Desk users (System Users) can connect. Website users, guests and users blocked in ERP AI Settings are refused.

### Connect a client

Endpoint (replace the site):

```text
https://erp.example.com/api/method/erpnext_ai_assistant.api.mcp.handle
```

**Claude Desktop or Claude.ai:** Settings → Connectors → Add custom connector → paste the endpoint → Connect, then sign in to your site.

**Claude Code** with an API key:

```bash
claude mcp add --transport http erp-assistant https://erp.example.com/api/method/erpnext_ai_assistant.api.mcp.handle --header "Authorization: token API_KEY:API_SECRET"
```

**Cursor** (`.cursor/mcp.json`) or **VS Code** (`.vscode/mcp.json`, key `servers`):

```json
{
  "mcpServers": {
    "erp-assistant": {
      "url": "https://erp.example.com/api/method/erpnext_ai_assistant.api.mcp.handle",
      "headers": { "Authorization": "token API_KEY:API_SECRET" }
    }
  }
}
```

**ChatGPT:** Settings → Connectors → create a connector with the endpoint (needs OAuth, and a ChatGPT plan with custom connectors).

**Check it with curl:**

```bash
curl -s https://erp.example.com/api/method/erpnext_ai_assistant.api.mcp.handle -H "Authorization: token API_KEY:API_SECRET" -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

### What to know

- **Your key, your model:** an MCP client uses its own model. These tools don't call your OpenAI key, so MCP calls don't count against **Max Calls Per User Per Day**. They have their own daily cap.
- **Records stay as permitted:** every read uses `frappe.get_list` as the signed-in user, with office scope and field-level permissions.
- **Every call is logged:** **ERP AI Audit Log** gets one `mcp_tool` row per call, with the tool, arguments and status.
- **Transport:** Streamable HTTP, one JSON response per request, no server session (protocol versions 2025-11-25, 2025-06-18 and 2025-03-26). Tools only, no resources or prompts yet.
- **Frappe's built-in MCP:** newer Frappe v16 releases also ship a generic MCP server at `/api/v2/mcp`, with document tools (create, update, delete) that save at once. This app's server is the one with Arabic matching and Approve cards; both can be connected side by side.

## Frappe Flow

Frappe Flow is the AI assistant built into Frappe from v16.60. This app works with it in both directions, and works the same as before on a site without it. Nothing here is required: on an older Frappe v16 the settings below do nothing.

| With Flow on the site | What you get |
|---|---|
| **The panel uses Flow's models** | No second API key. The panel can answer through any chat model connected in Flow (Anthropic, OpenAI, Gemini, an OpenAI-compatible server, and the others Flow supports). |
| **Flow uses the assistant's tools** | An agent named **ERP Assistant** appears in Flow's agent picker (its full name is `erpnext_ai_assistant/ERP Assistant`), with the same tools as the panel and the MCP server: Arabic matching, counts, lists, the site's reports, and `propose_write`. |

The panel keeps working from its own chats either way. Its fixed rules, the abuse filter, the work-only gate, the daily call cap and the audit log apply whichever model answers.

### Which model the panel uses

ERP AI Settings → **Frappe Flow** → **Panel Model Source**:

| Choice | The panel calls |
|---|---|
| **Automatic** (default) | The API key on the Model tab when one is set. With no key, a model connected in Flow. |
| **Frappe Flow** | Flow's model first. If Flow has no connected model, the API key keeps the panel working. |
| **Own API key** | Only the API key. Flow is never used. |

**Flow Model** names the model to use, by its title under Flow → Settings → Models. Blank uses the first enabled chat model. Temperature and max tokens come from the Model tab, unless the Flow Model has its own Extra Params. Every call counts toward **Max Calls Per User Per Day**.

A System Manager picks the model here for everyone who uses the panel, so panel users do not need the **Flow User** role. **Test model key** tests whichever model the panel would use.

### The assistant inside Flow

1. Connect a model in Flow (open `/flow` as a System Manager).
2. Keep **Offer the Assistant in Frappe Flow** ticked (the default), then run `bench --site your.site migrate`. Flow adds the agent and the tools on migrate.
3. In a Flow chat, open the agent picker and choose **ERP Assistant**.

What to know:

- **Tools run as the person chatting**, with their roles, office scope and field-level permissions. Blocked users and website users are refused.
- **A change is still only prepared.** `propose_write` makes a card under assistant panel → History → **MCP requests**, marked "Frappe Flow". It waits for Approve there, whatever approval mode the Flow chat is in. Flow's own built-in agent has separate tools that follow Flow's approval mode.
- **Every call is logged:** one `flow_tool` row in **ERP AI Audit Log** per tool call. Tokens and cost are on Flow's own **Flow Run**.
- **The agent's model** is set when the agent is first added. Change it later in Flow → Settings → Agents.
- **Turning it off:** clear **Offer the Assistant in Frappe Flow**. The agent is disabled and its tools refuse to run.
- **Other agents** can use the tools too: a System Manager adds `erpnext_ai_assistant/<tool>` to any Flow agent.

**Check Frappe Flow** on ERP AI Settings shows whether Flow is on the site, its models, whether the agent was added, and which model the panel uses.

<img src="docs/images/flow-check.png" alt="ERP AI Settings on the Frappe Flow tab, with the Check Frappe Flow result: a connected model, the Flow agent, and the model the panel uses" width="720">

A change asked for in a Flow chat, waiting in the panel for Approve:

<img src="docs/images/flow-card-in-panel.png" alt="The assistant panel in Desk showing requests marked Frappe Flow and a Confirm write card with Reject and Approve" width="720">

How one message travels through each system, with charts: [`docs/FLOW_COMPARISON.md`](docs/FLOW_COMPARISON.md).

This integration is new. It was tested on Frappe 16.63 on 7 December 2026, with a stand-in model and with OpenAI `gpt-4o-mini` connected in Flow: the panel answering through a Flow model, a Flow chat calling the tools through the flow server in Arabic and English, a change waiting as a card and saving only after Approve, and the setting turning the agent off. The settings tab, the agent picker and chat in Flow, and the card in the panel were also checked in a browser. Other providers were not tried. Try it on a test site first.

## A spreadsheet in the chat

You can attach a picture, CSV, Excel file, PDF, or text file up to 5 MB. The file stays private to you.

- A picture is read so the assistant can talk about it.
- A CSV or Excel file is matched to a Data Import layout. You see which columns fit, which required fields are missing, and a blank header you can download.
- When the file matches one list you are allowed to import, Approve creates the import and starts it. The reply then tells you whether it succeeded, partly succeeded, failed, timed out, or is still running. Failed rows can be downloaded.

## What it does

| Capability | Behavior |
|---|---|
| Chat panel | FAB and overlay on Desk and on every installed app route. Opens in the user's ERPNext language (a manual switch lasts the browser session). Icon buttons for new chat, expand, and close, with labels in that language |
| Live steps | Each step of a turn appears while it runs (realtime, user room, matched by request id) |
| Live reads | Session-user `get_list` / `count_records` / `get_doc` — **no** `ignore_permissions`. Counts and lists apply status words and "for <party>"; "X by Y" groups by Y |
| Next steps | After a count or list: Show the list · Chart · Export to Excel. Each button sends a fixed follow-up through the normal chat |
| Records list | The matching records (number, party, date, total, status, newest 10) with an Open list button that keeps simple filters in Desk |
| Follow-ups | "show them", "اعرضها", "the biggest one" reuse the last question's DocType and filters; "cancel / إلغاء" drops a draft |
| Arabic labels | Translated DocType and field index. A field name is used only when exactly one readable field matches |
| Desk links | "Open the import tool" returns a same-site `/desk/...` button. The model cannot supply the path |
| Writes | Schema check, system fields filled from company and settings defaults, customer and item rows read from the sentence, then one missing business field at a time, then **ERP AI Pending Action**. The card names the real record, shows before → after or item lines and a total, and refuses records in the wrong state. Nothing is saved until you approve |
| Personas | Roles first, then route, then the app implied by the message. A blank active persona is Frappe helper |
| Memory | Confirmed user facts only, plus rolling chat facts so a follow-up keeps the chosen DocType |
| Charts | Server-built SVG charts (no heavy chart libraries in the panel) |
| Numbers you can check | Count answers name what was counted; a model-written number is followed by a "Checked:" line built from the tool result |
| Moderation | Abuse term scan → event → threshold block; work-only gate before the model |
| Gaps | Unfinished turns are stored on **ERP AI Enhancement** for a later release. The model does not implement them |
| LLM | OpenAI-compatible chat, or a model connected in Frappe Flow. The model chooses an allowlisted tool; the server checks permission and schema |

Permissions and Frappe roles always win. Guests cannot chat.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Any installed app + Desk                                  │
│  App routes from hooks → Overlay Pages → panel JS/CSS      │
│  FAB + panel (Cairo / RTL / navy)                           │
└───────────────────────────┬─────────────────────────────────┘
                            │ frappe.call run / approve_action
┌───────────────────────────▼─────────────────────────────────┐
│  api/chat.py  →  services/run_chat.py                       │
│                                                             │
│  1. Guest reject                                            │
│  2. Enabled gate        (Settings can turn the chat off)    │
│  3. Blocked User check                                      │
│  4. Ensure ERP AI Chat + Message                            │
│  5. Abuse scan          → contains_abuse on every response  │
│  6. Work-scope gate     (deterministic, no LLM)             │
│  7. Fixed "what can you do" list, before any model call     │
│  8. Memory + persona (roles, route, inferred app)          │
│  9. Draft check: "cancel" drops it, a new question sets it │
│     aside, a value fills it                                 │
│ 10. Desk link, chart, or count / list / create when the    │
│     match is clear (follow-ups reuse the last filters).    │
│     Otherwise the tool loop                                 │
│ 11. Detectors only when the model is off                    │
│ 12. Save the reply with next-step buttons. Record an        │
│     Enhancement row if the turn could not be finished       │
└─────────────────────────────────────────────────────────────┘
```

### Integration model

- This app **owns** panel JS/CSS (`public/js/assistant/*.js`, `public/css`).
- The panel is six plain files loaded in order, sharing `window.erpAi`, with no build step: `core` (state, text, calls, icons), `desk_compat` (Frappe v15 `/app` and v16 `/desk` paths and links), `render` (answer text built as DOM nodes, never HTML), `charts`, `card` (approval card), `panel` (shell, messages, sending, Desk hooks).
- Any installed app can host the panel. Routes come from that app's `add_to_apps_screen` hook, plus Desk. Add more paths under ERP AI Settings → Overlay Pages.
- Desk loads the files through `app_include_js` / `app_include_css`. One version string, computed from the files' contents in `hooks.py`, busts browser caches. After updating the app, run `bench migrate` (or `clear-cache`) so Desk serves the new version.
- A host page may load the thin `crm_include.js` shim. The shim only inserts the same six files, in order.

Do **not** put assistant CSS into a theme app.

### DocTypes (module: ERP AI Assistant)

| Area | DocTypes |
|---|---|
| Conversation | ERP AI Chat, ERP AI Message, ERP AI Generated Query, ERP AI Generated Chart |
| Knowledge | ERP AI Knowledge Document, ERP AI Knowledge Chunk, ERP AI Metadata Cache |
| Safety / writes | ERP AI Pending Action, ERP AI Abuse Event, ERP AI Audit Log, ERP AI Enhancement |
| Config | ERP AI Skill (+ Role), ERP AI Persona (+ Role), ERP AI Memory |
| Settings (Single) | Abuse Term, Notify Role, Blocked User, Overlay Page children |

**Workspace:** `The ERPNext-AI-Assistant` (System Manager).

**Reports:** ERP AI Chats by User · Abuse Summary · Pending Actions · Skill Usage · Memory Overview · Enhancements by Gap.

System Manager only can read Enhancement rows. A normal chat user cannot.

## Tool registry

All tools run as the **logged-in session user**. The model may call only `describe_doctype`, `query_records`, `count_records`, `list_doctypes`, `list_installed_apps`, `lookup_field`, `search_knowledge`, `search_manual` (when ERPNext is installed), `list_reports`, `describe_report`, `run_report`, and `propose_write`. The server checks permission and schema before any of those run. The same tools, plus `list_my_requests`, are offered to MCP clients through `services/mcp.py`. Knowledge search is keyword search with a role check. There is no embedding index.

### Read

| Tool | Purpose |
|---|---|
| `tool_rdf_lookup` | Metadata / name graph lookup (preferred before free-form name queries) |
| `tool_erp_query` | Permission-aware `frappe.get_list` |
| `tool_erp_get_doc` | Permission-aware `get_doc` |
| `list_reports` / `describe_report` / `run_report` | Reports of every type (`services/reports.py`), checked like Desk: report roles, report permission on its DocType, Link filter values |
| `tool_get_doctype_meta` | Field labels / types for a DocType |
| `tool_run_method` | Allowlisted whitelisted methods only |
| `tool_read_doctype_controller` | Controller source (System Manager only) |
| `tool_list_installed_apps` | Describe installed apps on the site |
| `build_chart` | Aggregate + SVG chart payload |
| `read_skill` | Role- and route-filtered ERP AI Skill rows |

### Write

| Tool | Purpose |
|---|---|
| `propose_write` | Creates **ERP AI Pending Action** only, after `resolve_write_target` finds the one real record in the right state that the user may change |
| `approve_action` / `reject_action` | API (POST only): execute after acknowledgment, by the requester only, or reject |

## Package layout

```
erpnext_ai_assistant/
├── README.md
├── pyproject.toml
├── docs/
│   ├── PLAN.md  SRS.md  architecture.md  TEST_RESULTS.md
│   ├── USABILITY_FIXES.md         # usability and security fixes, with evidence
│   ├── PANEL_REDESIGN_PLAN.md     # approved panel redesign, phases and progress
│   ├── ARCHITECTURE_REVIEW.md     # agent architecture compared with this code
│   └── CHAT_DESIGN_RESEARCH.md    # how other assistants design their chat
└── erpnext_ai_assistant/
    ├── hooks.py                   # includes the six panel files + one asset version
    ├── install.py                 # seeds settings, persona, skills, overlays
    ├── flow_tools.py              # the tools and agent offered to Frappe Flow (v16.60+)
    ├── api/chat.py                # run / approve / reject / boot (state changes: POST only)
    ├── api/mcp.py                 # MCP endpoint: auth answer, JSON-RPC in and out
    ├── public/
    │   ├── js/assistant/          # core, desk_compat, render, charts, card, panel
    │   ├── js/crm_include.js      # loads the same files on a host app page
    │   └── css/                   # panel styles, scoped to #erp-ai-root
    ├── services/
    │   ├── run_chat.py            # orchestrator
    │   ├── mcp.py                 # MCP tools, gates, daily cap, audit, "MCP requests" chat
    │   ├── reports.py             # find / describe / run any report type, Desk defaults, prepared reports
    │   ├── cheat_sheet.py         # fixed "what can you do" list
    │   ├── intent.py              # DocType, app, action, confidence
    │   ├── persona.py             # roles, then route, then app
    │   ├── desk_link.py           # same-site /desk/ open button
    │   ├── enhancement.py         # unfinished-turn backlog
    │   ├── schema.py              # DocType contract for writes
    │   ├── writes.py              # payload hash, target check, plain card text
    │   ├── autofill.py            # system defaults, items and party from a sentence
    │   ├── targeting.py           # words → DocType, status filters, counts, records list
    │   ├── present.py             # text / table / chart / file views, next-step buttons
    │   ├── apps.py                # installed app routes
    │   ├── imports.py             # import-template match
    │   ├── conversation.py        # newest history window
    │   ├── detectors.py           # fallback when the model is off
    │   ├── moderation/            # abuse + work_gate
    │   ├── llm/provider.py        # OpenAI-compatible client
    │   ├── rag/                   # retrieve, role-filtered
    │   ├── rdf/                   # label → fieldname
    │   ├── charts/                # SVG builders
    │   └── tools/
    │       ├── agent.py           # model-directed tool loop
    │       └── registry.py        # session-user tools
    ├── skills/                    # seed skill content
    └── erp_ai_assistant/          # DocTypes, Workspace, Reports
```

## API surface (session user)

| Method | Role |
|---|---|
| `erpnext_ai_assistant.api.chat.run` | Send a message (POST, optional `request_id` for live steps); returns answer + `contains_abuse` + charts / pending card / `suggestions` |
| `erpnext_ai_assistant.api.chat.upload_attachment` | Private upload of an image, CSV, XLSX, PDF, or text file |
| `erpnext_ai_assistant.api.chat.blank_import_template` | CSV header row for one DocType, same columns as a Frappe blank import |
| `erpnext_ai_assistant.api.chat.approve_action` | Execute pending write after ack |
| `erpnext_ai_assistant.api.chat.reject_action` | Cancel pending write |
| `erpnext_ai_assistant.api.chat.bootstrap` | Panel boot (persona, branding, overlays, blocked flag) |
| `erpnext_ai_assistant.api.chat.pending_cards` | Cards in one of your chats still waiting for Approve (the panel shows them when a chat is reopened) |
| `erpnext_ai_assistant.api.mcp.handle` | MCP endpoint (POST, JSON-RPC 2.0): `initialize`, `ping`, `tools/list`, `tools/call` |

Every `run` response includes:

```json
{
  "status": "complete | refused_abuse | refused_work | blocked | …",
  "contains_abuse": false,
  "abuse": {
    "hit": false,
    "category": null,
    "score": 0,
    "matched": [],
    "event_name": null,
    "blocked_now": false
  },
  "message": "…",
  "chat_id": "…",
  "charts": [],
  "pending_action": null,
  "suggestions": [{"label": "Show the list", "send": "show them as a list"}]
}
```

Realtime thinking steps publish on `erp_ai_thinking` to the asking user's own room, with `chat_id` and the `request_id` from `run`. The panel shows only the steps for the message it is waiting on.

## Files and Data Import review

The composer accepts images, CSV, XLSX, PDF, and plain text (5 MB). Files are stored as private Frappe Files owned by the signed-in user.

- **Images** are sent to the model as image input so it can read them. They are not written into ERP documents.
- **CSV / XLSX** are compared with Frappe Data Import templates. A template is the target DocType's importable columns (field names and labels, including child-table columns). The reply ranks the closest DocTypes and lists mapped columns, required fields that are missing, and file columns that do not match a field.
- **Blank template.** Each suggestion can download a one-row CSV header for that DocType. That is the same column list you would start from in Desk → Data Import → Download Template, without sample records.
- **Guided import.** When the header matches one DocType you may import, the assistant builds a corrected file (header renames only; cell values stay as you wrote them) and a warning-row file. Approve the card to create one Data Import and start it. The reply quotes Success, Partial Success, Error, Timed Out, still running, or blocked. Failed rows can be downloaded. Ask "ماذا حدث للاستيراد" later for the same status.
- **Open the tool.** "افتح أداة الاستيراد" still returns a button to `/desk/data-import` when you can read Data Import.

## Security model

- **No Guest** chat.
- ERP reads/writes use the **session user** only.
- Abuse list is seeded + always unioned at scan time; hits create **ERP AI Abuse Event**.
- Threshold on Settings can append **Blocked User** and notify manager roles.
- Writes require a checkbox and acknowledgment text. The payload is hashed and cannot be edited before `approve_action`. Approval runs once.
- Cards are created only by the assistant's server code, for the logged-in user; users cannot insert or edit them over REST. Only the person who asked can approve; a manager can reject.
- Approval re-checks permission on that record, blocked DocTypes, and update values, strips protected fields (`owner`, `docstatus`, …), and refuses a card whose record changed after it was made or that is more than a day old.
- Endpoints that change data accept POST only, so a link cannot approve, reject, or chat.
- Answer text is built as text nodes; only links to this site are clickable.
- Uploaded files are private to the signed-in user. A spreadsheet match does not insert rows.
- MCP is off until a System Manager turns it on. It accepts only signed-in Desk users and POST requests (a browser session also needs Frappe's CSRF token), never saves a record, and logs every tool call.
- API keys must live in Password / `site_config` / env — **never** in this repository.
- Enhancement excerpts are System Manager only and are not copied into the knowledge index.

## Development docs

| Doc | Contents |
|---|---|
| [`docs/PLAN.md`](docs/PLAN.md) | Product decisions and scope |
| [`docs/SRS.md`](docs/SRS.md) | Functional requirements |
| [`docs/architecture.md`](docs/architecture.md) | Pipeline, DocTypes, tools |
| [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md) | Pipeline test IDs |
| [`docs/USABILITY_FIXES.md`](docs/USABILITY_FIXES.md) | Usability and security fixes found by testing as everyday users, with status |
| [`docs/PANEL_REDESIGN_PLAN.md`](docs/PANEL_REDESIGN_PLAN.md) | The approved panel redesign: design, phases, reviews, progress |
| [`docs/ARCHITECTURE_REVIEW.md`](docs/ARCHITECTURE_REVIEW.md) | Agent architecture best practice compared with this code |
| [`docs/CHAT_DESIGN_RESEARCH.md`](docs/CHAT_DESIGN_RESEARCH.md) | How other in-app assistants design their chat |
| [`docs/FLOW_COMPARISON.md`](docs/FLOW_COMPARISON.md) | Frappe Flow and this assistant: one message step by step, with charts |

```bash
bench --site your.site run-tests --app erpnext_ai_assistant
```

## Contributing

Contributions are welcome, with or without code. Start with a [good first issue](https://github.com/ahmad18189/erpnext_ai_assistant/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22), or see everything marked [help wanted](https://github.com/ahmad18189/erpnext_ai_assistant/issues?q=is%3Aissue+is%3Aopen+label%3A%22help+wanted%22).

[CONTRIBUTING.md](CONTRIBUTING.md) explains how to set up a test site, run the tests, and the rules every change must keep.

## License

MIT — see [`license.txt`](license.txt).

---

## Author

Built by **Ahmed Abdelrahman** (أحمد عبد الرحمن), CTO and business, technology & AI consultant. I help companies turn business problems into working systems: AI agents and assistants, operations platforms, integrations, automation and fractional CTO leadership.

Need help with this project or something similar? [Website](https://ahmad18189.github.io/) · [LinkedIn](https://www.linkedin.com/in/ahmad18189/) · [GitHub](https://github.com/ahmad18189) · [ahmad18189@gmail.com](mailto:ahmad18189@gmail.com)
