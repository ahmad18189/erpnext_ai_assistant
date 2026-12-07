"""Everyday Arabic: translate, match to real names, and hand the tools an English meaning.

The model call is mocked, so this runs without a key and writes nothing (rolled back).
	bench --site <site> run-tests --skip-before-tests --module erpnext_ai_assistant.test_understand
"""

import json
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase as IntegrationTestCase  # Frappe 15 name

from erpnext_ai_assistant.services import understand as und

HAS_ERPNEXT = "erpnext" in frappe.get_installed_apps()


def reply(data) -> dict:
	return {"content": "```json\n" + json.dumps(data, ensure_ascii=False) + "\n```"}


class TestUnderstand(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.db.rollback()

	def test_parse_keeps_names_and_rejects_untranslated(self):
		got = und.parse(
			json.dumps(
				{
					"english": 'Show the unpaid invoices of "شركة الأفق"',
					"terms": [{"ar": "الفواتير اللي ما انسددت", "en": "unpaid Sales Invoice", "kind": "doctype"}],
					"names": ["شركة الأفق"],
				},
				ensure_ascii=False,
			)
		)
		self.assertEqual(got["names"], ["شركة الأفق"])
		self.assertEqual(got["terms"][0]["kind"], "doctype")
		self.assertIsNone(und.parse('{"english": "وش عندي اليوم"}'))  # Arabic outside quotes: not translated
		self.assertIsNone(und.parse("not json"))
		self.assertIsNone(und.parse('{"english": ""}'))

	def test_understand_matches_real_names_and_builds_the_prompt(self):
		data = {
			"english": "How many unpaid Sales Invoice this month?",
			"terms": [
				{"ar": "فواتير", "en": "Sales Invoice", "kind": "doctype"},
				{"ar": "ما انسددت", "en": "unpaid", "kind": "status"},
			],
			"names": [],
		}
		with patch("erpnext_ai_assistant.services.llm.provider.chat_message", return_value=reply(data)) as call:
			got = und.understand("كم فاتورة ما انسددت هالشهر؟ " + frappe.generate_hash(length=6))
			self.assertEqual(call.call_count, 1)
		self.assertEqual(got["english"], data["english"])
		if HAS_ERPNEXT:
			self.assertIn("Sales Invoice", [d["name"] for d in got["matches"]["doctypes"]])
		block = und.prompt_block(got)
		self.assertIn("Answer in Arabic", block)
		self.assertIn("ما انسددت = unpaid", block)
		self.assertIn("كم فاتورة", und.search_text("كم فاتورة", got))
		self.assertIn("Sales Invoice", und.search_text("كم فاتورة", got))

	def test_second_call_is_cached_and_failure_returns_none(self):
		text = "وش الربح هالسنة " + frappe.generate_hash(length=6)
		data = {"english": "What is the profit this year?", "terms": [{"ar": "الربح", "en": "Profit and Loss", "kind": "report"}], "names": []}
		with patch("erpnext_ai_assistant.services.llm.provider.chat_message", return_value=reply(data)) as call:
			first = und.understand(text)
			second = und.understand(text)
			self.assertEqual(call.call_count, 1)
		self.assertEqual(first["english"], second["english"])
		if HAS_ERPNEXT:
			self.assertIn("Profit and Loss Statement", [r["name"] for r in first["matches"]["reports"]])
		with patch("erpnext_ai_assistant.services.llm.provider.chat_message", side_effect=RuntimeError("down")):
			self.assertIsNone(und.understand("طلّع لي الزباين " + frappe.generate_hash(length=6)))

	def test_setting(self):
		self.assertTrue(und.wanted({"understand_arabic": None}, "ar"))
		self.assertTrue(und.wanted({"understand_arabic": 1}, "ar"))
		self.assertFalse(und.wanted({"understand_arabic": 0}, "ar"))
		self.assertFalse(und.wanted({"understand_arabic": 1}, "en"))


class TestEverydayArabicWithoutModel(IntegrationTestCase):
	"""What still works when the model is off or its key fails."""

	def tearDown(self):
		frappe.db.rollback()

	def test_abuse_matches_whole_words_only(self):
		from erpnext_ai_assistant.services.moderation.abuse import _term_hit
		from erpnext_ai_assistant.services.arabic import normalize_arabic

		def hit(term, text):
			return _term_hit(term, normalize_arabic(text), text.lower())

		self.assertFalse(hit("زب", "طلّع لي الزباين اللي عليهم فلوس"))
		self.assertFalse(hit("ass", "show the class list"))
		self.assertTrue(hit("زب", "يا زب"))
		self.assertTrue(hit("حمار", "يا حمارك"))
		self.assertTrue(hit("ass", "you ass"))

	def test_dialect_unpaid_words(self):
		if "erpnext" not in frappe.get_installed_apps():
			return
		from erpnext_ai_assistant.services.targeting import state_filters_for

		for text in ("كم فاتورة ما انسددت للحين؟", "الفواتير اللي مو مدفوعة", "الزباين اللي عليهم فلوس"):
			filters, note = state_filters_for("Sales Invoice", text, "ar")
			self.assertIn(["Sales Invoice", "outstanding_amount", ">", 0], filters, text)
			self.assertEqual(note, "غير مدفوعة")

	def test_fallback_never_shows_internal_context(self):
		from erpnext_ai_assistant.services.llm.provider import _fallback

		text = _fallback("وش الربح هالسنة؟", "Skills:\n## Frappe core\n# internal")
		self.assertNotIn("Skills", text)
		self.assertIn("مفتاح النموذج", text)
		self.assertIn("model key", _fallback("profit this year?", "Skills: x"))
