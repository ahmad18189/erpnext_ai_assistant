"""Chat completions — called last in run_chat.

Two places a model can come from (ERP AI Settings → Frappe Flow → Panel Model Source):

- The app's own OpenAI-compatible key: ERP AI Settings → API Key (Password field), or site_config
  `erp_ai_openai_api_key` / env OPENAI_API_KEY. Never commit keys to git.
- A model connected in Frappe Flow (Frappe ≥ 16.60), through `services.flow`.

`model_route` picks one. Quota, turn deadline and the audit row apply to both.
"""

from __future__ import annotations

import json
import re
import os
import urllib.error
import urllib.request
from datetime import date

import frappe

DEFAULT_OPENAI_BASE = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"

LIMIT_AR = "بلغت حد الاستدعاءات اليومي. حاول مرة أخرى غداً."
LIMIT_EN = "You reached today's call limit. Try again tomorrow."
DEADLINE_AR = "انتهى وقت هذا الدور قبل استدعاء النموذج."
DEADLINE_EN = "This turn ran out of time before another model call."


SOURCE_AUTO = "Automatic"
SOURCE_OWN = "Own API key"
SOURCE_FLOW = "Frappe Flow"


class CallLimitExceeded(Exception):
	"""Raised when the per-user daily provider call cap is hit."""

	def __init__(self, lang: str = "en"):
		self.lang = lang
		super().__init__(LIMIT_AR if lang == "ar" else LIMIT_EN)


class TurnDeadlineExceeded(Exception):
	"""Raised when the turn deadline is past before another provider call."""

	def __init__(self, lang: str = "en"):
		self.lang = lang
		super().__init__(DEADLINE_AR if lang == "ar" else DEADLINE_EN)


def get_openai_api_key(settings=None) -> str | None:
	settings = settings or frappe.get_single("ERP AI Settings")
	api_key = None
	if settings.api_key:
		try:
			api_key = settings.get_password("api_key")
		except Exception:
			api_key = None
	return (
		api_key
		or frappe.conf.get("erp_ai_openai_api_key")
		or os.environ.get("ERP_AI_API_KEY")
		or os.environ.get("OPENAI_API_KEY")
	)


def model_route(settings=None) -> dict | None:
	"""Where the panel's model calls go, or None when no model is set up.

	{"source": "own", "api_key", "base", "model"} or {"source": "flow", "model": <Flow Model name>}.
	Automatic: the app's own key when one is set, else Frappe Flow. Frappe Flow: Flow first, and the
	own key keeps the panel working while Flow has no model. Own API key: never Flow.
	"""
	settings = settings or frappe.get_single("ERP AI Settings")
	source = (settings.get("model_source") or SOURCE_AUTO).strip()

	def own():
		api_key = get_openai_api_key(settings)
		if not api_key:
			return None
		return {
			"source": "own",
			"api_key": api_key,
			"base": (settings.get("provider_base_url") or DEFAULT_OPENAI_BASE).rstrip("/"),
			"model": settings.get("model") or DEFAULT_MODEL,
		}

	def flow():
		from erpnext_ai_assistant.services import flow as flow_bridge

		name = flow_bridge.pick_model(settings)
		return {"source": "flow", "model": name} if name else None

	if source == SOURCE_OWN:
		return own()
	if source == SOURCE_FLOW:
		return flow() or own()
	return own() or flow()


def has_model(settings=None) -> bool:
	return bool(model_route(settings))


def complete(
	system: str,
	user: str,
	tool_context: str = "",
	history: list[dict] | None = None,
	chat_summary: str = "",
	images: list[dict] | None = None,
) -> str:
	"""Run chat completion with optional multi-turn history + rolling summary."""
	from erpnext_ai_assistant.services.conversation import build_messages

	settings = frappe.get_single("ERP AI Settings")
	if not settings.enabled:
		return _fallback(user, tool_context)
	if not model_route(settings):
		return _fallback(user, tool_context)

	messages = build_messages(
		system=system,
		tool_context=tool_context,
		history=history or [],
		user_message=user,
		chat_summary=chat_summary or "",
		images=images or [],
	)

	try:
		message = chat_message(messages, tools=None, settings=settings)
		return message.get("content") or ""
	except CallLimitExceeded as exc:
		return str(exc)
	except TurnDeadlineExceeded as exc:
		return str(exc)
	except Exception:
		frappe.log_error(title="ERP AI LLM call failed")
		return _fallback(user, tool_context)


