"""ConversationAgent — the Claude tool-use loop.

Loop: buyer message -> Claude (may emit tool calls) -> run tools -> feed results
back -> repeat -> final Hebrew reply. The static system prompt (persona + playbook)
is marked for prompt caching to keep repeated turns cheap.
"""

from __future__ import annotations

from cars_agent import config
from cars_agent.agent.prompts import SYSTEM_PROMPT
from cars_agent.agent.tools import ToolKit
from cars_agent.messaging import MessageDrafter
from cars_agent.sources.base import ListingSource
from cars_agent.vetting import VettingEngine

MAX_TOOL_ROUNDS = 6


class ConversationAgent:
    def __init__(
        self,
        source: ListingSource,
        engine: VettingEngine | None = None,
        drafter: MessageDrafter | None = None,
        api_key: str | None = None,
        model: str | None = None,
    ):
        self.toolkit = ToolKit(source, engine, drafter)
        self.api_key = api_key or config.ANTHROPIC_API_KEY
        self.model = model or config.AGENT_MODEL
        self._client = None

    def is_available(self) -> bool:
        return bool(self.api_key)

    def _get_client(self):
        if self._client is None:
            from anthropic import Anthropic

            self._client = Anthropic(api_key=self.api_key)
        return self._client

    def reply(self, messages: list[dict]) -> str:
        """Run the tool-use loop over a chat history and return the final text reply.

        `messages` is the running [{role, content}] history from the UI.
        """
        if not self.is_available():
            raise RuntimeError("ANTHROPIC_API_KEY is not set")

        client = self._get_client()
        system = [
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ]
        convo = [{"role": m["role"], "content": m["content"]} for m in messages]

        for _ in range(MAX_TOOL_ROUNDS):
            resp = client.messages.create(
                model=self.model,
                max_tokens=config.AGENT_MAX_TOKENS,
                system=system,
                tools=self.toolkit.schemas,
                messages=convo,
            )
            if resp.stop_reason != "tool_use":
                return self._text_of(resp)

            convo.append({"role": "assistant", "content": resp.content})
            tool_results = []
            for block in resp.content:
                if getattr(block, "type", None) == "tool_use":
                    output = self.toolkit.dispatch(block.name, block.input or {})
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": output,
                        }
                    )
            convo.append({"role": "user", "content": tool_results})

        # Tool budget exhausted — ask the model for a final answer with no more tools.
        resp = client.messages.create(
            model=self.model,
            max_tokens=config.AGENT_MAX_TOKENS,
            system=system,
            messages=convo,
        )
        return self._text_of(resp)

    @staticmethod
    def _text_of(resp) -> str:
        parts = [b.text for b in resp.content if getattr(b, "type", None) == "text"]
        return "\n".join(parts).strip() or "לא הצלחתי לנסח תשובה. נסה שוב."
