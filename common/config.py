"""Read local defaults without mutating the caller's environment."""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

PROVIDERS = ("openai", "ollama")
OLLAMA_MODEL = "qwen3.8:27b-mlx"


@dataclass(frozen=True)
class AppConfig:
    api_key: str = field(default="", repr=False)
    model: str = "gpt-6-luna"
    effort: str = "low"
    mcp_url: str = "http://127.0.0.1:8000/mcp"
    provider: str = "openai"
    ollama_base_url: str = "http://127.0.0.1:11434"

    @classmethod
    def load(
        cls, path: Path = Path(".env"), *, provider: str | None = None, model: str | None = None
    ) -> "AppConfig":
        env = {**dotenv_values(path, interpolate=False), **os.environ}
        if provider is None:
            provider = env.get("AI_PROVIDER", cls.provider) or ""
        provider = provider.strip().lower()
        if model is None:
            if provider == "ollama":
                model = env.get("OLLAMA_MODEL") or OLLAMA_MODEL
            else:
                model = env.get("OPENAI_MODEL") or cls.model
        return cls(
            provider=provider,
            api_key=(env.get("OPENAI_API_KEY") or "").strip() if provider == "openai" else "",
            model=model.strip(),
            effort=(env.get("OPENAI_REASONING_EFFORT") or cls.effort).strip(),
            mcp_url=(env.get("MCP_SERVER_URL") or cls.mcp_url).strip(),
            ollama_base_url=(env.get("OLLAMA_BASE_URL") or cls.ollama_base_url)
            .strip()
            .removesuffix("/"),
        )

    def validate_ai(self) -> None:
        if self.provider not in PROVIDERS:
            raise ValueError("Set AI_PROVIDER to openai or ollama.")
        if not self.model.strip():
            raise ValueError(f"{self.provider.upper()}_MODEL cannot be blank.")
        if self.provider == "ollama":
            endpoint = re.fullmatch(
                r"http://(?:127\.0\.0\.1|localhost|\[::1\]|host\.docker\.internal):([0-9]{1,5})",
                self.ollama_base_url,
            )
            if not endpoint or not 1 <= int(endpoint[1]) <= 65535:
                raise ValueError(
                    "Set OLLAMA_BASE_URL to a local URL such as http://127.0.0.1:11434."
                )
            if re.search(r"[:-]cloud(?:$|[:/-])", self.model, re.IGNORECASE):
                raise ValueError(
                    "Choose a local Ollama model from 'ollama list'. Cloud tags are disabled."
                )
            return
        if self.api_key.lower() in {"", "your_key_here", "your_openai_api_key_here"}:
            raise ValueError("Set OPENAI_API_KEY for OpenAI or choose --provider ollama.")
        if self.effort not in {"none", "minimal", "low", "medium", "high", "xhigh", "max"}:
            raise ValueError("Check OPENAI_REASONING_EFFORT for the selected model.")