def chat_message(
	messages: list[dict],
	tools: list | None = None,
	settings=None,
	api_key: str | None = None,
	base: str | None = None,
	model: str | None = None,
	chat_id: str | None = None,
	lang: str = "en",
) -> dict:
	"""One chat completion. Returns the assistant message, including tool_calls when tools are set."""
	settings = settings or frappe.get_single("ERP AI Settings")
	route = None
	if not api_key:
		route = model_route(settings)
		if not route:
			raise frappe.ValidationError("No model key")

	_check_turn_deadline(lang)
	_consume_call_quota(settings, lang)

	if route and route["source"] == "flow":
		return _flow_message(route["model"], messages, tools, settings, chat_id)

	api_key = api_key or route["api_key"]
	base = (base or settings.provider_base_url or DEFAULT_OPENAI_BASE).rstrip("/")
	model = model or settings.model or DEFAULT_MODEL

	payload = {
		"model": model,
		"temperature": float(settings.temperature or 0.2),
		"max_tokens": int(settings.max_tokens or 2048),
		"messages": messages,
	}
	if tools:
		payload["tools"] = tools
		payload["tool_choice"] = "auto"
	body = json.dumps(payload).encode()
	_audit_provider_call(messages, tools, len(body), chat_id)
	req = urllib.request.Request(
		f"{base}/chat/completions",
		data=body,
		headers={
			"Content-Type": "application/json",
			"Authorization": f"Bearer {api_key}",
		},
		method="POST",
	)
	try:
		with urllib.request.urlopen(req, timeout=60) as resp:
			data = json.loads(resp.read().decode())
	except urllib.error.HTTPError as exc:
		if exc.code in ALERT_CODES:
			alert_admins(exc.code)
		raise
	return data["choices"][0]["message"]


def _flow_message(model_name: str, messages: list[dict], tools: list | None, settings, chat_id: str | None) -> dict:
	"""The same call through a model connected in Frappe Flow."""
	from erpnext_ai_assistant.services import flow as flow_bridge

	_audit_provider_call(messages, tools, len(json.dumps(messages, default=str).encode()), chat_id)
	try:
		return flow_bridge.completion(
			model_name,
			messages,
			tools=tools,
			temperature=float(settings.temperature or 0.2),
			max_tokens=int(settings.max_tokens or 2048),
		)
	except Exception as exc:
		code = getattr(exc, "status_code", None)
		if code in ALERT_CODES:
			alert_admins(code)
		raise


# 401/403: the key is wrong or revoked. 404: the model name is wrong. 429: out of credit or rate-limited.
ALERT_CODES = (401, 403, 404, 429)
ALERT_TEXT = {
	401: "The model provider rejected the API key (HTTP 401). Every assistant answer fails until the key is replaced.",
	403: "The model provider refused the API key (HTTP 403). Check the key's project and permissions.",
	404: "The model provider does not know the model name (HTTP 404). Check Model and Provider Base URL.",
	429: "The model provider is rate-limiting or out of credit (HTTP 429). Check the account's billing and limits.",
}


def alert_admins(code: int):
	"""Tell System Managers (and the notify roles) once a day per error code. Never raises."""
	try:
		key = f"erp_ai_key_alert:{code}:{date.today().isoformat()}"
		if frappe.cache.get_value(key, expires=True):
			return
		frappe.cache.set_value(key, 1, expires_in_sec=60 * 60 * 26)
		settings = frappe.get_single("ERP AI Settings")
		roles = {"System Manager"} | {r.role for r in (settings.get("notify_roles") or []) if r.role}
		users = set(
			frappe.get_all("Has Role", filters={"role": ("in", list(roles)), "parenttype": "User"}, pluck="parent")
		) - {"Guest", "Administrator"}
		users = [u for u in users if frappe.db.get_value("User", u, "enabled")]
		subject = f"[ERP AI] Model call failed: HTTP {code}"
		text = ALERT_TEXT.get(code, f"The model provider returned HTTP {code}.") + " Open ERP AI Settings and press Test model key."
		for user in users[:20]:
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"subject": subject,
					"email_content": text,
					"for_user": user,
					"type": "Alert",
					"document_type": "ERP AI Settings",
					"document_name": "ERP AI Settings",
				}
			).insert(ignore_permissions=True)
		frappe.log_error(title=subject, message=text)
	except Exception:
		pass


def check_key(settings=None) -> dict:
	"""One tiny request to the provider. Used by the Test model key button. No quota, no audit row."""
	settings = settings or frappe.get_single("ERP AI Settings")
	route = model_route(settings)
	if not route:
		return {"ok": False, "status": None, "message": "No API key is set, and Frappe Flow has no connected model."}
	if route["source"] == "flow":
		return _check_flow_model(route["model"])
	api_key, base, model = route["api_key"], route["base"], route["model"]
	body = json.dumps({"model": model, "max_tokens": 1, "messages": [{"role": "user", "content": "ping"}]}).encode()
	req = urllib.request.Request(
		f"{base}/chat/completions",
		data=body,
		headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
		method="POST",
	)
	try:
		with urllib.request.urlopen(req, timeout=20) as resp:
			return {"ok": True, "status": resp.status, "message": f"The key works with {model}."}
	except urllib.error.HTTPError as exc:
		return {"ok": False, "status": exc.code, "message": ALERT_TEXT.get(exc.code, f"The provider returned HTTP {exc.code}.")}
	except Exception as exc:
		return {"ok": False, "status": None, "message": f"Could not reach {base}: {type(exc).__name__}"}


