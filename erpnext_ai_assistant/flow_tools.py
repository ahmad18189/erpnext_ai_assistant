"""The assistant's tools and agent for Frappe Flow (Frappe ≥ 16.60).

Flow reads the `flow_tools` and `flow_agents` hooks on `bench migrate` and after an app install. Each
tool below is the same tool the panel's model and the MCP server use: it runs as the person chatting,
with the same permission checks, office scope, Arabic field matching and status words.

`propose_write` still saves nothing. It prepares a card that the person approves in the assistant
panel in Desk (History → "MCP requests"), whatever approval mode the Flow chat is in.

On an older Frappe nothing reads these hooks, and this module defines no tools.
"""

from __future__ import annotations

from typing import Any

import frappe

try:
	from frappe.flow import Agent, Tool, ToolContext
except Exception:  # Frappe before 16.60
	Agent = Tool = ToolContext = None

CLIENT = "Frappe Flow"
PREFIX = "erpnext_ai_assistant__"

INSTRUCTIONS = (
	"You are the ERPNext AI Assistant for this Frappe site, working in Arabic and English. Reply in the "
	"language of the person's latest message: an Arabic question gets an Arabic answer and an English question "
	"an English answer. Arabic labels inside tool results are not a reason to switch language.\n"
	f"Your tools are named {PREFIX}<tool>. Every tool runs as the person chatting and returns only records "
	"their roles may read.\n"
	"Workflow: find the DocType (list_doctypes), read its fields (describe_doctype; lookup_field for Arabic or "
	"label-like names), then count_records or query_records. For balances, ageing, ledgers, profit and stock "
	"levels use the site's own reports: list_reports, describe_report, run_report. Filters accept Arabic and "
	"English labels and status words.\n"
	"Never invent DocType or field names. State a number only when a tool result gave it, and say which "
	"filters, company and period it used.\n"
	"To create, update, submit, cancel or delete a record, call propose_write. It never saves: it prepares a "
	'card that the person approves in the assistant panel in Desk (History → "MCP requests"). After proposing, '
	"tell them to approve it there, and use list_my_requests to check the outcome. Write the names History and "
	"MCP requests exactly as shown, untranslated. Never say a change was saved while its request is pending."
)


def _refusal() -> str | None:
	"""Why this person may not use the tools right now, or None."""
	from erpnext_ai_assistant.services import flow as flow_bridge
	from erpnext_ai_assistant.services.moderation.abuse import is_user_blocked

	settings = frappe.get_cached_doc("ERP AI Settings")
	if not frappe.utils.cint(settings.get("enabled")):
		return "The assistant is turned off in ERP AI Settings."
	if not flow_bridge.tools_enabled(settings):
		return "The assistant's tools are turned off for Frappe Flow in ERP AI Settings."
	user = frappe.session.user
	if user == "Guest" or frappe.db.get_value("User", user, "user_type") != "System User":
		return "The assistant's tools are only available to Desk users."
	if is_user_blocked(user):
		return "This user is blocked from the assistant."
	return None


def active_names() -> list[str]:
	"""Tools on offer here: the panel's active tools, plus the request list when changes are allowed."""
	from erpnext_ai_assistant.services.tools import agent

	names = [spec["function"]["name"] for spec in agent.active_tool_specs()]
	settings = frappe.get_cached_doc("ERP AI Settings")
	allow = settings.get("allow_pending_writes")
	if allow is not None and not frappe.utils.cint(allow):
		return [name for name in names if name != "propose_write"]
	return [*names, "list_my_requests"]


def run(name: str, arguments: dict) -> dict:
	"""One tool call from Flow, as the session's owner (Flow signs them in before calling)."""
	refusal = _refusal()
	if refusal:
		return {"error": refusal}
	if name not in active_names():
		return {"error": f"The tool {name} is not available on this site."}
	from erpnext_ai_assistant.services import mcp

	return mcp.run_tool(name, dict(arguments or {}), CLIENT, event="flow_tool")


def _specs() -> dict[str, dict]:
	from erpnext_ai_assistant.services import mcp
	from erpnext_ai_assistant.services.tools import agent

	specs = {spec["function"]["name"]: spec["function"] for spec in agent.TOOL_SPECS}
	specs["list_my_requests"] = mcp.LIST_MY_REQUESTS
	return specs


def _make(name: str, spec: dict):
	def call(*, ctx: Any, **arguments: Any) -> dict:
		return run(name, arguments)

	call.__name__ = name
	call.__qualname__ = name
	call.__doc__ = spec.get("description") or name
	return Tool(
		name=name,
		description=spec.get("description") or name,
		parameters=spec.get("parameters") or {"type": "object", "properties": {}},
		func=call,
	)


# Each name here is listed under `flow_tools` in hooks.py, and must stay a module-level attribute:
# Flow calls a tool back by its import path.
TOOL_NAMES = (
	"describe_doctype",
	"query_records",
	"count_records",
	"list_doctypes",
	"list_installed_apps",
	"list_modules",
	"lookup_field",
	"search_knowledge",
	"search_manual",
	"list_reports",
	"describe_report",
	"run_report",
	"propose_write",
	"list_my_requests",
)

if Tool is not None:
	_SPECS = _specs()
	for _name in TOOL_NAMES:
		globals()[_name] = _make(_name, _SPECS[_name])


def agents() -> list:
	"""The `flow_agents` hook: one agent with the assistant's tools, on a model already connected in Flow.

	Returns nothing while Flow has no chat model or the setting is off; the next migrate adds it."""
	if Agent is None:
		return []
	from erpnext_ai_assistant.services import flow as flow_bridge

	settings = frappe.get_single("ERP AI Settings")
	if not flow_bridge.tools_enabled(settings):
		return []
	models = flow_bridge.chat_models()
	if not models:
		return []
	wanted = (settings.get("flow_model") or "").strip()
	tools = [globals()[name] for name in active_names() if name in TOOL_NAMES]
	return [
		Agent(
			name="ERP Assistant",
			model=wanted if wanted in models else models[0],
			description="Arabic and English answers from this site's records and reports. Changes wait for Approve.",
			instructions=INSTRUCTIONS,
			tools=tools,
		)
	]
