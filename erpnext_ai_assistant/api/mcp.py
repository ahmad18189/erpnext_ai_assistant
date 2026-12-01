"""MCP endpoint: POST /api/method/erpnext_ai_assistant.api.mcp.handle

Frappe signs the request in before this runs (OAuth bearer token, `token key:secret`, or a Desk session with
its CSRF token). Guests get 401 with the site's OAuth metadata, so MCP clients can start the OAuth flow.
"""

import json

import frappe
from werkzeug.wrappers import Response

from erpnext_ai_assistant.services import mcp


@frappe.whitelist(allow_guest=True, methods=["POST", "GET", "DELETE"])
def handle(**_ignored):
	request = frappe.request
	if request.method != "POST":
		# No server-to-client stream and no sessions: GET and DELETE are not offered.
		return _respond(405, mcp.error_body(None, mcp.INVALID_REQUEST, "Only POST is supported."), {"Allow": "POST"})
	if frappe.session.user == "Guest":
		from frappe.integrations.oauth2 import get_resource_url

		return _respond(
			401,
			mcp.error_body(None, mcp.INVALID_REQUEST, "Authentication required."),
			{"WWW-Authenticate": f'Bearer resource_metadata="{get_resource_url()}/.well-known/oauth-protected-resource"'},
		)
	try:
		payload = json.loads(request.get_data(as_text=True) or "null")
	except ValueError:
		return _respond(400, mcp.error_body(None, mcp.PARSE_ERROR, "Body is not valid JSON."))
	client = request.headers.get("User-Agent", "")[:60] or "MCP client"
	status, body = mcp.handle_payload(payload, client=_client_name(payload, client))
	return _respond(status, body)


def _client_name(payload, fallback: str) -> str:
	info = ((payload or {}).get("params") or {}).get("clientInfo") if isinstance(payload, dict) else None
	if isinstance(info, dict) and info.get("name"):
		return str(info["name"])[:60]
	return fallback


def _respond(status: int, body, headers: dict | None = None) -> Response:
	response = Response(
		json.dumps(body, ensure_ascii=False, default=str) if body is not None else "",
		status=status,
		mimetype="application/json",
	)
	for key, value in (headers or {}).items():
		response.headers[key] = value
	return response
