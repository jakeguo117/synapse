"""Unified LLM client — talks to DeepSeek, Mimo, Minimax, Claude via OpenAI-compatible API."""

import logging
from dataclasses import dataclass

from openai import AsyncOpenAI

from discord_brain.config import LLMProvider

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LLMResponse:
    """Response from an LLM provider."""

    content: str
    provider_used: str


class LLMClient:
    """Cost-based LLM client that tries providers in priority order."""

    def __init__(self, providers: list[LLMProvider]) -> None:
        self._providers = providers

    async def complete(
        self,
        system_prompt: str,
        user_message: str,
        max_tokens: int = 512,
    ) -> LLMResponse | None:
        """Try each provider in order. Return first successful response, or None."""
        for provider in self._providers:
            try:
                return await self._call_provider(provider, system_prompt, user_message, max_tokens)
            except Exception as e:
                logger.warning("Provider %s failed: %s", provider.name, e)
                continue
        logger.error("All LLM providers failed.")
        return None

    async def _call_provider(
        self,
        provider: LLMProvider,
        system_prompt: str,
        user_message: str,
        max_tokens: int = 512,
    ) -> LLMResponse:
        """Call a single provider via OpenAI-compatible API."""
        # Claude uses anthropic SDK, but also supports OpenAI-compatible via proxy
        # For simplicity, all providers use the same openai SDK interface
        client = AsyncOpenAI(
            api_key=provider.api_key,
            base_url=provider.base_url,
        )
        try:
            response = await client.chat.completions.create(
                model=provider.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                max_tokens=max_tokens,
                temperature=0.1,  # Low temp for deterministic classification
            )
            content = response.choices[0].message.content or ""
            return LLMResponse(content=content, provider_used=provider.name)
        finally:
            await client.close()
