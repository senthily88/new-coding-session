"""
Base Agent — creates the right LangChain ChatModel for any provider/endpoint.

Supports: openai, anthropic, or any OpenAI-compatible endpoint.
Each agent subclass calls self.llm.invoke() with messages.
"""
from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.language_models import BaseChatModel

from ..utils.logger import get_logger


def create_llm(agent_cfg: dict) -> BaseChatModel:
    """
    Factory — build the right ChatModel from provider config.

    agent_cfg keys: provider, model, base_url, api_key, temperature, max_tokens
    """
    provider = agent_cfg["provider"].lower()

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=agent_cfg["model"],
            anthropic_api_key=agent_cfg["api_key"],
            temperature=agent_cfg["temperature"],
            max_tokens=agent_cfg["max_tokens"],
            anthropic_api_url=agent_cfg.get("base_url", None),
        )
    else:
        # Default: OpenAI-compatible (works with OpenAI, Azure, local, vLLM, etc.)
        from langchain_openai import ChatOpenAI

        kwargs: dict[str, Any] = {
            "model": agent_cfg["model"],
            "api_key": agent_cfg["api_key"],
            "temperature": agent_cfg["temperature"],
            "max_tokens": agent_cfg["max_tokens"],
        }
        base_url = agent_cfg.get("base_url")
        if base_url and "openai.com" not in base_url:
            kwargs["base_url"] = base_url

        return ChatOpenAI(**kwargs)


class BaseAgent:
    """
    Base class all agents inherit from.
    Provides: self.llm, self.log, call_llm(), parse_json()
    """

    def __init__(self, name: str, agent_cfg: dict):
        self.name = name
        self.log = get_logger(name)
        self.agent_cfg = agent_cfg
        self.llm = create_llm(agent_cfg)

    def call_llm(self, system_prompt: str, user_prompt: str) -> str:
        """Send system + user prompt → return response text."""
        self.log.debug(f"Calling LLM ({self.agent_cfg['model']}) prompt={len(user_prompt)} chars")
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
        response = self.llm.invoke(messages)
        text = response.content if hasattr(response, "content") else str(response)
        self.log.debug(f"LLM response: {len(text)} chars")
        return text

    @staticmethod
    def parse_json(text: str) -> dict | list | None:
        """Extract JSON from LLM output (handles ```json fences)."""
        cleaned = text.strip()
        fence = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", cleaned)
        if fence:
            cleaned = fence.group(1).strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            return None
