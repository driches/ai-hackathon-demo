"""Read local defaults without mutating the caller's environment."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values


@dataclass(frozen=True)
class AppConfig:
    api_key: str = field(default="", repr=False)
    model: str = "gpt-6-luna"
    effort: str = "low"
    mcp_url: str = "http://127.0.0.1:8000/mcp"

    @classmethod
    def load(cls, path: Path = Path(".env")) -> "AppConfig":
        env = {**dotenv_values(path, interpolate=False), **os.environ}
        return cls(
            api_key=(env.get("OPENAI_API_KEY") or "").strip(),
            model=(env.get("OPENAI_MODEL") or cls.model).strip(),
            effort=(env.get("OPENAI_REASONING_EFFORT") or cls.effort).strip(),
            mcp_url=(env.get("MCP_SERVER_URL") or cls.mcp_url).strip(),
        )

    def validate_ai(self) -> None:
        if self.api_key.lower() in {"", "your_key_here", "your_openai_api_key_here"}:
            raise ValueError("Set OPENAI_API_KEY for --ai or omit --ai for local answers.")
        if not self.model:
            raise ValueError("OPENAI_MODEL cannot be blank.")
        if self.effort not in {"none", "minimal", "low", "medium", "high", "xhigh", "max"}:
            raise ValueError("Check OPENAI_REASONING_EFFORT for the selected model.")
