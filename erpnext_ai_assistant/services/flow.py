"""Bridge to Frappe Flow, the AI harness built into Frappe from v16.60.

Optional in both directions, and every function here is safe on a site without Flow:

- The panel can use a model that is already connected in Flow (Settings → Models there), so a site
  needs no second API key. `provider.model_route` decides between the app's own key and Flow.
- Flow can use this app's tools and agent (see `erpnext_ai_assistant.flow_tools`).

Flow's own modules are imported inside the functions, never at module load.
"""

from __future__ import annotations

import importlib
from typing import Any

import frappe

AGENT_NAME = "erpnext_ai_assistant/ERP Assistant"  # Flow shows the part after the slash


def available() -> bool:
	"""Frappe ships Flow and its DocTypes are on this site."""
	try:
		importlib.import_module("frappe.flow")
	except Exception:
		return False
	try:
		return bool(frappe.db.exists("DocType", "Flow Model"))
	except Exception:
		return False


def ready() -> bool:
	"""Flow has a connected chat model."""
	if not available():
		return False
	try:
		return bool(importlib.import_module("frappe.flow").is_enabled())
	except Exception:
		return False


def chat_models() -> list[str]:
	"""Enabled Flow chat models, oldest first."""
	if not available():
		return []
	try:
		return frappe.get_all(
			"Flow Model", filters={"enabled": 1, "embedding": 0}, pluck="name", order_by="creation asc"
		)
	except Exception:
		return []


def pick_model(settings=None) -> str | None:
	"""The Flow Model the panel uses: the one named in ERP AI Settings, else the first enabled one."""
	if not ready():
		return None
	models = chat_models()
	if not models:
		return None
	settings = settings or frappe.get_single("ERP AI Settings")
	wanted = (settings.get("flow_model") or "").strip()
	return wanted if wanted in models else models[0]


def completion(
	model_name: str,
	messages: list[dict],
	tools: list | None = None,
	temperature: float = 0.2,
	max_tokens: int = 2048,
	timeout: int = 60,
) -> dict:
	"""One chat completion through a Flow Model. Returns the assistant message in OpenAI's shape.

	The System Manager picked this model for the assistant in ERP AI Settings, so the panel's users
	do not need the Flow User role: the model's key is read without a per-user permission check.
	Extra Params saved on the Flow Model win over the temperature and max tokens given here.
	"""
	import litellm
	from frappe.flow.lib.model import litellm_route, model_config

	config = model_config(model_name, check_permission=False)
	model, base = litellm_route(config["model"], config.get("api_base"))
	kwargs: dict[str, Any] = {
		"temperature": temperature,
		"max_tokens": max_tokens,
		**(config.get("model_params") or {}),
		"model": model,
		"api_key": config.get("api_key"),
		"messages": messages,
		"timeout": timeout,
		"drop_params": True,  # a model that takes no temperature still answers
	}
	if base:
		kwargs["api_base"] = base
	if tools:
		kwargs["tools"] = tools
		kwargs["tool_choice"] = "auto"
	response = litellm.completion(**kwargs)
	return as_openai_message(response.choices[0].message)


def as_openai_message(message: Any) -> dict:
	"""A LiteLLM message as the plain dict the tool loop expects."""
	if hasattr(message, "model_dump"):
		data = message.model_dump()
	elif isinstance(message, dict):
		data = dict(message)
	else:
		data = {"content": getattr(message, "content", None), "tool_calls": getattr(message, "tool_calls", None)}
	out: dict[str, Any] = {"role": "assistant", "content": data.get("content")}
	calls = []
	for call in data.get("tool_calls") or []:
		fn = call.get("function") or {}
		calls.append(
			{
				"id": call.get("id"),
				"type": "function",
				"function": {"name": fn.get("name"), "arguments": fn.get("arguments") or "{}"},
			}
		)
	if calls:
		out["tool_calls"] = calls
	return out


def status(settings=None) -> dict:
	"""What the Check Frappe Flow button shows."""
	from erpnext_ai_assistant.services.llm import provider

	settings = settings or frappe.get_single("ERP AI Settings")
	route = provider.model_route(settings)
	is_available = available()
	return {
		"available": is_available,
		"ready": ready(),
		"models": chat_models(),
		"panel_source": (route or {}).get("source"),
		"panel_model": (route or {}).get("model"),
		"agent": AGENT_NAME if is_available and frappe.db.exists("Flow Agent", AGENT_NAME) else None,
		"tools_offered": bool(tools_enabled(settings)),
	}


def tools_enabled(settings=None) -> bool:
	"""ERP AI Settings → Frappe Flow → Offer the Assistant in Frappe Flow. Unset counts as on."""
	settings = settings or frappe.get_cached_doc("ERP AI Settings")
	value = settings.get("flow_tools_enabled")
	return True if value is None else bool(frappe.utils.cint(value))


def set_agent_enabled(enabled: bool) -> None:
	"""Turn the assistant's Flow Agent on or off with the setting. Never raises."""
	try:
		if available() and frappe.db.exists("Flow Agent", AGENT_NAME):
			doc = frappe.get_doc("Flow Agent", AGENT_NAME)
			if bool(doc.enabled) != bool(enabled):
				doc.enabled = 1 if enabled else 0
				doc.save(ignore_permissions=True)
	except Exception:
		frappe.log_error(title="ERP AI Flow agent toggle")
