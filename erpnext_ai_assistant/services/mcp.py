"""The assistant's tools over the Model Context Protocol (MCP).

Claude, ChatGPT, Cursor and other MCP clients connect to
`/api/method/erpnext_ai_assistant.api.mcp.handle` and call the same tools the panel's model calls:
the same permission checks, office scope, Arabic field matching and status words.

Writes never happen here. `propose_write` stores a pending card in the user's "MCP" chat; the person
opens the panel in Desk and presses Approve, as for any card. Frappe authenticates the request first
(OAuth bearer token or `token api_key:api_secret`), so every tool runs as that user.

Transport: Streamable HTTP with one JSON response per POST and no session store, like Frappe's own
built-in MCP server (Frappe ≥ 16.5x, `/api/v2/mcp`), which offers generic document tools.
"""

from __future__ import annotations

import json
from typing import Any

import frappe
from frappe.utils import cint, nowdate

SERVER_NAME = "erpnext-ai-assistant"
SUPPORTED_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
LATEST_VERSION = SUPPORTED_VERSIONS[0]
DEFAULT_DAILY_CALLS = 1000
MCP_CHAT_TITLE = "MCP requests"

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
# search_manual reads docs.frappe.io, outside this site.
READ_ONLY_WEB = {**READ_ONLY, "openWorldHint": True}
PROPOSE = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}

TITLES = {
	"describe_doctype": "Describe a DocType",
	"query_records": "Query records",
	"count_records": "Count records",
	"list_doctypes": "Find a DocType",
	"list_installed_apps": "List installed apps",
	"list_modules": "List modules",
	"lookup_field": "Match a field label",
	"search_knowledge": "Search the site's help text",
	"search_manual": "Search the ERPNext manual",
	"propose_write": "Prepare a change for approval",
	"list_my_requests": "List my approval requests",
	"list_reports": "Find a report",
	"describe_report": "Describe a report's filters",
	"run_report": "Run a report",
}

LIST_MY_REQUESTS = {
	"name": "list_my_requests",
	"description": (
		"List the change requests this user prepared through MCP (propose_write), newest first, with their "
		"status: pending (waiting for Approve in the Desk panel), approved, rejected or failed. Use it to "
		"tell the user whether a change was saved. Never report a change as saved while it is pending."
	),
	"parameters": {
		"type": "object",
		"properties": {
			"status": {"type": "string", "enum": ["pending", "approved", "rejected", "failed"]},
			"limit": {"type": "integer", "minimum": 1, "maximum": 50},
		},
	},
}

INSTRUCTIONS = (
	"ERPNext AI Assistant tools for one Frappe site. Every tool runs as the signed-in user and returns only "
	"records that user's roles may read. Workflow: find the DocType (list_doctypes), read its fields "
	"(describe_doctype, lookup_field for Arabic or label-like names), then count_records or query_records. For balances, ageing, ledgers, profit and stock levels use the site's reports: list_reports, describe_report, run_report. "
	"Filters accept Arabic and English labels and status words. Never invent DocType or field names, and "
	"state numbers only from tool results. propose_write never saves: it prepares a card that the user "
	"approves in the assistant panel in Desk (History → \"MCP requests\"). After proposing, tell the user to "
	"approve it there, and check the outcome with list_my_requests."
)


class McpError(Exception):
	def __init__(self, code: int, message: str, status: int = 200, data: Any = None):
		super().__init__(message)
		self.code, self.message, self.status, self.data = code, message, status, data


# ── Settings and gates ──────────────────────────────────────────────────────────────────────────


def _settings():
	return frappe.get_cached_doc("ERP AI Settings")


def _flag(settings, field: str, default: int) -> int:
	value = settings.get(field)
	return default if value is None else cint(value)


def check_access() -> None:
	"""Refuse before any tool runs: MCP off, guests, website users, blocked users."""
	settings = _settings()
	if not cint(settings.get("mcp_enabled")):
		raise McpError(INVALID_REQUEST, "MCP is turned off in ERP AI Settings.", status=403)
	user = frappe.session.user
	if user == "Guest":
		raise McpError(INVALID_REQUEST, "Authentication required.", status=401)
	if frappe.db.get_value("User", user, "user_type") != "System User":
		raise McpError(INVALID_REQUEST, "MCP is only available to Desk users.", status=403)
	from erpnext_ai_assistant.services.moderation.abuse import is_user_blocked

	if is_user_blocked(user):
		raise McpError(INVALID_REQUEST, "This user is blocked from the assistant.", status=403)


