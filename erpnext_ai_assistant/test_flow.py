"""Frappe Flow integration: where the panel's model comes from, and the tools Flow can call.

These run with or without Flow on the test site: Flow itself is patched out where it matters.
"""

from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase as IntegrationTestCase  # Frappe 15 name

from erpnext_ai_assistant import flow_tools, hooks
from erpnext_ai_assistant.services import flow as bridge
from erpnext_ai_assistant.services.llm import provider
from erpnext_ai_assistant.services.tools import agent


def settings(**overrides):
	base = {"enabled": 1, "model": "gpt-test", "provider_base_url": "https://example.test/v1/", "temperature": 0.2, "max_tokens": 64}
	return frappe._dict({**base, **overrides})


class TestModelRoute(IntegrationTestCase):
	def route(self, source, own_key, flow_model):
		with (
			patch.object(provider, "get_openai_api_key", return_value=own_key),
			patch.object(bridge, "pick_model", return_value=flow_model),
		):
			return provider.model_route(settings(model_source=source))

	def test_automatic_prefers_own_key_then_flow(self):
		self.assertEqual(self.route("Automatic", "sk-x", "Claude")["source"], "own")
		self.assertEqual(self.route("Automatic", None, "Claude"), {"source": "flow", "model": "Claude"})
		self.assertIsNone(self.route("Automatic", None, None))
		# A site that never saved the new field behaves as Automatic.
		self.assertEqual(self.route(None, "sk-x", "Claude")["source"], "own")

	def test_flow_source_falls_back_to_own_key(self):
		self.assertEqual(self.route("Frappe Flow", "sk-x", "Claude")["source"], "flow")
		own = self.route("Frappe Flow", "sk-x", None)
		self.assertEqual((own["source"], own["base"], own["model"]), ("own", "https://example.test/v1", "gpt-test"))

	def test_own_source_never_uses_flow(self):
		self.assertIsNone(self.route("Own API key", None, "Claude"))

	def test_chat_message_goes_through_flow(self):
		seen = {}

		def fake(model_name, messages, tools=None, temperature=0.2, max_tokens=2048, timeout=60):
			seen.update(model=model_name, tools=tools, max_tokens=max_tokens)
			return {"role": "assistant", "content": "ok"}

		with (
			patch.object(provider, "get_openai_api_key", return_value=None),
			patch.object(bridge, "pick_model", return_value="Claude"),
			patch.object(bridge, "completion", side_effect=fake),
			patch.object(provider, "_consume_call_quota") as quota,
			patch.object(provider, "_audit_provider_call") as audit,
		):
			out = provider.chat_message([{"role": "user", "content": "hi"}], tools=[{"type": "function"}], settings=settings())
		self.assertEqual(out["content"], "ok")
		self.assertEqual(seen, {"model": "Claude", "tools": [{"type": "function"}], "max_tokens": 64})
		quota.assert_called_once()
		audit.assert_called_once()

	def test_no_model_anywhere_raises(self):
		with (
			patch.object(provider, "get_openai_api_key", return_value=None),
			patch.object(bridge, "pick_model", return_value=None),
		):
			self.assertFalse(provider.has_model(settings()))
			with self.assertRaises(frappe.ValidationError):
				provider.chat_message([{"role": "user", "content": "hi"}], settings=settings())

	def test_check_key_reports_flow_model(self):
		with (
			patch.object(provider, "get_openai_api_key", return_value=None),
			patch.object(bridge, "pick_model", return_value="Claude"),
			patch.object(bridge, "completion", return_value={"role": "assistant", "content": "pong"}),
		):
			out = provider.check_key(settings())
		self.assertTrue(out["ok"])
		self.assertIn("Claude", out["message"])


class TestBridge(IntegrationTestCase):
	def test_message_shape(self):
		message = SimpleNamespace(
			model_dump=lambda: {
				"content": None,
				"role": "assistant",
				"function_call": None,
				"tool_calls": [{"id": "c1", "type": "function", "function": {"name": "count_records", "arguments": '{"doctype": "ToDo"}'}}],
			}
		)
		out = bridge.as_openai_message(message)
		self.assertEqual(out["tool_calls"][0]["function"]["name"], "count_records")
		self.assertNotIn("function_call", out)
		self.assertEqual(bridge.as_openai_message({"content": "hi", "tool_calls": None}), {"role": "assistant", "content": "hi"})

	def test_without_flow_everything_is_off(self):
		with patch.object(bridge, "available", return_value=False):
			self.assertFalse(bridge.ready())
			self.assertEqual(bridge.chat_models(), [])
			self.assertIsNone(bridge.pick_model(settings()))

	def test_pick_model_prefers_the_named_one(self):
		with patch.object(bridge, "ready", return_value=True), patch.object(bridge, "chat_models", return_value=["A", "B"]):
			self.assertEqual(bridge.pick_model(settings(flow_model="B")), "B")
			self.assertEqual(bridge.pick_model(settings(flow_model="Gone")), "A")
			self.assertEqual(bridge.pick_model(settings()), "A")


class TestFlowTools(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_hooks_match_the_tools(self):
		names = [path.rsplit(".", 1)[1] for path in hooks.flow_tools]
		self.assertEqual(tuple(names), flow_tools.TOOL_NAMES)
		panel = {spec["function"]["name"] for spec in agent.TOOL_SPECS}
		self.assertEqual(set(names), panel | {"list_my_requests"})
		if flow_tools.Tool is not None:
			for name in names:
				self.assertIsInstance(getattr(flow_tools, name), flow_tools.Tool)

	def test_read_runs_as_the_user_and_is_audited(self):
		out = flow_tools.run("count_records", {"doctype": "ToDo"})
		self.assertIsInstance(out["total"], int)
		self.assertTrue(frappe.db.exists("ERP AI Audit Log", {"event_type": "flow_tool", "payload_json": ["like", "%count_records%"]}))

	def test_change_is_only_prepared(self):
		before = frappe.db.count("ToDo")
		out = flow_tools.run("propose_write", {"doctype": "ToDo", "action": "create", "values": {"description": "from flow"}})
		self.assertEqual(out.get("status"), "pending")
		self.assertFalse(out["saved"])
		self.assertEqual(frappe.db.count("ToDo"), before)
		chat = frappe.db.get_value("ERP AI Pending Action", out["pending_action"], "chat")
		self.assertEqual(frappe.db.get_value("ERP AI Chat", chat, "route"), "mcp")
		self.assertTrue(frappe.db.exists("ERP AI Message", {"chat": chat, "content": ["like", "Frappe Flow:%"]}))

	def test_setting_off_refuses(self):
		with patch.object(bridge, "tools_enabled", return_value=False):
			self.assertIn("error", flow_tools.run("count_records", {"doctype": "ToDo"}))

	def test_blocked_user_and_unknown_tool_refused(self):
		with patch("erpnext_ai_assistant.services.moderation.abuse.is_user_blocked", return_value=True):
			self.assertIn("error", flow_tools.run("count_records", {"doctype": "ToDo"}))
		self.assertIn("error", flow_tools.run("delete_everything", {}))

	def test_no_agent_without_a_flow_model(self):
		with patch.object(bridge, "chat_models", return_value=[]):
			self.assertEqual(flow_tools.agents(), [])
