"""Reports as tools: find, describe and run any report the signed-in user may open in Desk.

Covers every Report type:
- Query Report / Script Report (ERPNext's Accounts Receivable, General Ledger, Stock Balance, …),
- Custom Report (a saved copy of one of those with its own columns and filters),
- Report Builder (a saved Report View: DocType, columns, filters, group by, totals).

Permission is Desk's: the report's roles (Has Role / Custom Role), report permission on its DocType, and
Link filter values the user may read. Query and script reports declare their filters in JavaScript, so the
filter list (and Desk's defaults such as the user's company, today, the fiscal year) is read from that file.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

import frappe
from frappe.utils import add_days, add_months, cint, getdate, nowdate, strip_html

from erpnext_ai_assistant.services.arabic import normalize_arabic

ROW_LIMIT = 50
MAX_ROW_LIMIT = 200
CELL_CHARS = 200
REPORT_TYPES = ("Report Builder", "Query Report", "Script Report", "Custom Report")


# ── Finding reports ─────────────────────────────────────────────────────────────────────────────


def _arabic_names() -> dict:
	try:
		from frappe.translate import get_all_translations

		return get_all_translations("ar") or {}
	except Exception:
		return {}


def _allowed_by_role(names: list[str]) -> set[str]:
	"""Reports whose Has Role (or Custom Role) list is empty or shares a role with the user."""
	from frappe.core.doctype.report.report import get_custom_allowed_roles

	mine = set(frappe.get_roles())
	roles: dict[str, set[str]] = {}
	for row in frappe.get_all("Has Role", filters={"parenttype": "Report", "parent": ["in", names]}, fields=["parent", "role"]):
		roles.setdefault(row.parent, set()).add(row.role)
	allowed = set()
	for name in names:
		custom = set(get_custom_allowed_roles("report", name) or [])
		need = custom or roles.get(name) or set()
		if not need or need & mine:
			allowed.add(name)
	return allowed


def list_reports(query: str | None = None, module: str | None = None, report_type: str | None = None, limit: int = 20) -> dict:
	filters: dict[str, Any] = {"disabled": 0}
	if module:
		filters["module"] = module
	if report_type in REPORT_TYPES:
		filters["report_type"] = report_type
	rows = frappe.get_all("Report", filters=filters, fields=["name", "report_type", "ref_doctype", "module", "is_standard"], order_by="name asc")
	allowed = _allowed_by_role([r.name for r in rows])
	ar = _arabic_names()
	words = [w for w in normalize_arabic(query).split() if len(w) > 1] if query else []
	readable: dict[str, bool] = {}
	out = []
	for row in rows:
		if row.name not in allowed or not row.ref_doctype:
			continue
		if row.ref_doctype not in readable:
			ptype = "read" if row.report_type == "Report Builder" else "report"
			readable[row.ref_doctype] = bool(frappe.db.exists("DocType", row.ref_doctype)) and frappe.has_permission(row.ref_doctype, ptype)
		if not readable[row.ref_doctype] or _office_blocked(row.ref_doctype):
			continue
		title_ar = ar.get(row.name) or ""
		title = normalize_arabic(row.name + " " + title_ar)
		around = normalize_arabic(" ".join([row.ref_doctype, ar.get(row.ref_doctype, ""), row.module or ""]))
		phrase = normalize_arabic(query or "")
		score = 0
		if words:
			score += 3 * sum(1 for w in words if w in title) + sum(1 for w in words if w in around and w not in title)
			if phrase and phrase in (normalize_arabic(row.name), normalize_arabic(title_ar)):
				score += 20  # the exact report name
			elif phrase and phrase in title:
				score += 8
			if not score:
				continue
		out.append(
			{
				"name": row.name,
				"title_ar": title_ar or None,
				"report_type": row.report_type,
				"ref_doctype": row.ref_doctype,
				"module": row.module,
				"custom": not cint(row.is_standard),
				"_score": score,
			}
		)
	out.sort(key=lambda r: (-r["_score"], r["custom"], r["name"]))
	limit = min(max(cint(limit) or 20, 1), 50)
	for row in out:
		row.pop("_score")
	return {"total": len(out), "reports": out[:limit], "note": "Call describe_report for the filters, then run_report."}


def _office_blocked(doctype: str) -> dict | None:
	from erpnext_ai_assistant.services.office_scope import guard_doctype

	return guard_doctype(doctype)


def _resolve_name(report_name: str) -> tuple[str, bool]:
	"""An exact name, or the best report this user may open for those words ("stock balance", "ذمم")."""
	if not report_name or frappe.db.exists("Report", report_name):
		return report_name, False
	try:
		hits = list_reports(report_name, limit=1)["reports"]
	except Exception:
		hits = []
	return (hits[0]["name"], True) if hits else (report_name, False)


def _with_match(out: dict, asked: str, guessed: bool) -> dict:
	if guessed and isinstance(out, dict):
		out["matched_report"] = {"asked": asked, "used": out.get("name") or out.get("report")}
	return out


def _report(report_name: str):
	"""The Report, checked the way Desk checks it before running."""
	if not report_name or not frappe.db.exists("Report", report_name):
		frappe.throw(f"No report named {report_name!r}. Call list_reports and use a returned name.")
	doc = frappe.get_doc("Report", report_name)
	if cint(doc.disabled):
		frappe.throw(f"Report {report_name} is disabled.")
	if not doc.is_permitted():
		frappe.throw(f"You don't have access to report {report_name}.", frappe.PermissionError)
	ptype = "read" if doc.report_type == "Report Builder" else "report"
	if not frappe.has_permission(doc.ref_doctype, ptype):
		frappe.throw(f"You need {ptype} permission on {doc.ref_doctype} for this report.", frappe.PermissionError)
	return doc


# ── Filters of query and script reports ─────────────────────────────────────────────────────────


def _base_report(doc):
	while doc.report_type == "Custom Report" and doc.reference_report:
		doc = frappe.get_doc("Report", doc.reference_report)
	return doc


def _report_js(doc) -> str:
	base = _base_report(doc)
	if base.is_standard == "Yes" and base.module:
		app = frappe.local.module_app.get(frappe.scrub(base.module))
		if app:
			folder = frappe.scrub(base.name)
			path = frappe.get_app_path(app, frappe.scrub(base.module), "report", folder, folder + ".js")
			if os.path.exists(path):
				text = open(path, encoding="utf-8").read()
				# ERPNext's financial statements share one filter list.
				if "erpnext.financial_statements" in text and "erpnext" in frappe.get_installed_apps():
					shared = frappe.get_app_path("erpnext", "public", "js", "financial_statements.js")
					if os.path.exists(shared):
						text += "\n" + open(shared, encoding="utf-8").read()
				return text
	return base.javascript or ""


_STR = r"""(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')"""


def _object_around(text: str, pos: int) -> str:
	"""The {...} literal that contains pos (brace counting, good enough for filter lists)."""
	depth, start = 0, pos
	while start > 0:
		start -= 1
		ch = text[start]
		if ch == "}":
			depth += 1
		elif ch == "{":
			if depth == 0:
				break
			depth -= 1
	depth, end = 0, pos
	while end < len(text):
		ch = text[end]
		if ch == "{":
			depth += 1
		elif ch == "}":
			if depth == 0:
				break
			depth -= 1
		end += 1
	return text[start : end + 1]


def _prop(obj: str, key: str) -> str | None:
	m = re.search(rf"\b{key}\s*:\s*(?:__\(\s*)?{_STR}", obj)
	if m:
		return m.group(1) if m.group(1) is not None else m.group(2)
	return None


def _js_filters(text: str) -> list[dict]:
	seen, out = set(), []
	for m in re.finditer(rf"\bfieldname\s*:\s*{_STR}", text):
		name = m.group(1) or m.group(2)
		if not name or name in seen:
			continue
		obj = _object_around(text, m.start())
		fieldtype = _prop(obj, "fieldtype")
		if not fieldtype:
			continue
		seen.add(name)
		options = _prop(obj, "options")
		listed = re.search(r"\boptions\s*:\s*\[([^\]]*)\]", obj)
		if listed:
			options = [a or b for a, b in re.findall(_STR, listed.group(1))]
		default = re.search(r"\bdefault\s*:\s*([^\n]+?)\s*,?\s*$", obj, re.M)
		out.append(
			{
				"fieldname": name,
				"label": _prop(obj, "label") or name,
				"fieldtype": fieldtype,
				"options": options,
				"reqd": bool(re.search(r"\breqd\s*:\s*(1|true)\b", obj)),
				"_default": default.group(1).strip() if default else None,
			}
		)
	return out


def _fiscal_year(company: str | None = None):
	if "erpnext" not in frappe.get_installed_apps():
		return None
	try:
		from erpnext.accounts.utils import get_fiscal_year

		return get_fiscal_year(nowdate(), company=company, as_dict=True)
	except Exception:
		return None


def _company() -> str | None:
	return frappe.defaults.get_user_default("Company") or frappe.defaults.get_global_default("company")


def _resolve_default(raw: str | None, fieldname: str, company: str | None):
	"""Desk's common default expressions, evaluated on the server. Anything else stays unset."""
	if not raw:
		return None
	text = raw.strip().rstrip(",")
	lit = re.fullmatch(_STR, text)
	if lit:
		return lit.group(1) if lit.group(1) is not None else lit.group(2)
	if re.fullmatch(r"-?\d+(\.\d+)?", text):
		return float(text) if "." in text else int(text)
	if text in ("true", "false"):
		return 1 if text == "true" else 0
	arr = re.fullmatch(r"\[\s*" + _STR + r"\s*(?:,.*)?\]", text)
	if arr:  # Select defaults written as ["Fiscal Year"]
		return arr.group(1) if arr.group(1) is not None else arr.group(2)
	low = text.lower().replace("'", '"')
	if re.search(r'get_(?:user_)?default\("company"\)', low):
		return company
	if "year_start_date" in low or "year_end_date" in low or "get_fiscal_year" in low:
		fy = _fiscal_year(company)
		if not fy:
			return None
		if "year_start_date" in low:
			return str(fy.year_start_date)
		if "year_end_date" in low:
			return str(fy.year_end_date)
		return fy.name
	m = re.search(r"add_months\([^,]*get_today\(\)\s*,\s*(-?\d+)\s*\)", low)
	if m:
		return str(add_months(nowdate(), int(m.group(1))))
	m = re.search(r"add_days\([^,]*get_today\(\)\s*,\s*(-?\d+)\s*\)", low)
	if m:
		return str(add_days(nowdate(), int(m.group(1))))
	if "month_start" in low:
		return str(getdate(nowdate()).replace(day=1))
	if "get_today" in low or "nowdate" in low:
		return nowdate()
	return None


def report_filters(doc) -> list[dict]:
	"""Filters of a query/script/custom report, each with the default Desk would apply."""
	company = _company()
	found = {f["fieldname"]: f for f in _js_filters(_report_js(doc))}
	for row in _base_report(doc).get("filters") or []:  # filters added in the Report form
		found.setdefault(
			row.fieldname,
			{
				"fieldname": row.fieldname,
				"label": row.label or row.fieldname,
				"fieldtype": row.fieldtype,
				"options": row.options,
				"reqd": bool(cint(row.mandatory)),
				"_default": json.dumps(row.default) if row.default else None,
			},
		)
	out = []
	for f in found.values():
		f = dict(f)
		f["default"] = _resolve_default(f.pop("_default"), f["fieldname"], company)
		if f["default"] is None and (f["reqd"] or "fiscal_year" in f["fieldname"]):
			# Desk fills these in onload scripts the server cannot run; the fiscal years matter to financial statements.
			f["default"] = _required_fallback(f["fieldname"], f["fieldtype"], company)
		out.append(f)
	return out


def _required_fallback(fieldname: str, fieldtype: str, company: str | None):
	if fieldname == "company":
		return company
	if fieldtype == "Date" and fieldname in ("to_date", "report_date", "as_on_date", "period_end_date", "date"):
		return nowdate()
	if fieldtype == "Date" and fieldname in ("from_date", "period_start_date"):
		fy = _fiscal_year(company)
		return str(fy.year_start_date) if fy else str(getdate(nowdate()).replace(day=1, month=1))
	if "fiscal_year" in fieldname:
		fy = _fiscal_year(company)
		return fy.name if fy else None
	return None


# ── Describe and run ────────────────────────────────────────────────────────────────────────────


def describe_report(report_name: str) -> dict:
	asked = report_name
	report_name, guessed = _resolve_name(report_name)
	return _with_match(_describe(report_name), asked, guessed)


def _describe(report_name: str) -> dict:
	doc = _report(report_name)
	blocked = _office_blocked(doc.ref_doctype)
	if blocked:
		return blocked
	info = {"name": doc.name, "title_ar": _arabic_names().get(doc.name), "report_type": doc.report_type, "ref_doctype": doc.ref_doctype, "module": doc.module}
	if doc.report_type == "Report Builder":
		params = json.loads(doc.json or "{}")
		info.update(
			{
				"columns": [c[0] if isinstance(c, list | tuple) else c for c in (params.get("fields") or params.get("columns") or [])]
				or "the DocType's list view columns",
				"saved_filters": params.get("filters") or [],
				"group_by": params.get("group_by"),
				"order_by": params.get("order_by") or params.get("sort_by"),
				"add_totals_row": bool(params.get("add_totals_row")),
				"how_to_filter": "Pass filters as {fieldname: value} or {fieldname: [operator, value]}. They are added to the saved filters.",
			}
		)
	else:
		info["filters"] = report_filters(doc)
		info["prepared_report"] = bool(cint(doc.prepared_report))
		info["how_to_filter"] = "Pass filters as {fieldname: value}. Filters you leave out use the default shown (as Desk does). Required filters without a default must be asked from the user."
	return info


def run_report(report_name: str, filters: dict | str | None = None, limit: int = ROW_LIMIT) -> dict:
	asked = report_name
	report_name, guessed = _resolve_name(report_name)
	return _with_match(_run(report_name, filters, limit), asked, guessed)


def _run(report_name: str, filters: dict | str | None, limit: int) -> dict:
	doc = _report(report_name)
	blocked = _office_blocked(doc.ref_doctype)
	if blocked:
		return blocked
	if isinstance(filters, str):
		try:
			filters = json.loads(filters or "{}")
		except ValueError:
			frappe.throw("filters must be a JSON object.")
	filters = dict(filters or {})
	limit = min(max(cint(limit) or ROW_LIMIT, 1), MAX_ROW_LIMIT)
	if doc.report_type == "Report Builder":
		return _run_builder(doc, filters, limit)
	return _run_query(doc, filters, limit)


def _run_builder(doc, filters: dict, limit: int) -> dict:
	columns, rows = doc.get_data(filters=filters or None, limit=limit + 1, user=frappe.session.user)
	cols = [_column(c) for c in columns]
	shaped = [_row(r, cols) for r in rows[:limit]]
	return {
		"report": doc.name,
		"report_type": doc.report_type,
		"columns": cols,
		"rows": shaped,
		"returned_count": len(shaped),
		"truncated": len(rows) > limit,
		"filters_used": filters,
	}


def _run_query(doc, filters: dict, limit: int) -> dict:
	from frappe.desk.query_report import _run

	declared = report_filters(doc)
	applied = {}
	for f in declared:
		if f["fieldname"] not in filters and f.get("default") not in (None, ""):
			filters[f["fieldname"]] = f["default"]
			applied[f["fieldname"]] = f["default"]
	missing = [f["fieldname"] for f in declared if f["reqd"] and filters.get(f["fieldname"]) in (None, "", [])]
	if missing:
		return {
			"status": "need_input",
			"report": doc.name,
			"missing_filters": [f for f in declared if f["fieldname"] in missing],
			"message": "Ask the user for: " + ", ".join(missing),
		}
	js_filters = [{k: f[k] for k in ("fieldname", "fieldtype", "options")} for f in declared if isinstance(f.get("options"), str)]
	import inspect

	extra = {"js_filters": js_filters} if "js_filters" in inspect.signature(_run).parameters else {}  # Frappe 16 only
	data = _run(report_name=doc.name, filters=filters, are_default_filters=False, **extra)
	if data.get("prepared_report") and not data.get("result"):
		return _queue_prepared(doc, filters)
	cols = [_column(c) for c in data.get("columns") or []]
	result = list(data.get("result") or [])
	total_row = None
	if data.get("add_total_row") and result:
		total_row = _row(result[-1], cols)
		result = result[:-1]
	shaped = [_row(r, cols) for r in result[:limit]]
	out = {
		"report": doc.name,
		"report_type": doc.report_type,
		"columns": cols,
		"rows": shaped,
		"returned_count": len(shaped),
		"total_rows": len(result),
		"truncated": len(result) > limit,
		"filters_used": filters,
		"defaults_applied": applied,
	}
	if total_row:
		out["total_row"] = total_row
	if data.get("report_summary"):
		out["summary"] = [
			{"label": strip_html(str(s.get("label") or "")), "value": s.get("value")}
			for s in data["report_summary"]
			if isinstance(s, dict)
		]
	if data.get("message"):
		out["message"] = strip_html(str(data["message"]))[:500]
	return out


def _queue_prepared(doc, filters: dict) -> dict:
	"""A heavy report runs as a background job, as in Desk. The next call with the same filters reads its result."""
	from frappe.core.doctype.prepared_report.prepared_report import get_reports_in_queued_state, make_prepared_report

	queued = get_reports_in_queued_state(doc.name, filters)
	name = queued[0].get("name") if queued else make_prepared_report(doc.name, filters)["name"]
	return {
		"status": "preparing",
		"report": doc.name,
		"prepared_report": name,
		"message": "This report runs in the background. Call run_report again with the same filters in a minute.",
		"filters_used": filters,
	}


def _column(c) -> dict:
	if isinstance(c, str):  # "Label:Fieldtype/Options:Width"
		parts = c.split(":")
		fieldtype = (parts[1].split("/")[0] if len(parts) > 1 and parts[1] else "Data") or "Data"
		return {"fieldname": frappe.scrub(parts[0]), "label": parts[0], "fieldtype": fieldtype}
	# Frappe 15's Report Builder hands back DocField objects, Frappe 16 plain dicts.
	c = frappe._dict(c.as_dict() if hasattr(c, "as_dict") else c)
	return {"fieldname": c.fieldname or frappe.scrub(c.label or ""), "label": strip_html(str(c.label or c.fieldname or "")), "fieldtype": c.fieldtype or "Data"}


def _cell(value):
	if isinstance(value, str):
		value = strip_html(value).strip()
		return value[:CELL_CHARS]
	if isinstance(value, int | float) or value is None:
		return value
	return str(value)


def _row(row, cols: list[dict]) -> dict:
	if isinstance(row, dict):
		keep = {c["fieldname"] for c in cols} | {"indent"}
		return {k: _cell(v) for k, v in row.items() if k in keep}
	return {cols[i]["fieldname"] if i < len(cols) else f"col_{i}": _cell(v) for i, v in enumerate(row)}
