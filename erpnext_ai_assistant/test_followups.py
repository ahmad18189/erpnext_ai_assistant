"""Fixes found while testing with a real model on 7 December 2026."""

import frappe
from frappe.tests.utils import FrappeTestCase as IntegrationTestCase  # Frappe 15 name

from erpnext_ai_assistant.services import targeting
from erpnext_ai_assistant.services.moderation.work_gate import is_work_related
from erpnext_ai_assistant.services.tools import agent


def _step(*_args, **_kwargs):
	return None


class TestCompareStates(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		for status in ("Open", "Open", "Closed"):
			frappe.get_doc({"doctype": "ToDo", "description": f"compare test {status}", "status": status}).insert()

	def tearDown(self):
		frappe.db.rollback()

	def test_two_states_are_either_not_both(self):
		filters, note = targeting.state_filters_for("ToDo", "how many todo are open versus closed", "en")
		self.assertEqual(len(filters), 1)
		self.assertEqual((filters[0][1], filters[0][2], set(filters[0][3])), ("status", "in", {"Open", "Closed"}))
		self.assertIn(" or ", note)
		total, _note, problem = targeting.filtered_count("ToDo", "how many todo are open versus closed", "en")
		self.assertFalse(problem)
		self.assertEqual(total, frappe.db.count("ToDo", {"status": ["in", ["Open", "Closed"]]}))

	def test_one_state_is_unchanged(self):
		filters, note = targeting.state_filters_for("ToDo", "how many open todo", "en")
		self.assertEqual(filters, [["ToDo", "status", "=", "Open"]])
		self.assertEqual(note, "open")
		self.assertEqual(targeting.state_breakdown("ToDo", "how many open todo", "en"), [])

	def test_compare_answers_one_number_per_state(self):
		rows = dict(targeting.state_breakdown("ToDo", "Compare how many ToDo records are Open versus Closed", "en"))
		self.assertEqual(rows["open"], frappe.db.count("ToDo", {"status": "Open"}))
		self.assertEqual(rows["closed"], frappe.db.count("ToDo", {"status": "Closed"}))
		out = agent._targeted_turn("Compare how many ToDo records are Open versus Closed, and tell me which is larger.", None, "en", _step)
		self.assertIn(f"open {rows['open']}", out["answer"])
		self.assertIn(f"closed {rows['closed']}", out["answer"])
		self.assertNotIn("0 ToDo records", out["answer"])

	def test_compare_in_arabic(self):
		out = agent._targeted_turn("كم عدد المهام المفتوحة والمغلقة", None, "ar", _step)
		self.assertIn("مفتوحة", out["answer"])
		self.assertIn("مغلقة", out["answer"])

	def test_format_breakdown(self):
		self.assertIn("The larger is open.", targeting.format_breakdown("ToDo", [("open", 6), ("closed", 0)], "en"))
		self.assertIn("They are equal.", targeting.format_breakdown("ToDo", [("open", 2), ("closed", 2)], "en"))
		self.assertIn("الأكثر: مفتوحة.", targeting.format_breakdown("ToDo", [("مفتوحة", 6), ("مغلقة", 0)], "ar"))


class TestWorkGate(IntegrationTestCase):
	def test_everyday_task_questions_are_work(self):
		# No route: the HTTP API and MCP send none, so the words alone must be enough.
		self.assertTrue(is_work_related("اعطني ملخص سريع عن وضع المهام عندي وايش اللي لازم اسويه اول"))
		self.assertTrue(is_work_related("Which of my tasks look most urgent this week and why do you think so, given everything due?"))
		self.assertTrue(is_work_related("وش وضع المبيعات هالشهر مقارنة بالشهر اللي قبله وهل فيه تقرير يوضح الفرق"))

	def test_off_work_is_still_refused(self):
		self.assertFalse(is_work_related("write a poem about my tasks"))
		self.assertFalse(is_work_related("اكتب قصيدة عن المهام"))
		self.assertFalse(is_work_related("What is the capital of France and how far is it from Berlin by train in the winter months?"))
