import os
from typing import Optional
from axiombreak.providers.base import LLMProvider
from axiombreak.providers.deterministic import DeterministicProvider
from axiombreak.providers.openai_provider import OpenAIProvider


def get_provider(
    provider_name: Optional[str] = None,
    api_key: Optional[str] = None,
    model: str = "gpt-4o-mini",
) -> LLMProvider:
    if provider_name == "deterministic":
        return DeterministicProvider()

    key = api_key or os.environ.get("OPENAI_API_KEY")
    if provider_name == "openai" or (provider_name is None and key):
        return OpenAIProvider(api_key=key, model=model)

    return DeterministicProvider()
