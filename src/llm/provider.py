"""LLM provider — multi-provider wrapper for free LLM APIs."""

import os
import time
from config.settings import (
    LLM_PROVIDER, GEMINI_API_KEY, GROQ_API_KEY,
    TOGETHER_API_KEY, OPENROUTER_API_KEY, MODEL_NAMES,
    OPENROUTER_FREE_MODELS,
)


def get_llm(provider: str | None = None, temperature: float = 0, model_name: str | None = None):
    """
    Get a LangChain LLM instance based on the configured provider.

    Args:
        provider: Override the default provider (gemini/groq/together/openrouter).
        temperature: LLM temperature (0 = deterministic).

    Returns:
        A LangChain chat model instance.
    """
    provider = (provider or LLM_PROVIDER).lower()

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        api_key = GEMINI_API_KEY
        if not api_key:
            raise ValueError("GEMINI_API_KEY not set. Get one free at https://ai.google.dev/")
        return ChatGoogleGenerativeAI(
            model=MODEL_NAMES["gemini"],
            google_api_key=api_key,
            temperature=temperature,
        )

    elif provider == "groq":
        from langchain_groq import ChatGroq
        api_key = GROQ_API_KEY
        if not api_key:
            raise ValueError("GROQ_API_KEY not set. Get one free at https://console.groq.com/")
        return ChatGroq(
            model=MODEL_NAMES["groq"],
            groq_api_key=api_key,
            temperature=temperature,
        )

    elif provider == "together":
        from langchain_together import ChatTogether
        api_key = TOGETHER_API_KEY
        if not api_key:
            raise ValueError("TOGETHER_API_KEY not set. Get $25 free at https://api.together.xyz/")
        return ChatTogether(
            model=MODEL_NAMES["together"],
            together_api_key=api_key,
            temperature=temperature,
        )

    elif provider == "openrouter":
        from langchain_openai import ChatOpenAI
        api_key = OPENROUTER_API_KEY
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY not set. Get one at https://openrouter.ai/")
        return ChatOpenAI(
            model=model_name or MODEL_NAMES["openrouter"],
            openai_api_key=api_key,
            openai_api_base="https://openrouter.ai/api/v1",
            temperature=temperature,
            max_retries=0,  # We handle retries ourselves with model fallback
        )

    else:
        raise ValueError(f"Unknown provider: {provider}. Use gemini/groq/together/openrouter.")


def invoke_with_fallback(messages, provider: str | None = None, temperature: float = 0):
    """
    Invoke LLM with automatic fallback across free OpenRouter models.
    If one model is rate-limited, tries the next in the fallback list.
    """
    provider = (provider or LLM_PROVIDER).lower()

    if provider != "openrouter":
        llm = get_llm(provider=provider, temperature=temperature)
        return llm.invoke(messages)

    # For OpenRouter: try each free model in order
    last_error = None
    for model_name in OPENROUTER_FREE_MODELS:
        try:
            llm = get_llm(provider="openrouter", temperature=temperature, model_name=model_name)
            response = llm.invoke(messages)
            return response
        except Exception as e:
            error_str = str(e)
            if "429" in error_str or "rate" in error_str.lower() or "400" in error_str or "not enabled" in error_str.lower():
                print(f"  Model {model_name} unavailable, trying next...")
                last_error = e
                time.sleep(3)
                continue
            else:
                raise  # Unexpected error, re-raise

    raise last_error or Exception("All free models are rate-limited. Please try again in a few minutes.")