def count_call() -> None:
	"""A per-user daily cap on tool calls (ERP AI Settings → MCP)."""
	limit = _flag(_settings(), "mcp_max_calls_per_user_day", DEFAULT_DAILY_CALLS)
	if limit <= 0:
		return
	# make_key adds the site prefix (incrby alone does not), so sites on one Redis keep separate counts.
	key = frappe.cache.make_key(f"erp_ai_mcp_calls:{frappe.session.user}:{nowdate()}")
	used = cint(frappe.cache.incrby(key, 1))
	if used == 1:
		frappe.cache.expire(key, 60 * 60 * 26)
	if used > limit:
		raise McpError(INVALID_REQUEST, f"Daily MCP limit reached ({limit} tool calls).", status=429)


def user_lang() -> str:
	lang = frappe.db.get_value("User", frappe.session.user, "language") or frappe.local.lang or "en"
	return "ar" if str(lang).lower().startswith("ar") else "en"


# ── Tools ───────────────────────────────────────────────────────────────────────────────────────


def tool_specs() -> list[dict]:
	"""The panel's active tools (ERPNext manual only with ERPNext; knowledge only where office scope allows)."""
	from erpnext_ai_assistant.services.tools import agent

	specs = [spec["function"] for spec in agent.active_tool_specs()]
	if not _flag(_settings(), "mcp_allow_proposals", 1) or not _flag(_settings(), "allow_pending_writes", 1):
		specs = [spec for spec in specs if spec["name"] != "propose_write"]
	else:
		specs.append(LIST_MY_REQUESTS)
	return specs


def definitions() -> list[dict]:
	out = []
	for spec in tool_specs():
		name = spec["name"]
		annotations = PROPOSE if name == "propose_write" else READ_ONLY_WEB if name == "search_manual" else READ_ONLY
		out.append(
			{
				"name": name,
				"title": TITLES.get(name, name),
				"description": spec.get("description") or "",
				"inputSchema": spec.get("parameters") or {"type": "object", "properties": {}},
				"annotations": {"title": TITLES.get(name, name), **annotations},
			}
		)
	return out


def mcp_chat(lang: str) -> str:
	"""The user's one chat for MCP cards, so they show in the panel's history."""
	user = frappe.session.user
	name = frappe.db.get_value("ERP AI Chat", {"user": user, "route": "mcp", "status": "Open"}, "name")
	if name:
		return name
	from erpnext_ai_assistant.services.naming import as_title

	chat = frappe.get_doc(
		{
			"doctype": "ERP AI Chat",
			"title": as_title("ERP AI Chat", MCP_CHAT_TITLE),
			"user": user,
			"route": "mcp",
			"status": "Open",
			"language": lang,
		}
	)
	chat.insert(ignore_permissions=True)  # always the caller's own chat
	return chat.name


def _note_card(chat: str, result: dict, client: str) -> None:
	"""A line in the MCP chat that names the client, so the person knows where the card came from."""
	from erpnext_ai_assistant.services.naming import as_title

	summary = result.get("summary") or ""
	frappe.get_doc(
		{
			"doctype": "ERP AI Message",
			"title": as_title("ERP AI Message", f"assistant: {summary[:70]}"),
			"chat": chat,
			"role": "assistant",
			"content": f"{client}: {summary}",
			"status": "complete",
			"reasoning_json": json.dumps([{"tool": "propose_write", "pending_action": result.get("pending_action")}]),
		}
	).insert(ignore_permissions=True)
	frappe.db.set_value("ERP AI Chat", chat, "modified", frappe.utils.now(), update_modified=False)


def list_my_requests(args: dict) -> dict:
	filters: dict[str, Any] = {"user": frappe.session.user, "chat": ["in", _my_mcp_chats()]}
	if args.get("status"):
		filters["status"] = args["status"]
	rows = frappe.get_all(
		"ERP AI Pending Action",
		filters=filters,
		fields=["name", "status", "action_type", "target_doctype", "target_name", "summary", "creation", "resolved_at"],
		order_by="creation desc",
		limit_page_length=min(max(cint(args.get("limit") or 10), 1), 50),
	)
	for row in rows:
		row["creation"] = str(row["creation"])
		row["resolved_at"] = str(row["resolved_at"]) if row.get("resolved_at") else None
	return {"requests": rows, "approve_in": "Desk → assistant panel → History → " + MCP_CHAT_TITLE}


def _my_mcp_chats() -> list[str]:
	return frappe.get_all("ERP AI Chat", filters={"user": frappe.session.user, "route": "mcp"}, pluck="name") or [""]


