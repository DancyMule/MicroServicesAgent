from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, SecretStr

load_dotenv()


class Settings(BaseModel):
    GOOGLE_API_KEY: SecretStr | None = Field(default=None, repr=False)
    GEMINI_MODEL: str = "auto"
    TOT_NUM_CANDIDATES: int = 3
    TOT_MAX_DEPTH: int = 2
    MAX_LATENCY_MS: int = 500
    CONSISTENCY_REQUIREMENT: str = "eventual"
    LOG_LEVEL: str = "DEBUG"

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "GOOGLE_API_KEY": "your-gemini-api-key-here",
                "GEMINI_MODEL": "auto",
                "TOT_NUM_CANDIDATES": 3,
                "TOT_MAX_DEPTH": 2,
                "MAX_LATENCY_MS": 500,
                "CONSISTENCY_REQUIREMENT": "eventual",
                "LOG_LEVEL": "DEBUG",
            }
        }
    )

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            GOOGLE_API_KEY=_read_secret("GOOGLE_API_KEY"),
            GEMINI_MODEL=os.getenv("GEMINI_MODEL", cls.model_fields["GEMINI_MODEL"].default),
            TOT_NUM_CANDIDATES=int(
                os.getenv("TOT_NUM_CANDIDATES", cls.model_fields["TOT_NUM_CANDIDATES"].default)
            ),
            TOT_MAX_DEPTH=int(os.getenv("TOT_MAX_DEPTH", cls.model_fields["TOT_MAX_DEPTH"].default)),
            MAX_LATENCY_MS=int(
                os.getenv("MAX_LATENCY_MS", cls.model_fields["MAX_LATENCY_MS"].default)
            ),
            CONSISTENCY_REQUIREMENT=os.getenv(
                "CONSISTENCY_REQUIREMENT",
                cls.model_fields["CONSISTENCY_REQUIREMENT"].default,
            ),
            LOG_LEVEL=os.getenv("LOG_LEVEL", cls.model_fields["LOG_LEVEL"].default),
        )


def _read_secret(name: str) -> SecretStr | None:
    value = os.getenv(name)
    return SecretStr(value) if value else None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()


settings = get_settings()
