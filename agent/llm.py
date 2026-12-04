"""The one place the model is chosen.

Every other file calls get_llm() and never names a model directly.
That's what makes the pipeline model-agnostic: switch LLM_PROVIDER
in .env and nothing else changes.
"""
import os

from dotenv import load_dotenv

load_dotenv()


def get_llm():
    provider = os.getenv("LLM_PROVIDER", "gemini")

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL"), temperature=0)

    if provider == "claude":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(model=os.getenv("CLAUDE_MODEL"), temperature=0)

    raise ValueError(f"Unknown LLM_PROVIDER: {provider}")
