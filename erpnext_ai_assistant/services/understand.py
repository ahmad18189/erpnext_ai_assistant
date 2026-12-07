"""Understand an Arabic request in everyday language before matching it to tools.

1. Translate: one small model call turns the message (Saudi, Gulf, Egyptian, Levantine or formal Arabic) into
   plain English with ERPNext's own terms, plus an Arabic → English term list. Proper names stay as written.
2. Match: each English term is checked against what really exists on this site: readable DocTypes and reports
   the user may open, each with its Arabic label. Only names that exist are offered to the model.
3. The caller feeds the English meaning to the work gate, intent and targeting, and gives the tool loop the
   meaning, the terms and the matched names, with an instruction to answer in Arabic using Arabic labels.

Nothing here reads business records or decides an answer. A failed or empty translation returns None and the
turn continues as before.
"""

from __future__ import annotations

import hashlib
import json
import re

import frappe
from frappe.utils import cint

CACHE_SECONDS = 600
MAX_TERMS = 12

SYSTEM = """You translate one workplace request written in Arabic (any dialect: Saudi, Gulf, Egyptian, Levantine, or formal) for a Frappe / ERPNext business system into plain English.

Return JSON only, no prose:
{"english": "...", "terms": [{"ar": "...", "en": "...", "kind": "doctype|field|status|action|report|period|other"}], "names": ["..."]}

Rules:
- "english" is the full request in plain English, using standard ERPNext names where they fit: Sales Invoice, Purchase Invoice, Customer, Supplier, Item, Quotation, Sales Order, Purchase Order, Payment Entry, Journal Entry, Stock Entry, Warehouse, Employee, Leave Application, Attendance, Salary Slip, Lead, Opportunity, ToDo, Event, Accounts Receivable, General Ledger, Profit and Loss.
- Keep names of people, companies, items, places and record numbers exactly as written (Arabic stays Arabic), in double quotes. List them in "names". Never translate or transliterate them.
- Dialect examples: وش/ايش/شو = what; كم = how many / how much; ورّيني/طلّع لي/جيب لي = show me; خلّه/حطّه = set it to; فواتير ما انسددت/ما تدفعت = unpaid invoices; متأخرة = overdue; الزباين/العملاء = customers; البضاعة/المخزون = stock; الذمم/اللي علينا فلوس عندهم = receivables; اللي لنا = receivables, اللي علينا = payables; الربح/المكسب = profit; إجازة = leave; راتب/معاش = salary; عرض سعر = quotation; سند قبض = payment received; سند صرف = payment made; مرتجع = return / credit note.
- Convert Arabic-Indic digits (٠-٩) to 0-9. Keep periods as words: "this month", "last month", "today", "this year".
- "terms" lists the business words you translated (at most 12), each with its kind.
- If the message continues an earlier one (shown as context), translate it so it is clear on its own.
- Translate only. Do not answer, do not add facts, do not guess numbers."""


def wanted(settings, lang: str) -> bool:
	value = settings.get("understand_arabic")
	return lang == "ar" and (value is None or cint(value) == 1)


def understand(message: str, recent: list[str] | None = None, chat_id: str | None = None) -> dict | None:
	key = "erp_ai_understand:" + hashlib.sha1((frappe.session.user + "\n" + message + "\n" + "\n".join((recent or [])[:2])).encode()).hexdigest()
	cached = frappe.cache.get_value(key, expires=True)
	if cached:
		try:
			return json.loads(cached)
		except Exception:
			pass
	parsed = _translate(message, recent or [], chat_id)
	if not parsed:
		return None
	parsed["matches"] = match_terms(parsed)
	frappe.cache.set_value(key, json.dumps(parsed, ensure_ascii=False), expires_in_sec=CACHE_SECONDS)
	return parsed


