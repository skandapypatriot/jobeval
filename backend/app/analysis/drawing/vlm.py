"""Vision-language-model client for drawing pages.

OpenAI-compatible chat completions with:
- ``response_format: json_object`` feature detection (falls back on 400),
- exponential backoff retries on 429/5xx (never on 401/403),
- one repair call on schema-validation failure,
- a deterministic fake provider for tests/offline demos (``FAKE_VLM=1``),
- per-run settings snapshot (never reads cached global settings mid-run).
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
import random

import httpx

from app.analysis.drawing import prompt as prompt_module
from app.analysis.drawing.schema import VlmPageResult, parse_vlm_json
from app.domain.schemas import AiSettings

logger = logging.getLogger(__name__)

RETRY_DELAYS_S = (1.0, 4.0, 10.0)


class VlmUnavailable(Exception):
    """The provider could not be reached or refused the request."""


class VlmTimeout(VlmUnavailable):
    pass


class VlmRateLimited(VlmUnavailable):
    pass


class VlmInvalidJson(Exception):
    """Both the original and the repair response failed schema validation."""

    def __init__(self, raw: str) -> None:
        super().__init__("VLM output failed schema validation")
        self.raw = raw


class VlmClient:
    """Synchronous-capable async client; one instance per run."""

    def __init__(self, settings: AiSettings, *, fake: bool = False) -> None:
        self.settings = settings
        self.fake = fake
        self.last_raw: str | None = None

    # --- Public API ---------------------------------------------------------

    async def extract_page(
        self,
        image_png: bytes,
        page_no: int,
        page_count: int,
        *,
        context_text: str | None = None,
    ) -> VlmPageResult:
        """Analyse one rendered page and return validated structured data."""

        if self.fake:
            from app.analysis.drawing.fake_vlm import fake_page_result

            return fake_page_result(image_png, page_no, page_count)

        image_b64 = base64.b64encode(image_png).decode("ascii")
        user_content: list[dict] = [
            {"type": "text", "text": prompt_module.user_prompt(page_no, page_count)}
        ]
        if context_text:
            user_content.append(
                {"type": "text", "text": f"Embedded drawing text:\n{context_text[:4000]}"}
            )
        user_content.append(
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{image_b64}"},
            }
        )
        messages = [
            {
                "role": "system",
                "content": (
                    f"{prompt_module.SYSTEM_PROMPT}\n\n"
                    f"STRICT JSON SCHEMA:\n{prompt_module.JSON_SCHEMA}"
                ),
            },
            {"role": "user", "content": user_content},
        ]

        raw = await self._chat(messages, use_json_mode=True)
        try:
            return parse_vlm_json(raw)
        except Exception:
            logger.info("VLM output failed validation on page %s; attempting repair", page_no)
            repair_messages = messages + [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": prompt_module.REPAIR_PROMPT},
            ]
            try:
                repaired = await self._chat(repair_messages, use_json_mode=False)
                return parse_vlm_json(repaired)
            except Exception:
                raise VlmInvalidJson(raw) from None

    def close(self) -> None:
        return None

    # --- Internals ------------------------------------------------------------

    async def _chat(self, messages: list[dict], *, use_json_mode: bool) -> str:
        settings = self.settings
        url = settings.base_url.rstrip("/") + "/chat/completions"
        payload: dict = {
            "model": settings.model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": 8192,
        }
        if use_json_mode:
            payload["response_format"] = {"type": "json_object"}

        attempts = settings.max_retries + 1
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                async with httpx.AsyncClient(timeout=settings.timeout_s) as client:
                    response = await client.post(
                        url,
                        json=payload,
                        headers={
                            "Authorization": f"Bearer {self._api_key()}",
                            "Accept": "application/json",
                        },
                    )
            except httpx.TimeoutException:
                last_error = VlmTimeout(f"Vision model timed out after {settings.timeout_s}s")
                logger.warning("VLM timeout (attempt %s/%s)", attempt + 1, attempts)
                await self._backoff(attempt)
                continue
            except httpx.HTTPError as exc:
                last_error = VlmUnavailable(f"Vision model is unreachable: {exc}")
                logger.warning("VLM unreachable (attempt %s/%s): %s", attempt + 1, attempts, exc)
                await self._backoff(attempt)
                continue

            if response.status_code in (401, 403):
                raise VlmUnavailable(
                    f"Vision model authentication failed ({response.status_code}); "
                    "check the configured API key."
                )
            if response.status_code == 429:
                last_error = VlmRateLimited("Vision model rate limit reached")
                logger.warning("VLM rate limited (attempt %s/%s)", attempt + 1, attempts)
                await self._backoff(attempt)
                continue
            if response.status_code >= 500:
                last_error = VlmUnavailable(
                    f"Vision model server error ({response.status_code})"
                )
                await self._backoff(attempt)
                continue
            if response.status_code == 400 and use_json_mode:
                body = response.text[:500].lower()
                if "response_format" in body or "json" in body:
                    logger.info("Provider rejected response_format; retrying without it")
                    return await self._chat(messages, use_json_mode=False)
                raise VlmUnavailable(f"Vision model rejected the request: {response.text[:200]}")
            if response.status_code >= 400:
                raise VlmUnavailable(
                    f"Vision model request failed ({response.status_code}): {response.text[:200]}"
                )

            try:
                body = response.json()
                raw = body["choices"][0]["message"]["content"]
            except Exception as exc:
                last_error = VlmUnavailable(f"Vision model returned an unexpected body: {exc}")
                await self._backoff(attempt)
                continue
            if not raw:
                content = body["choices"][0]["message"]
                raw = content.get("reasoning_content") or ""
            if not raw:
                last_error = VlmUnavailable("Vision model returned an empty response")
                await self._backoff(attempt)
                continue
            self.last_raw = raw
            return raw
        raise last_error or VlmUnavailable("Vision model call failed")

    def _api_key(self) -> str:
        key = (self.settings.api_key or "").strip()
        if key:
            return key
        import os

        return os.environ.get("NVIDIA_API_KEY", "") or os.environ.get("OPENAI_API_KEY", "")

    async def _backoff(self, attempt: int) -> None:
        if attempt < len(RETRY_DELAYS_S):
            delay = RETRY_DELAYS_S[min(attempt, len(RETRY_DELAYS_S) - 1)]
            await asyncio.sleep(delay * (0.75 + random.random() * 0.5))


def image_sha256(image_png: bytes) -> str:
    return hashlib.sha256(image_png).hexdigest()


__all__ = [
    "VlmClient",
    "VlmInvalidJson",
    "VlmRateLimited",
    "VlmTimeout",
    "VlmUnavailable",
    "image_sha256",
]
