"""LLM providers for the recommendation agent.

Every provider has the same small interface, so the agent (guardrails, retry,
fallback) does not depend on which company's model is used:

    complete(system: str, messages: list[dict]) -> str     # the reply text

Choose the provider in .env with LLM_PROVIDER:
    openai     (default)  needs OPENAI_API_KEY,    model in LLM_MODEL (default gpt-5.4-mini)
    anthropic             needs ANTHROPIC_API_KEY, model in LLM_MODEL (default claude-sonnet-5-5)
"""
import logging
from typing import Protocol

log = logging.getLogger("backend.llm")

MAX_TOKENS = 4000      # room for the model's reasoning + the short JSON answer
DEFAULT_MODELS = {"openai": "gpt-5.4-mini", "anthropic": "claude-sonnet-5-5"}


class AgentRejected(Exception):
    """The reply cannot be used (refused, cut off, empty or invalid). The agent retries once."""


class LLMUnavailable(Exception):
    """The provider could not be reached (timeout, network, API error). The agent uses the fallback."""


class LLMClient(Protocol):
    name: str

    def complete(self, system: str, messages: list[dict]) -> str: ...


# ------------------------------------------------------------------ OpenAI
class OpenAIChat:
    """OpenAI Chat Completions, in JSON mode (the reply is always one JSON object)."""

    def __init__(self, api_key: str, model: str, timeout_s: float, client=None):
        import openai
        self._openai = openai
        # max_retries=0 so one call never exceeds the timeout; the agent retries once itself.
        self.client = client or openai.OpenAI(api_key=api_key, timeout=timeout_s, max_retries=0)
        self.model = model
        self.name = f"openai:{model}"

    def complete(self, system: str, messages: list[dict]) -> str:
        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system}, *messages],
                response_format={"type": "json_object"},
                max_completion_tokens=MAX_TOKENS,
            )
        except (self._openai.APITimeoutError, self._openai.APIConnectionError) as err:
            raise LLMUnavailable(type(err).__name__) from err
        except self._openai.APIStatusError as err:
            raise LLMUnavailable(f"OpenAI API error {err.status_code}") from err
        choice = resp.choices[0]
        if getattr(choice.message, "refusal", None):
            raise AgentRejected("The model declined to answer.")
        if choice.finish_reason == "length":
            raise AgentRejected("The reply was cut off (length).")
        text = choice.message.content or ""
        if not text.strip():
            raise AgentRejected("Empty reply.")
        return text


# ------------------------------------------------------------------ Anthropic (optional)
class AnthropicChat:
    """Anthropic Messages API (the provider named in the original specification)."""

    FALLBACK_MODELS = {"claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}
    FALLBACK_BETA = "server-side-fallback-2026-07-01"

    def __init__(self, api_key: str, model: str, timeout_s: float, client=None):
        import anthropic
        self._anthropic = anthropic
        self.client = client or anthropic.Anthropic(api_key=api_key, timeout=timeout_s, max_retries=0)
        self.model = model
        self.name = f"anthropic:{model}"

    def complete(self, system: str, messages: list[dict]) -> str:
        kwargs = dict(model=self.model, max_tokens=MAX_TOKENS, system=system, messages=messages,
                      output_config={"effort": "low"})
        try:
            if self.model in self.FALLBACK_MODELS:      # a declined request is answered by another model
                resp = self.client.beta.messages.create(betas=[self.FALLBACK_BETA], fallbacks="default", **kwargs)
            else:
                resp = self.client.messages.create(**kwargs)
        except (self._anthropic.APITimeoutError, self._anthropic.APIConnectionError) as err:
            raise LLMUnavailable(type(err).__name__) from err
        except self._anthropic.APIStatusError as err:
            raise LLMUnavailable(f"Anthropic API error {err.status_code}") from err
        if resp.stop_reason == "refusal":
            raise AgentRejected("The model declined to answer.")
        if resp.stop_reason == "max_tokens":
            raise AgentRejected("The reply was cut off (max_tokens).")
        text = "".join(b.text for b in resp.content if b.type == "text")
        if not text.strip():
            raise AgentRejected("Empty reply.")
        return text


def make_llm(provider: str, model: str | None, openai_key: str | None, anthropic_key: str | None,
             timeout_s: float) -> LLMClient | None:
    """The configured provider, or None when its API key is missing (-> offline fallback)."""
    provider = (provider or "openai").lower()
    if provider not in DEFAULT_MODELS:
        raise ValueError(f"LLM_PROVIDER must be one of {sorted(DEFAULT_MODELS)}, not '{provider}'")
    model = model or DEFAULT_MODELS[provider]
    key = openai_key if provider == "openai" else anthropic_key
    if not key:
        log.warning("No API key for LLM provider '%s': recommendations use the rule-based fallback", provider)
        return None
    cls = OpenAIChat if provider == "openai" else AnthropicChat
    log.info("LLM provider: %s (%s)", provider, model)
    return cls(key, model, timeout_s)