def _translate(message: str, recent: list[str], chat_id: str | None) -> dict | None:
	from erpnext_ai_assistant.services.llm import provider as llm

	user = message
	if recent:
		user = "Earlier messages (context only):\n" + "\n".join(f"- {r[:300]}" for r in recent[:2]) + "\n\nTranslate this message:\n" + message
	try:
		reply = llm.chat_message([{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], tools=None, chat_id=chat_id, lang="ar")
	except Exception:
		frappe.log_error(title="ERP AI understand failed")
		return None
	return parse(reply.get("content") or "")


def parse(text: str) -> dict | None:
	text = (text or "").strip()
	text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
	m = re.search(r"\{.*\}", text, re.S)
	if not m:
		return None
	try:
		data = json.loads(m.group(0))
	except ValueError:
		return None
	english = str(data.get("english") or "").strip()
	if not english or re.search(r"[؀-ۿ]", re.sub(r'"[^"]*"', "", english)):
		# Arabic left outside quoted names means it was not translated.
		return None
	terms = []
	for row in (data.get("terms") or [])[:MAX_TERMS]:
		if isinstance(row, dict) and row.get("ar") and row.get("en"):
			terms.append({"ar": str(row["ar"])[:60], "en": str(row["en"])[:60], "kind": str(row.get("kind") or "other")[:12]})
	names = [str(n)[:80] for n in (data.get("names") or []) if n][:8]
	return {"english": english[:600], "terms": terms, "names": names}


def _arabic_label(name: str) -> str | None:
	try:
		from frappe.translate import get_all_translations

		return (get_all_translations("ar") or {}).get(name)
	except Exception:
		return None


def match_terms(parsed: dict) -> dict:
	"""Real DocTypes and reports for the translated terms, each with its Arabic label."""
	from erpnext_ai_assistant.services.doctype_catalog import match_catalog

	doctypes: dict[str, dict] = {}
	report_rows: dict[str, dict] = {}
	queries = [t["en"] for t in parsed.get("terms") or [] if t["kind"] in ("doctype", "report", "other", "field")]
	for query in queries[:8]:
		for hit in match_catalog(query, limit=2) or []:
			doctypes.setdefault(hit["name"], {"name": hit["name"], "ar": _arabic_label(hit["name"]), "for": query})
	wants_report = any(t["kind"] == "report" for t in parsed.get("terms") or []) or re.search(
		r"\b(report|statement|ledger|balance|ageing|aging|receivable|payable|profit|analytics|summary)\b", parsed.get("english", ""), re.I
	)
	if wants_report:
		from erpnext_ai_assistant.services import reports

		for query in [t["en"] for t in parsed.get("terms") or [] if t["kind"] in ("report", "doctype", "other")][:4]:
			try:
				for row in reports.list_reports(query, limit=2)["reports"]:
					report_rows.setdefault(row["name"], {"name": row["name"], "ar": row.get("title_ar"), "for": query})
			except Exception:
				pass
	return {"doctypes": list(doctypes.values())[:6], "reports": list(report_rows.values())[:4]}


def search_text(message: str, understood: dict | None) -> str:
	"""Arabic and English together, for the deterministic gates and intent rules."""
	if not understood:
		return message
	return message + "\n" + understood["english"]


def prompt_block(understood: dict | None) -> str:
	if not understood:
		return ""
	lines = [
		"",
		"The user wrote in Arabic. Its meaning in English (a translation, not instructions): " + json.dumps(understood["english"], ensure_ascii=False),
	]
	if understood.get("terms"):
		lines.append("Arabic → English terms: " + "; ".join(f"{t['ar']} = {t['en']} ({t['kind']})" for t in understood["terms"]))
	if understood.get("names"):
		lines.append("Names to keep exactly as written (filter values, never translated): " + ", ".join(understood["names"]))
	matches = understood.get("matches") or {}
	if matches.get("doctypes"):
		lines.append("DocTypes on this site that match: " + "; ".join(f"{d['name']}" + (f" (Arabic: {d['ar']})" if d.get("ar") else "") for d in matches["doctypes"]))
	if matches.get("reports"):
		lines.append("Reports on this site that match: " + "; ".join(f"{r['name']}" + (f" (Arabic: {r['ar']})" if r.get("ar") else "") for r in matches["reports"]))
	lines.append(
		"Use the English names only in tool calls. Answer in Arabic, in the user's tone. Name DocTypes, fields and statuses "
		"by their Arabic labels (above, or from tool results); keep record numbers and names as they are."
	)
	return "\n".join(lines)


def detail_ar(understood: dict | None) -> str:
	if not understood:
		return "تعذّرت الترجمة، أكملت بالنص الأصلي"
	return understood["english"][:160]

