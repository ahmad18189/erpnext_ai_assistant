"""Report tools: find, describe and run Query, Script, Custom and Report Builder reports as the user.

Runs in-process and rolls back everything it writes (safe on a site with real data). ERPNext cases are
skipped on a Frappe-only site.
	bench --site <site> run-tests --skip-before-tests --module erpnext_ai_assistant.test_reports
"""

import unittest
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase as IntegrationTestCase  # Frappe 15 name

from erpnext_ai_assistant.services import mcp, reports
from erpnext_ai_assistant.services.tools import agent

HAS_ERPNEXT = "erpnext" in frappe.get_installed_apps()
NO_ROLE_USER = "erp-ai-report-test@example.com"


def _no_role_user() -> str:
	if not frappe.db.exists("User", NO_ROLE_USER):
		frappe.get_doc({"doctype": "User", "email": NO_ROLE_USER, "first_name": "Report Test", "user_type": "System User", "send_welcome_email": 0}).insert(ignore_permissions=True)
	return NO_ROLE_USER


class TestReports(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self._commit = patch.object(frappe.db, "commit", lambda *a, **k: None)
		self._commit.start()
		# Reports take the company from Desk's defaults. A site that has companies but no default one
		# (ERPNext installed, setup wizard not run) gets one for the length of the test.
		self._set_company = False
		if HAS_ERPNEXT and not (frappe.defaults.get_user_default("Company") or frappe.defaults.get_global_default("company")):
			company = frappe.db.get_value("Company", {}, "name")
			if company:
				frappe.defaults.set_user_default("company", company)  # the key Desk reads
				self._set_company = True

	def tearDown(self):
		self._commit.stop()
		frappe.set_user("Administrator")
		frappe.db.rollback()
		if self._set_company:
			frappe.defaults.clear_user_default("company")
			frappe.db.rollback()

	def test_default_parsing(self):
		self.assertEqual(reports._resolve_default('"Due Date"', "x", "Co"), "Due Date")
		self.assertEqual(reports._resolve_default('["Fiscal Year"]', "x", "Co"), "Fiscal Year")
		self.assertEqual(reports._resolve_default('frappe.defaults.get_user_default("Company")', "company", "Co"), "Co")
		self.assertEqual(reports._resolve_default('frappe.defaults.get_default("company")', "company", "Co"), "Co")
		self.assertEqual(reports._resolve_default("frappe.datetime.get_today()", "to_date", "Co"), frappe.utils.nowdate())
		self.assertEqual(
			reports._resolve_default("frappe.datetime.add_months(frappe.datetime.get_today(), -1)", "from_date", "Co"),
			str(frappe.utils.add_months(frappe.utils.nowdate(), -1)),
		)
		self.assertIsNone(reports._resolve_default("frappe.boot.sysdefaults.x ? 0 : 1", "x", "Co"))
		found = reports._js_filters(
			'filters: [{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", reqd: 1 },'
			' { fieldname: "view", label: __("View"), fieldtype: "Select", options: ["A", "B"], default: "A" }]'
		)
		self.assertEqual([(f["fieldname"], f["reqd"], f["options"]) for f in found], [("company", True, "Company"), ("view", False, ["A", "B"])])

	@unittest.skipUnless(HAS_ERPNEXT, "ERPNext not installed")
	def test_find_reports_in_arabic_and_english(self):
		self.assertEqual(reports.list_reports("stock balance")["reports"][0]["name"], "Stock Balance")
		self.assertEqual(reports.list_reports("accounts receivable")["reports"][0]["name"], "Accounts Receivable")
		# The Arabic title is whatever this ERPNext version's translation says, so search with a word from it.
		title_ar = reports._arabic_names().get("Accounts Receivable") or ""
		word = next((w for w in title_ar.split() if len(w) >= 4), "")
		if word and word != "Accounts":
			self.assertIn("Accounts Receivable", [r["name"] for r in reports.list_reports(word)["reports"]])
		builder = reports.list_reports(report_type="Report Builder")["reports"]
		self.assertTrue(builder and all(r["report_type"] == "Report Builder" for r in builder))

	@unittest.skipUnless(HAS_ERPNEXT, "ERPNext not installed")
	def test_run_query_report_with_desk_defaults(self):
		info = reports.describe_report("Accounts Receivable")
		company = next(f for f in info["filters"] if f["fieldname"] == "company")
		self.assertTrue(company["reqd"])
		out = reports.run_report("Accounts Receivable", {}, limit=2)
		self.assertIn("company", out["defaults_applied"])
		self.assertEqual(out["defaults_applied"]["report_date"], frappe.utils.nowdate())
		self.assertLessEqual(out["returned_count"], 2)
		self.assertTrue(out["columns"] and all("fieldname" in c for c in out["columns"]))
		# An empty required filter is asked for, not guessed.
		out = reports.run_report("General Ledger", {"company": ""})
		self.assertEqual(out["status"], "need_input")
		self.assertIn("company", [f["fieldname"] for f in out["missing_filters"]])

	@unittest.skipUnless(HAS_ERPNEXT, "ERPNext not installed")
	def test_financial_statement_gets_fiscal_years_and_summary(self):
		out = reports.run_report("Profit and Loss Statement", {}, limit=5)
		self.assertIn("from_fiscal_year", out["defaults_applied"])
		self.assertEqual(out["defaults_applied"]["filter_based_on"], "Fiscal Year")
		self.assertIn("summary", out)

	@unittest.skipUnless(HAS_ERPNEXT, "ERPNext not installed")
	def test_report_builder_and_custom_report(self):
		info = reports.describe_report("Item-wise Price List Rate")
		self.assertIn("price_list_rate", info["columns"])
		out = reports.run_report("Item-wise Price List Rate", {"docstatus": 0}, limit=3)
		self.assertEqual(out["report_type"], "Report Builder")
		self.assertIn("price_list_rate", [c["fieldname"] for c in out["columns"]])
		from frappe.desk.query_report import save_report

		name = save_report("Accounts Receivable", "AI Test Receivable", frappe.as_json([{"fieldname": "party", "label": "Party"}]), "{}")  # as Desk sends them
		custom = reports.describe_report(name)
		self.assertEqual(custom["report_type"], "Custom Report")
		self.assertIn("company", [f["fieldname"] for f in custom["filters"]])  # filters come from the base report
		out = reports.run_report(name, {}, limit=2)
		self.assertIn("company", out["defaults_applied"])

	@unittest.skipUnless(HAS_ERPNEXT, "ERPNext not installed")
	def test_prepared_report_is_queued_once(self):
		with (
			patch("frappe.desk.query_report._run", return_value={"prepared_report": True, "doc": None}),
			patch("frappe.core.doctype.prepared_report.prepared_report.get_reports_in_queued_state", return_value=[]),
			patch("frappe.core.doctype.prepared_report.prepared_report.make_prepared_report", return_value={"name": "PR-1"}) as make,
		):
			out = reports.run_report("Accounts Receivable", {})
			self.assertEqual((out["status"], out["prepared_report"]), ("preparing", "PR-1"))
			make.assert_called_once()
		with (
			patch("frappe.desk.query_report._run", return_value={"prepared_report": True, "doc": None}),
			patch("frappe.core.doctype.prepared_report.prepared_report.get_reports_in_queued_state", return_value=[{"name": "PR-1"}]),
			patch("frappe.core.doctype.prepared_report.prepared_report.make_prepared_report") as make,
		):
			self.assertEqual(reports.run_report("Accounts Receivable", {})["prepared_report"], "PR-1")
			make.assert_not_called()

	@unittest.skipUnless(HAS_ERPNEXT, "ERPNext not installed")
	def test_permission(self):
		frappe.set_user(_no_role_user())
		self.assertNotIn("Accounts Receivable", [r["name"] for r in reports.list_reports("receivable")["reports"]])
		result = agent.dispatch("run_report", {"report_name": "Accounts Receivable"}, None, "en")
		self.assertIn("error", result)
		self.assertNotIn("rows", result)

	@unittest.skipUnless(HAS_ERPNEXT, "ERPNext not installed")
	def test_mcp_and_panel_evidence(self):
		with patch.object(mcp, "_settings", return_value={"mcp_enabled": 1}):
			names = {t["name"] for t in mcp.definitions()}
			self.assertTrue({"list_reports", "describe_report", "run_report"} <= names)
			out = mcp.call_tool({"name": "run_report", "arguments": {"report_name": "Accounts Receivable", "limit": 1}})
			self.assertFalse(out["isError"])
			self.assertEqual(out["structuredContent"]["report"], "Accounts Receivable")
		result = agent.dispatch("run_report", {"report_name": "Accounts Receivable", "limit": 1}, "chat-x", "en")
		signals = []
		agent._note_signal(signals, "run_report", {"report_name": "Accounts Receivable"}, result)
		self.assertTrue(agent._has_live_evidence(signals))
		self.assertIn("report Accounts Receivable", agent._checked_line(signals, "en"))
