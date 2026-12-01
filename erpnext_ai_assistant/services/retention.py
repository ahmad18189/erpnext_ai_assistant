"""Delete old assistant records, once a day (hooks.py scheduler_events).

Each table has its own "keep for N days" setting in ERP AI Settings → Retention. 0 (the default) keeps
everything, so nothing is deleted until an administrator sets a number. Deletes are permanent.
"""

from __future__ import annotations

import frappe
from frappe.utils import add_days, cint, now_datetime

BATCH = 500


def run_daily():
	settings = frappe.get_single("ERP AI Settings")
	out = {
		"chats": purge_chats(cint(settings.get("retention_chat_days"))),
		"audit": _purge_table("ERP AI Audit Log", cint(settings.get("retention_audit_days"))),
		"abuse": _purge_table("ERP AI Abuse Event", cint(settings.get("retention_abuse_days"))),
	}
	frappe.db.commit()
	return out


def _cutoff(days: int):
	return add_days(now_datetime(), -days)


def _purge_table(doctype: str, days: int) -> int:
	if days <= 0:
		return 0
	removed = 0
	while True:
		names = frappe.get_all(doctype, filters={"creation": ("<", _cutoff(days))}, pluck="name", limit=BATCH)
		if not names:
			return removed
		frappe.db.delete(doctype, {"name": ("in", names)})
		removed += len(names)
		frappe.db.commit()


def purge_chats(days: int) -> int:
	"""Chats not changed for N days, with their messages, charts, queries and resolved requests."""
	if days <= 0:
		return 0
	waiting = list(
		set(frappe.get_all("ERP AI Pending Action", filters={"status": ("in", ("pending", "queued", "starting"))}, pluck="chat")) - {None, ""}
	)
	filters = {"modified": ("<", _cutoff(days))}
	if waiting:
		filters["name"] = ("not in", waiting)
	removed = 0
	while True:
		chats = frappe.get_all("ERP AI Chat", filters=filters, pluck="name", limit=BATCH, order_by="modified asc")
		if not chats:
			return removed
		messages = frappe.get_all("ERP AI Message", filters={"chat": ("in", chats)}, pluck="name", limit=0)
		if messages:
			for child in ("ERP AI Generated Chart", "ERP AI Generated Query"):
				frappe.db.delete(child, {"message": ("in", messages)})
		frappe.db.delete("ERP AI Pending Action", {"chat": ("in", chats)})
		frappe.db.delete("ERP AI Message", {"chat": ("in", chats)})
		frappe.db.delete("ERP AI Chat", {"name": ("in", chats)})
		removed += len(chats)
		frappe.db.commit()
