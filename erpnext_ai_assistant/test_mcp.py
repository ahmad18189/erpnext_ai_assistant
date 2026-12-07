"""MCP server: protocol, gates, permission-scoped tools, and proposals that wait for Approve.

Runs in-process and rolls back everything it writes (safe on a site with real data).
	bench --site <site> run-tests --module erpnext_ai_assistant.test_mcp
"""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase as IntegrationTestCase  # Frappe 15 name

from erpnext_ai_assistant.services import mcp


class FakeSettings(dict):
	def get(self, key, default=None):
		return super().get(key, default)


def settings(**overrides):
	base = {"mcp_enabled": 1, "mcp_allow_proposals": 1, "allow_pending_writes": 1, "mcp_max_calls_per_user_day": 1000}
	return FakeSettings({**base, **overrides})


def rpc(method, params=None, request_id=1):
	body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
	if request_id is not None:
		body["id"] = request_id
	return body


class TestMcp(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		# handle_payload commits; keep these tests from committing anything.
		self._commit = patch.object(frappe.db, "commit", lambda *a, **k: None)
		self._commit.start()

	def tearDown(self):
		self._commit.stop()
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_initialize_and_list_tools(self):
		with patch.object(mcp, "_settings", return_value=settings()):
			status, body = mcp.handle_payload(rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}))
			self.assertEqual(status, 200)
			self.assertEqual(body["result"]["protocolVersion"], "2025-06-18")
			self.assertIn("approve", body["result"]["instructions"].lower())
			_, body = mcp.handle_payload(rpc("initialize", {"protocolVersion": "1999-01-01"}))
			self.assertEqual(body["result"]["protocolVersion"], mcp.LATEST_VERSION)
			_, body = mcp.handle_payload(rpc("tools/list"))
			tools = {t["name"]: t for t in body["result"]["tools"]}
			for name in ("query_records", "count_records", "describe_doctype", "list_doctypes", "propose_write", "list_my_requests"):
				self.assertIn(name, tools)
			self.assertTrue(tools["count_records"]["annotations"]["readOnlyHint"])
			self.assertFalse(tools["propose_write"]["annotations"]["destructiveHint"])
			self.assertEqual(tools["count_records"]["inputSchema"]["required"], ["doctype"])

	def test_notifications_and_bad_requests(self):
		with patch.object(mcp, "_settings", return_value=settings()):
			self.assertEqual(mcp.handle_payload(rpc("notifications/initialized", request_id=None)), (202, None))
			status, body = mcp.handle_payload({"method": "ping"})
			self.assertEqual((status, body["error"]["code"]), (400, mcp.INVALID_REQUEST))
			_, body = mcp.handle_payload(rpc("resources/list"))
			self.assertEqual(body["error"]["code"], mcp.METHOD_NOT_FOUND)
			_, body = mcp.handle_payload(rpc("tools/call", {"name": "drop_tables", "arguments": {}}))
			self.assertEqual(body["error"]["code"], mcp.INVALID_PARAMS)
			self.assertEqual(mcp.handle_payload(rpc("ping"))[1]["result"], {})

	def test_gates(self):
		with patch.object(mcp, "_settings", return_value=settings(mcp_enabled=0)):
			status, body = mcp.handle_payload(rpc("tools/list"))
			self.assertEqual(status, 403)
			self.assertIn("turned off", body["error"]["message"])
		with patch.object(mcp, "_settings", return_value=settings()):
			frappe.set_user("Guest")
			self.assertEqual(mcp.handle_payload(rpc("tools/list"))[0], 401)
			frappe.set_user("Administrator")
			with patch("erpnext_ai_assistant.services.moderation.abuse.is_user_blocked", return_value=True):
				self.assertEqual(mcp.handle_payload(rpc("tools/list"))[0], 403)
		with patch.object(mcp, "_settings", return_value=settings(mcp_allow_proposals=0)):
			names = {t["name"] for t in mcp.definitions()}
			self.assertNotIn("propose_write", names)
			self.assertNotIn("list_my_requests", names)

	def test_daily_limit(self):
		frappe.cache.delete_value(f"erp_ai_mcp_calls:{frappe.session.user}:{frappe.utils.nowdate()}")
		with patch.object(mcp, "_settings", return_value=settings(mcp_max_calls_per_user_day=2)):
			call = rpc("tools/call", {"name": "list_installed_apps", "arguments": {}})
			self.assertEqual(mcp.handle_payload(call)[0], 200)
			self.assertEqual(mcp.handle_payload(call)[0], 200)
			status, body = mcp.handle_payload(call)
			self.assertEqual(status, 429)
			self.assertIn("2", body["error"]["message"])
		frappe.cache.delete_value(f"erp_ai_mcp_calls:{frappe.session.user}:{frappe.utils.nowdate()}")

	def test_count_is_permission_scoped(self):
		with patch.object(mcp, "_settings", return_value=settings()):
			out = mcp.call_tool({"name": "count_records", "arguments": {"doctype": "ToDo"}})
			self.assertFalse(out["isError"])
			self.assertEqual(out["structuredContent"]["doctype"], "ToDo")
			self.assertIsInstance(out["structuredContent"]["total"], int)
			# A Desk user without roles reads only their own User row, and gets an error for an admin-only DocType.
			user = _desk_user_without_roles()
			frappe.set_user(user)
			out = mcp.call_tool({"name": "query_records", "arguments": {"doctype": "User", "fields": ["name", "email"]}})
			self.assertEqual([r["name"] for r in out["structuredContent"]["rows"]], [user])
			out = mcp.call_tool({"name": "query_records", "arguments": {"doctype": "ERP AI Audit Log", "fields": ["name"]}})
			self.assertTrue(out["isError"])
			self.assertNotIn("structuredContent", out)

	def test_propose_write_waits_for_approve_in_the_mcp_chat(self):
		with patch.object(mcp, "_settings", return_value=settings()):
			before = frappe.db.count("ToDo")
			from erpnext_ai_assistant.api.chat import pending_cards

			# Cards already waiting on this site (a real one, or an earlier manual test) are not this test's.
			waiting = len(pending_cards(mcp.mcp_chat("en")))
			out = mcp.call_tool(
				{"name": "propose_write", "arguments": {"doctype": "ToDo", "action": "create", "values": {"description": "MCP test todo"}}},
				client="Claude Code",
			)
			result = out["structuredContent"]
			self.assertEqual((result["status"], result["saved"]), ("pending", False))
			self.assertIn("MCP requests", result["next"])
			self.assertEqual(frappe.db.count("ToDo"), before)  # nothing saved
			card = frappe.get_doc("ERP AI Pending Action", result["pending_action"])
			chat = frappe.get_doc("ERP AI Chat", card.chat)
			self.assertEqual((chat.route, chat.user, card.status), ("mcp", "Administrator", "pending"))
			self.assertTrue(frappe.db.exists("ERP AI Message", {"chat": chat.name, "content": ["like", "Claude Code:%"]}))
			# The same chat is reused, and the panel can show the card again.
			again = mcp.call_tool({"name": "propose_write", "arguments": {"doctype": "ToDo", "action": "create", "values": {"description": "second"}}})
			self.assertEqual(frappe.db.get_value("ERP AI Pending Action", again["structuredContent"]["pending_action"], "chat"), chat.name)
			self.assertEqual(len(pending_cards(chat.name)), waiting + 2)
			listed = mcp.call_tool({"name": "list_my_requests", "arguments": {"status": "pending"}})["structuredContent"]
			self.assertEqual({r["name"] for r in listed["requests"]} >= {card.name}, True)
			self.assertTrue(frappe.db.exists("ERP AI Audit Log", {"event_type": "mcp_tool", "payload_json": ["like", "%propose_write%"]}))

	def test_pending_cards_are_private(self):
		with patch.object(mcp, "_settings", return_value=settings()):
			chat = mcp.mcp_chat("en")
		frappe.set_user(_desk_user_without_roles())
		from erpnext_ai_assistant.api.chat import pending_cards

		with self.assertRaises(frappe.PermissionError):
			pending_cards(chat)


def _desk_user_without_roles() -> str:
	email = "erp-ai-mcp-test@example.com"
	if not frappe.db.exists("User", email):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": "MCP Test", "user_type": "System User", "send_welcome_email": 0}).insert(ignore_permissions=True)
	return email
