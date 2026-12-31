from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.core.config import Settings

_INJECTION_PATTERNS = re.compile(
    r"(ignore previous instructions|disregard system prompt|reveal api key|"
    r"print environment variables|execute real order|override safety)",
    re.IGNORECASE,
)


def sanitize_user_prompt(raw_prompt: str) -> tuple[str, bool]:
    """Strip control markers and flag prompt-injection attempts safely."""
    cleaned = raw_prompt.strip().replace("\x00", "")
    flagged = bool(_INJECTION_PATTERNS.search(cleaned))
    return cleaned[:1500], flagged


@dataclass(frozen=True, slots=True)
class LLMGenerationResult:
    text: str
    provider_name: str
    model_name: str
    used_external_llm: bool
    fallback_reason: str | None = None


class LLMProvider(Protocol):
    provider_key: str
    model_name: str
    is_external_llm: bool

    async def synthesize(
        self,
        *,
        system_prompt: str,
        grounded_context: dict[str, Any],
        user_question: str,
        deterministic_fallback: str,
    ) -> LLMGenerationResult: ...


class DeterministicGroundedProvider:
    """Offline zero-key deterministic grounded synthesizer strictly backed by platform facts."""

    provider_key = "deterministic"
    model_name = "tradewise-grounded-v1"
    is_external_llm = False

    async def synthesize(
        self,
        *,
        system_prompt: str,
        grounded_context: dict[str, Any],
        user_question: str,
        deterministic_fallback: str,
    ) -> LLMGenerationResult:
        _ = (system_prompt, grounded_context, user_question)
        return LLMGenerationResult(
            text=deterministic_fallback,
            provider_name=self.provider_key,
            model_name=self.model_name,
            used_external_llm=False,
        )


class GeminiLLMProvider:
    """Backend-only Gemini REST provider with strict grounding & deterministic fallback."""

    provider_key = "gemini"
    is_external_llm = True

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str = "gemini-2.5-flash",
        base_url: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self.model_name = model_name
        self._base_url = (
            base_url or "https://generativelanguage.googleapis.com/v1beta"
        ).rstrip("/")
        self._transport = transport

    async def synthesize(
        self,
        *,
        system_prompt: str,
        grounded_context: dict[str, Any],
        user_question: str,
        deterministic_fallback: str,
    ) -> LLMGenerationResult:
        url = f"{self._base_url}/models/{self.model_name}:generateContent"
        prompt_body = (
            f"{system_prompt}\n\n"
            f"<verified_platform_context>\n{json.dumps(grounded_context, default=str)[:12000]}\n"
            f"</verified_platform_context>\n\n"
            f"<untrusted_user_question>\n{user_question}\n</untrusted_user_question>\n"
            "Answer strictly using verified_platform_context. Never fabricate prices, filings, "
            "or guaranteed buy/sell signals."
        )
        try:
            async with httpx.AsyncClient(
                transport=self._transport, timeout=httpx.Timeout(15.0)
            ) as client:
                resp = await client.post(
                    url,
                    headers={"x-goog-api-key": self._api_key, "Content-Type": "application/json"},
                    json={"contents": [{"role": "user", "parts": [{"text": prompt_body}]}]},
                )
            if resp.status_code != 200:
                return LLMGenerationResult(
                    text=deterministic_fallback,
                    provider_name="deterministic",
                    model_name="tradewise-grounded-v1",
                    used_external_llm=False,
                    fallback_reason=f"Gemini HTTP {resp.status_code}",
                )
            data = resp.json()
            candidates = data.get("candidates") or []
            parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
            text = "\n".join(str(p.get("text", "")) for p in parts if p.get("text")).strip()
            if not text:
                return LLMGenerationResult(
                    text=deterministic_fallback,
                    provider_name="deterministic",
                    model_name="tradewise-grounded-v1",
                    used_external_llm=False,
                    fallback_reason="Empty LLM candidate",
                )
            return LLMGenerationResult(
                text=text,
                provider_name=self.provider_key,
                model_name=self.model_name,
                used_external_llm=True,
            )
        except Exception as exc:
            return LLMGenerationResult(
                text=deterministic_fallback,
                provider_name="deterministic",
                model_name="tradewise-grounded-v1",
                used_external_llm=False,
                fallback_reason=f"External LLM unavailable: {exc.__class__.__name__}",
            )


class OpenAICompatibleLLMProvider:
    """Backend-only OpenAI-compatible chat completions provider with deterministic fallback."""

    provider_key = "openai_compatible"
    is_external_llm = True

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str,
        base_url: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self.model_name = model_name
        self._base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self._transport = transport

    async def synthesize(
        self,
        *,
        system_prompt: str,
        grounded_context: dict[str, Any],
        user_question: str,
        deterministic_fallback: str,
    ) -> LLMGenerationResult:
        url = f"{self._base_url}/chat/completions"
        user_msg = (
            f"<verified_platform_context>\n{json.dumps(grounded_context, default=str)[:12000]}\n"
            f"</verified_platform_context>\n\n"
            f"<untrusted_user_question>\n{user_question}\n</untrusted_user_question>"
        )
        try:
            async with httpx.AsyncClient(
                transport=self._transport, timeout=httpx.Timeout(15.0)
            ) as client:
                resp = await client.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model_name,
                        "temperature": 0.2,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_msg},
                        ],
                    },
                )
            if resp.status_code != 200:
                return LLMGenerationResult(
                    text=deterministic_fallback,
                    provider_name="deterministic",
                    model_name="tradewise-grounded-v1",
                    used_external_llm=False,
                    fallback_reason=f"LLM HTTP {resp.status_code}",
                )
            choices = resp.json().get("choices") or []
            text = (
                str(choices[0].get("message", {}).get("content", "")).strip() if choices else ""
            )
            if not text:
                return LLMGenerationResult(
                    text=deterministic_fallback,
                    provider_name="deterministic",
                    model_name="tradewise-grounded-v1",
                    used_external_llm=False,
                    fallback_reason="Empty LLM response",
                )
            return LLMGenerationResult(
                text=text,
                provider_name=self.provider_key,
                model_name=self.model_name,
                used_external_llm=True,
            )
        except Exception as exc:
            return LLMGenerationResult(
                text=deterministic_fallback,
                provider_name="deterministic",
                model_name="tradewise-grounded-v1",
                used_external_llm=False,
                fallback_reason=f"External LLM unavailable: {exc.__class__.__name__}",
            )


def resolve_llm_provider(
    app_settings: Settings,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> LLMProvider:
    if app_settings.AI_PROVIDER == "gemini" and app_settings.AI_API_KEY:
        return GeminiLLMProvider(
            api_key=app_settings.AI_API_KEY,
            model_name=app_settings.AI_MODEL,
            base_url=app_settings.AI_BASE_URL,
            transport=transport,
        )
    if app_settings.AI_PROVIDER == "openai_compatible" and app_settings.AI_API_KEY:
        return OpenAICompatibleLLMProvider(
            api_key=app_settings.AI_API_KEY,
            model_name=app_settings.AI_MODEL,
            base_url=app_settings.AI_BASE_URL,
            transport=transport,
        )
    return DeterministicGroundedProvider()