def _check_flow_model(model_name: str) -> dict:
	from erpnext_ai_assistant.services import flow as flow_bridge

	try:
		flow_bridge.completion(model_name, [{"role": "user", "content": "ping"}], max_tokens=16, timeout=20)
		return {"ok": True, "status": 200, "message": f"Frappe Flow's model {model_name} works."}
	except Exception as exc:
		code = getattr(exc, "status_code", None)
		# The provider's own words (no key in them), so "out of credit" is not hidden behind an error class name.
		detail = " ".join(str(exc).split())[:300]
		text = ALERT_TEXT.get(code) if code in ALERT_CODES else f"Frappe Flow's model {model_name} failed: {type(exc).__name__}. {detail}"
		return {"ok": False, "status": code, "message": text}


def begin_turn_deadline(settings=None):
	"""Mark when this turn started so later rounds can stop at the deadline."""
	settings = settings or frappe.get_single("ERP AI Settings")
	import time

	frappe.flags.erp_ai_turn_started = time.time()
	frappe.flags.erp_ai_turn_deadline = _stored_int(settings, "turn_deadline_seconds", 90)


def _check_turn_deadline(lang: str):
	import time

	started = getattr(frappe.flags, "erp_ai_turn_started", None)
	deadline = getattr(frappe.flags, "erp_ai_turn_deadline", None)
	if started is None or deadline is None:
		return
	if time.time() - float(started) > float(deadline):
		raise TurnDeadlineExceeded(lang)


def _stored_int(settings, field: str, default: int) -> int:
	"""None or blank uses the default. A saved 0 stays 0."""
	value = getattr(settings, field, None)
	if value is None or value == "":
		return default
	return int(value)


def _consume_call_quota(settings, lang: str):
	user = frappe.session.user or "Guest"
	cap = _stored_int(settings, "max_calls_per_user_day", 100)
	key = f"erp_ai_calls:{user}:{date.today().isoformat()}"
	# expires=True: on Frappe 15 a plain read is remembered for the rest of the request, so the second
	# model call of a turn would still read the old count.
	used = int(frappe.cache().get_value(key, expires=True) or 0)
	if used >= cap:
		raise CallLimitExceeded(lang)
	frappe.cache().set_value(key, used + 1, expires_in_sec=60 * 60 * 36)


def _audit_provider_call(messages: list[dict], tools: list | None, byte_size: int, chat_id: str | None):
	"""One audit row per provider call. DocTypes and field names only — no key, bytes, or raw messages."""
	try:
		doctypes, fields, images = _summarize_payload(messages, tools)
		from erpnext_ai_assistant.services.naming import as_title

		frappe.get_doc(
			{
				"doctype": "ERP AI Audit Log",
				"title": as_title("ERP AI Audit Log", "provider_call"),
				"event_type": "provider_call",
				"user": frappe.session.user,
				"chat": chat_id,
				"payload_json": json.dumps(
					{
						"doctypes": sorted(doctypes),
						"fields": sorted(fields)[:80],
						"image_count": images,
						"request_bytes": byte_size,
					},
					ensure_ascii=False,
				),
			}
		).insert(ignore_permissions=True)
	except Exception:
		pass


def _summarize_payload(messages: list[dict], tools: list | None) -> tuple[set, set, int]:
	doctypes: set[str] = set()
	fields: set[str] = set()
	images = 0
	for msg in messages or []:
		content = msg.get("content")
		if isinstance(content, list):
			for part in content:
				if isinstance(part, dict) and part.get("type") == "image_url":
					images += 1
		if msg.get("role") == "tool":
			try:
				body = json.loads(msg.get("content") or "{}")
			except Exception:
				body = {}
			if isinstance(body, dict):
				if body.get("doctype"):
					doctypes.add(str(body["doctype"]))
				for row in body.get("rows") or []:
					if isinstance(row, dict):
						fields.update(str(k) for k in row.keys())
				for hit in body.get("hits") or []:
					if isinstance(hit, dict) and hit.get("fieldname"):
						fields.add(str(hit["fieldname"]))
					if isinstance(hit, dict) and hit.get("doctype"):
						doctypes.add(str(hit["doctype"]))
		for call in msg.get("tool_calls") or []:
			fn = (call.get("function") or {}) if isinstance(call, dict) else {}
			try:
				args = json.loads(fn.get("arguments") or "{}")
			except Exception:
				args = {}
			if isinstance(args, dict):
				if args.get("doctype"):
					doctypes.add(str(args["doctype"]))
				for key in (args.get("filters") or {}) if isinstance(args.get("filters"), dict) else {}:
					fields.add(str(key))
				for fname in args.get("fields") or []:
					fields.add(str(fname))
	return doctypes, fields, images


def _fallback(user: str, tool_context: str) -> str:
	"""The model is off, has no key, or failed. Say so plainly; never paste internal context into the answer."""
	if re.search(r"[\u0600-\u06FF]", user or ""):
		return "تعذّر الوصول إلى نموذج الذكاء الاصطناعي الآن، فلم أستطع إكمال الإجابة. أبلغ مدير النظام ليتحقق من مفتاح النموذج في إعدادات المساعد."
	return "The AI model is not reachable right now, so I could not finish the answer. Ask your administrator to check the model key in ERP AI Settings."