"""Talking to the AI model (the "LLM", large language model).

This is the only file that knows which AI company we use. The rest of the back end
just calls  complete(system, messages)  and gets the reply text back:
- system:   our instructions to the AI (the rules it must follow)
- messages: the conversation, e.g. [{"role": "user", "content": "..."}]

Which AI is used is set in .env:
    LLM_PROVIDER=openai     works with OpenAI, and with any service that copies OpenAI's API.
                            We use Google Gemini this way (free): OPENAI_API_KEY = the Gemini key,
                            OPENAI_BASE_URL = Gemini's address, LLM_MODEL = gemini-3.5-flash-lite
    LLM_PROVIDER=anthropic  Anthropic's Claude (ANTHROPIC_API_KEY)
No key at all: make_llm() returns None and the website uses the crop rules instead (fallback.py).

Short answers ("Get advice" page) use  complete(..., max_tokens=1200, light=True):
the model thinks less and writes less, so each question costs fewer tokens.
"""
import logging
from typing import Protocol

log = logging.getLogger("backend.ai")

MAX_TOKENS = 4000      # room for the model's reasoning + the short JSON answer
OPENAI_ADDRESS = "https://api.openai.com/v1"     # used when OPENAI_BASE_URL is not set
DEFAULT_MODELS = {"openai": "gpt-5.4-mini", "anthropic": "claude-sonnet-5-5"}


class AgentRejected(Exception):
    """The AI answered, but we can't use the answer (refused, cut off, empty or wrong). We retry once."""


class LLMUnavailable(Exception):
    """We couldn't reach the AI (too slow, no internet, wrong key...). We use the crop rules instead."""


class LLMClient(Protocol):
    name: str

    def complete(self, system: str, messages: list[dict], max_tokens: int = MAX_TOKENS,
                 light: bool = False) -> str: ...


class OpenAIChat:
    """OpenAI's chat API (also used for Gemini). JSON mode: the reply is always one JSON object."""

    def __init__(self, api_key: str, model: str, timeout_s: float, client=None, base_url: str | None = None):
        import openai
        self._openai = openai
        # max_retries=0: one call never takes longer than the timeout (we retry once ourselves)
        self.client = client or openai.OpenAI(api_key=api_key, base_url=base_url or OPENAI_ADDRESS,
                                              timeout=timeout_s, max_retries=0)
        self.model = model
        self.name = f"openai:{model}"

    def complete(self, system: str, messages: list[dict], max_tokens: int = MAX_TOKENS,
                 light: bool = False) -> str:
        extra = {"reasoning_effort": "low"} if light else {}   # less thinking = fewer tokens
        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system}, *messages],
                response_format={"type": "json_object"},
                max_completion_tokens=max_tokens,
                **extra,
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

    def complete(self, system: str, messages: list[dict], max_tokens: int = MAX_TOKENS,
                 light: bool = False) -> str:
        kwargs = dict(model=self.model, max_tokens=max_tokens, system=system, messages=messages,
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
             timeout_s: float, base_url: str | None = None) -> LLMClient | None:
    """The AI chosen in .env, ready to use, or None when there is no key (then the crop rules are used)."""
    provider = (provider or "openai").lower()
    if provider not in DEFAULT_MODELS:
        raise ValueError(f"LLM_PROVIDER must be one of {sorted(DEFAULT_MODELS)}, not '{provider}'")
    model = model or DEFAULT_MODELS[provider]
    key = openai_key if provider == "openai" else anthropic_key
    if not key:
        log.warning("No API key for LLM provider '%s': recommendations use the rule-based fallback", provider)
        return None
    log.info("LLM provider: %s (%s)", provider, model)
    if provider == "openai":
        return OpenAIChat(key, model, timeout_s, base_url=base_url)
    return AnthropicChat(key, model, timeout_s)
