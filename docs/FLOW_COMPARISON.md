# Frappe Flow and this assistant: how one message is handled

Frappe Flow is the AI assistant built into Frappe from v16.60. This page follows one message through each system, step by step, then shows how the two work together.

Sources: Flow's code in Frappe 16.63 (`frappe/flow`) and its docs at docs.frappe.io/framework/flow; this app's `services/run_chat.py`, `services/tools/agent.py` and `services/mcp.py`.

## Chart 1: one message in this assistant

Everything runs inside the web request on your site. Fixed rules answer first; the model is the last resort.

```mermaid
flowchart TD
    A[User types in the Desk panel<br/>Arabic or English] --> B{Guest, assistant off,<br/>or user blocked?}
    B -- yes --> X1[Refuse]
    B -- no --> C[Save chat and message]
    C --> D{Abuse words?}
    D -- yes --> X2[Log abuse event<br/>block at threshold]
    D -- no --> E{Work question?<br/>fixed rules, no model}
    E -- no --> X3[Fixed refusal text]
    E -- yes --> F[Load memory and persona<br/>by role, page, app]
    F --> G{Arabic message?}
    G -- yes --> H[One small model call:<br/>translate dialect, match words<br/>to real DocTypes and reports]
    G -- no --> I
    H --> I{Clear match?<br/>count, list, chart,<br/>Desk link, create}
    I -- yes --> J[Fixed rule answers<br/>no model call]
    I -- no --> K[Tool loop: up to 6 rounds<br/>model picks an allowed tool]
    K --> L[Server checks permission<br/>and schema, runs as the user]
    L --> K
    J --> M{Is it a change?}
    K --> M
    M -- yes --> N[Pending Action card:<br/>before and after, real record]
    N --> O{User presses Approve?}
    O -- yes --> P[Save as the user]
    O -- no --> Q[Nothing saved]
    M -- no --> R[Answer with a Checked line<br/>and buttons: list, chart, Excel]
    P --> S[Audit log row]
    R --> S
```

## Chart 2: one message in Frappe Flow

Flow hands the chat to a separate process, the flow server. The model drives every step; the site is called back for each tool.

```mermaid
flowchart TD
    A[User types at /flow<br/>or the Desk side panel] --> B{Has the Flow User role<br/>and may use this agent?}
    B -- no --> X1[Refuse]
    B -- yes --> C[Flow Session saved<br/>agent, model, approval mode]
    C --> D[Sent to the flow server<br/>a separate process on the bench]
    D --> E[Model call through LiteLLM<br/>agent instructions, skills, memory]
    E --> F{Model asks for a tool?}
    F -- no --> Z[Final answer streamed to the chat]
    F -- yes --> G{Does the tool<br/>change data?}
    G -- no --> K
    G -- yes --> H{Approval mode}
    H -- Auto, the default --> I[A reviewer agent<br/>approves or denies]
    H -- Ask for approval --> J[User sees the change<br/>Approve or Deny]
    H -- Auto-approve, triggers --> K
    I --> K[Flow server calls the site back<br/>tool runs as the session owner]
    J --> K
    K --> L[Tool result returns to the model]
    L --> M{Iteration limit or<br/>token budget hit?}
    M -- no --> E
    M -- yes --> Y[Run fails with a reason]
    Z --> R[Flow Run saved:<br/>tokens and cost]
    Y --> R
```

## Chart 3: both together, with the integration on

On Frappe 16.60 or later the two share models and tools. The panel keeps working, and the same tools answer in Flow.

```mermaid
flowchart LR
    subgraph Site[Your Frappe site]
        P[Assistant panel<br/>Desk and app pages]
        FL[Flow chat<br/>/flow and side panel]
        MC[MCP clients<br/>Claude, ChatGPT, Cursor]
        T[The assistant's tools<br/>permission checks, Arabic matching,<br/>reports, propose_write]
        C[Approve cards<br/>panel, History, MCP requests]
        DB[(Site records)]
    end
    subgraph Models[Models]
        OK[Own OpenAI-compatible key]
        FM[Model connected in Flow<br/>Anthropic, OpenAI, Gemini, others]
    end
    P -- own key set --> OK
    P -- no own key, or Flow chosen --> FM
    FL --> FM
    P --> T
    FL -- agent erpnext_ai_assistant/assistant --> T
    MC --> T
    T -- reads as the user --> DB
    T -- a change --> C
    C -- user approves --> DB
```

## Step by step

| Step | This assistant | Frappe Flow |
|---|---|---|
| Where the user types | A panel over Desk and every installed app page, including `/crm` | The `/flow` page, or a side panel on Desk pages (Ctrl+I) |
| Who may chat | Any Desk user who is not blocked | Users with the **Flow User** role, per agent and per model |
| First checks | Abuse-word scan, then a fixed work-only gate, both before any model call | None of these; the agent's instructions set the tone |
| Language | Arabic dialect is translated and matched to real DocTypes and reports first | Whatever the model does with the message |
| Who decides the next step | Fixed rules first (count, list, chart, link, create). The model only when no rule matches | The model, on every step |
| Where the loop runs | Inside the web request, at most 6 tool rounds and a 90-second deadline | In the flow server, a separate process, up to 100 iterations by default |
| Tools | 13 fixed tools, each checked on the server | Built-in document, report, code and web tools, plus tools from apps and scripts |
| Reading records | `frappe.get_list` as the user, plus office scope | As the session owner, with their permissions |
| Changing records | Always a card. The user presses Approve, whatever the settings | Depends on the chat's mode: a reviewer agent (default), the user, or no one |
| Numbers | A "Checked:" line built from the tool result follows a model-written number | The model's own wording |
| Unattended work | None | Triggers on a schedule or a document event, with no approval step |
| Cost control | Calls per user per day | Iteration limit and token budget per agent |
| Record of the turn | ERP AI Chat, Message and Audit Log rows | Flow Session and Flow Run, with tokens and cost |
| When no model is reachable | Fixed rules still answer counts and lists | No answer |
| What must be running | The site | The site, the flow server, and background workers for triggers |

## What the integration changes

| | Before | With Flow on the site |
|---|---|---|
| Model for the panel | Its own key only | Its own key, or any model connected in Flow |
| Using the assistant from Flow | Not possible | Pick the agent `erpnext_ai_assistant/assistant` in a Flow chat |
| A change asked for in Flow | Flow's own tools, under Flow's approval mode | The assistant's `propose_write`: a card that waits for Approve in the panel |
| Audit | Panel and MCP calls | Also one `flow_tool` row per tool call from Flow |

Setup is in the README under "Frappe Flow".
