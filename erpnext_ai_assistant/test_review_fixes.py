"""Fixes from docs/REVIEW_2026-12-01.md (the "Now" items). Writes nothing: commits are patched, all is rolled back.
	bench --site <site> run-tests --skip-before-tests --module erpnext_ai_assistant.test_review_fixes
"""

import json
from datetime import date
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase as IntegrationTestCase  # Frappe 15 name

from erpnext_ai_assistant.services import retention
from erpnext_ai_assistant.services.llm import provider
from erpnext_ai_assistant.services.tools import agent

HAS_ERPNEXT = "erpnext" in frappe.get_installed_apps()


class TestReviewFixes(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self._commit = patch.object(frappe.db, "commit", lambda *a, **k: None)
		self._commit.start()

	def tearDown(self):
		self._commit.stop()
		frappe.set_user("Administrator")
		frappe.db.rollback()

	# U2
	def test_frustration_is_answered_not_logged(self):
		from erpnext_ai_assistant.services.moderation import abuse

		with patch.object(abuse, "get_settings", return_value=frappe._dict(moderation_enabled=1, abuse_terms=[])):
			before = frappe.db.count("ERP AI Abuse Event")
			for text in ("this report is useless", "النظام زفت ليش ما يطلع التقرير", "stupid filter again"):
				out = abuse.scan_abuse(text)
				self.assertFalse(out["hit"], text)
				self.assertTrue(out["frustration"], text)
			self.assertEqual(frappe.db.count("ERP AI Abuse Event"), before)
			with patch.object(abuse, "_maybe_block_user", return_value=False):
				self.assertTrue(abuse.scan_abuse("you are useless, idiot")["hit"])  # a real insult still counts

	# A2
	def test_fit_result_keeps_valid_json(self):
		big = {"doctype": "Customer", "total": 900, "rows": [{"name": f"C-{i}", "customer_name": "x" * 80} for i in range(900)]}
		text = agent.fit_result(big)
		self.assertLessEqual(len(text), agent.RESULT_CHARS)
		data = json.loads(text)
		self.assertEqual(data["total"], 900)
		self.assertEqual(data["truncated"]["rows"]["of"], 900)
		self.assertEqual(len(data["rows"]), data["truncated"]["rows"]["shown"])
		small = {"rows": [1, 2]}
		self.assertEqual(json.loads(agent.fit_result(small)), small)
		self.assertLessEqual(len(agent.fit_result({"text": "y" * 20000, "more": "z" * 20000})), agent.RESULT_CHARS)
		self.assertLessEqual(len(agent.fit_result({"text": "y" * 20000})), agent.RESULT_CHARS)
		self.assertGreaterEqual(agent.MAX_ROUNDS, 5)

	# A3
	def test_run_report_by_words(self):
		if not HAS_ERPNEXT:
			return
		from erpnext_ai_assistant.services import reports

		out = reports.run_report("receivable accounts", {}, limit=1)
		self.assertIn(out["report"], ("Accounts Receivable", "Accounts Receivable Summary"))
		self.assertEqual(out["matched_report"], {"asked": "receivable accounts", "used": out["report"]})
		self.assertNotIn("matched_report", reports.run_report("Accounts Receivable", {}, limit=1))
		self.assertEqual(reports.describe_report("stock balance")["name"], "Stock Balance")

	# D5
	def test_dead_report_tool_is_gone(self):
		from erpnext_ai_assistant.services.tools import registry

		self.assertFalse(hasattr(registry, "tool_erp_report"))

	# D6
	def test_export_child_fields_respect_permlevel(self):
		if not HAS_ERPNEXT:
			return
		from erpnext_ai_assistant.services import sheets

		df = frappe.get_meta("Sales Invoice").get_field("items")
		allowed = set(frappe.get_meta("Sales Invoice Item").get_permitted_fieldnames(parenttype="Sales Invoice"))
		with patch.object(frappe.model.meta.Meta, "get_permitted_fieldnames", return_value=sorted(allowed - {"rate", "amount"})):
			picked = sheets._child_fields(df, "Sales Invoice")
		self.assertTrue(picked)
		self.assertNotIn("rate", picked)
		self.assertNotIn("amount", picked)

	# U1
	def test_key_alert_once_a_day(self):
		key = f"erp_ai_key_alert:401:{date.today().isoformat()}"
		frappe.cache.delete_value(key)
		try:
			before = frappe.db.count("Notification Log", {"subject": "[ERP AI] Model call failed: HTTP 401"})
			with patch.object(frappe, "log_error"):
				provider.alert_admins(401)
				after_first = frappe.db.count("Notification Log", {"subject": "[ERP AI] Model call failed: HTTP 401"})
				provider.alert_admins(401)
			after_second = frappe.db.count("Notification Log", {"subject": "[ERP AI] Model call failed: HTTP 401"})
			managers = [u for u in frappe.get_all("Has Role", {"role": "System Manager", "parenttype": "User"}, pluck="parent") if u not in ("Administrator", "Guest")]
			if managers:
				self.assertGreater(after_first, before)
			self.assertEqual(after_first, after_second)
		finally:
			frappe.cache.delete_value(key)

	def test_check_key_without_key(self):
		with patch.object(provider, "get_openai_api_key", return_value=None):
			out = provider.check_key(frappe._dict(provider_base_url=None, model=None, model_source="Own API key"))
		self.assertFalse(out["ok"])

	# C4
	def test_retention_off_by_default_and_purges_old_rows(self):
		self.assertEqual(retention.purge_chats(0), 0)
		self.assertEqual(retention._purge_table("ERP AI Audit Log", 0), 0)
		old = frappe.get_doc({"doctype": "ERP AI Chat", "title": "retention test", "user": "Administrator"}).insert(ignore_permissions=True)
		msg = frappe.get_doc({"doctype": "ERP AI Message", "chat": old.name, "role": "user", "content": "x", "title": "retention test"}).insert(ignore_permissions=True)
		keep = frappe.get_doc({"doctype": "ERP AI Chat", "title": "retention keep", "user": "Administrator"}).insert(ignore_permissions=True)
		waiting = frappe.get_doc({"doctype": "ERP AI Chat", "title": "retention waiting", "user": "Administrator"}).insert(ignore_permissions=True)
		long_ago = "2020-01-01 00:00:00"
		for name in (old.name, waiting.name):
			frappe.db.set_value("ERP AI Chat", name, "modified", long_ago, update_modified=False)
		frappe.db.sql("insert into `tabERP AI Pending Action` (name, chat, status, creation, modified) values (%s, %s, 'pending', now(), now())", ("ret-test-pa", waiting.name))
		# Only chats unchanged since before 2021 qualify, so real chats on the site are never touched.
		days = (date.today() - date(2021, 1, 1)).days
		self.assertGreaterEqual(retention.purge_chats(days), 1)
		self.assertFalse(frappe.db.exists("ERP AI Chat", old.name))
		self.assertFalse(frappe.db.exists("ERP AI Message", msg.name))
		self.assertTrue(frappe.db.exists("ERP AI Chat", keep.name))
		self.assertTrue(frappe.db.exists("ERP AI Chat", waiting.name))