def call_tool(params: dict, client: str = "MCP client") -> dict:
	name = params.get("name")
	args = params.get("arguments") or {}
	if not isinstance(name, str):
		raise McpError(INVALID_PARAMS, "Tool name must be a string.")
	if not isinstance(args, dict):
		raise McpError(INVALID_PARAMS, "Tool arguments must be an object.")
	if name not in {spec["name"] for spec in tool_specs()}:
		raise McpError(INVALID_PARAMS, f"Unknown tool: {name}")
	count_call()
	result = run_tool(name, args, client)
	failed = isinstance(result, dict) and bool(result.get("error"))
	text = json.dumps(result, ensure_ascii=False, default=str)
	out = {"content": [{"type": "text", "text": text}], "isError": failed}
	if isinstance(result, dict) and not failed:
		out["structuredContent"] = json.loads(text)
	return out


def run_tool(name: str, args: dict, client: str, event: str = "mcp_tool") -> dict:
	"""Run one assistant tool as the signed-in user and write its audit row. MCP and Frappe Flow share it.

	A propose_write becomes a card in the user's "MCP requests" chat, named after the client that asked."""
	lang = user_lang()
	if name == "list_my_requests":
		result = list_my_requests(args)
	else:
		from erpnext_ai_assistant.services.tools import agent

		chat = mcp_chat(lang) if name == "propose_write" else None
		result = agent.dispatch(name, args, chat, lang)
		if name == "propose_write" and isinstance(result, dict) and result.get("status") == "pending":
			_note_card(chat, result, client)
			result = {
				**result,
				"saved": False,
				"next": "Ask the user to approve this card in Desk: assistant panel → History → " + MCP_CHAT_TITLE + ".",
			}
	_audit(name, args, result, event)
	return result


def _audit(tool: str, args: dict, result: Any, event: str = "mcp_tool") -> None:
	try:
		from erpnext_ai_assistant.services.naming import as_title

		status = (result.get("status") or ("error" if result.get("error") else "ok")) if isinstance(result, dict) else "ok"
		frappe.get_doc(
			{
				"doctype": "ERP AI Audit Log",
				"title": as_title("ERP AI Audit Log", f"{'flow' if event == 'flow_tool' else 'mcp'} {tool}"),
				"event_type": event,
				"user": frappe.session.user,
				"payload_json": json.dumps({"tool": tool, "arguments": args, "status": status}, ensure_ascii=False, default=str)[:4000],
			}
		).insert(ignore_permissions=True)
	except Exception:
		pass


# ── JSON-RPC ────────────────────────────────────────────────────────────────────────────────────


def initialize(params: dict) -> dict:
	asked = params.get("protocolVersion")
	return {
		"protocolVersion": asked if asked in SUPPORTED_VERSIONS else LATEST_VERSION,
		"capabilities": {"tools": {"listChanged": False}},
		"serverInfo": {"name": SERVER_NAME, "title": "ERPNext AI Assistant", "version": _app_version()},
		"instructions": INSTRUCTIONS,
	}


def _app_version() -> str:
	try:
		from erpnext_ai_assistant import __version__

		return str(__version__)
	except Exception:
		return "0"


def dispatch(method: str, params: dict, client: str) -> dict:
	if method == "initialize":
		return initialize(params)
	if method == "ping":
		return {}
	if method == "tools/list":
		return {"tools": definitions()}
	if method == "tools/call":
		return call_tool(params, client)
	raise McpError(METHOD_NOT_FOUND, f"Unknown MCP method: {method}")


def handle_payload(payload: Any, client: str = "MCP client") -> tuple[int, dict | None]:
	"""One JSON-RPC message in, (HTTP status, response body or None) out."""
	if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0" or not isinstance(payload.get("method"), str):
		return 400, error_body(None, INVALID_REQUEST, "Expected one JSON-RPC 2.0 request.")
	request_id = payload.get("id")
	params = payload.get("params") or {}
	if not isinstance(params, dict):
		return 400, error_body(request_id, INVALID_PARAMS, "params must be an object.")
	if "id" not in payload:
		return 202, None  # a notification, such as notifications/initialized
	try:
		check_access()
		result = dispatch(payload["method"], params, client)
		frappe.db.commit()
		return 200, {"jsonrpc": "2.0", "id": request_id, "result": result}
	except McpError as exc:
		frappe.db.rollback()
		return exc.status, error_body(request_id, exc.code, exc.message, exc.data)
	except frappe.PermissionError as exc:
		frappe.db.rollback()
		return 403, error_body(request_id, INVALID_REQUEST, str(exc) or "Not permitted.")
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title="ERP AI MCP error")
		return 500, error_body(request_id, INTERNAL_ERROR, "Internal error.")


def error_body(request_id, code: int, message: str, data: Any = None) -> dict:
	error = {"code": code, "message": message}
	if data is not None:
		error["data"] = data
	return {"jsonrpc": "2.0", "id": request_id, "error": error}
