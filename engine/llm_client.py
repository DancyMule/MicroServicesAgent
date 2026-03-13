from __future__ import annotations

import json
import logging
import re
import time
from typing import Type, TypeVar

import google.generativeai as genai
from pydantic import BaseModel, ValidationError

from config import Settings, get_settings

logger = logging.getLogger(__name__)

ModelT = TypeVar("ModelT", bound=BaseModel)


class GeminiClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        api_key = self.settings.GOOGLE_API_KEY.get_secret_value() if self.settings.GOOGLE_API_KEY else None
        if not api_key:
            raise ValueError("GOOGLE_API_KEY is required to initialize GeminiClient.")

        genai.configure(api_key=api_key)
        self.available_models = self._list_available_generate_models()
        self.model_name = self._resolve_model_name(self.settings.GEMINI_MODEL)
        self.model = genai.GenerativeModel(model_name=self.model_name)
        logger.debug("GeminiClient initialized with model=%s", self.model_name)

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        prompt = f"System:\n{system_prompt}\n\nUser:\n{user_prompt}"
        logger.debug(
            "Sending Gemini request model=%s system_prompt_chars=%s user_prompt_chars=%s",
            self.model_name,
            len(system_prompt),
            len(user_prompt),
        )

        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                response = self.model.generate_content(prompt)
                response_text = self._extract_response_text(response)
                logger.debug(
                    "Received Gemini response model=%s response_chars=%s",
                    self.model_name,
                    len(response_text),
                )
                return response_text
            except Exception as exc:  # pragma: no cover - depends on SDK/network
                last_error = exc

                if self._is_model_unavailable_error(exc):
                    fallback_model = self._next_fallback_model(self.model_name)
                    if fallback_model:
                        logger.warning(
                            "Model %s unavailable. Falling back to %s",
                            self.model_name,
                            fallback_model,
                        )
                        self._set_model(fallback_model)
                        continue
                    raise RuntimeError(self._build_model_unavailable_message(exc, self.model_name)) from exc

                if self._is_rate_limit_error(exc) and attempt < 3:
                    backoff_seconds = 2 ** (attempt - 1)
                    logger.debug(
                        "Gemini rate limit on attempt=%s. Retrying in %s seconds. error=%s",
                        attempt,
                        backoff_seconds,
                        exc,
                    )
                    time.sleep(backoff_seconds)
                    continue

                if self._is_rate_limit_error(exc):
                    logger.warning("Gemini quota/rate-limit error on attempt=%s: %s", attempt, exc)
                    raise RuntimeError(self._build_rate_limit_message(exc, self.model_name)) from exc

                logger.exception("Gemini request failed on attempt=%s", attempt)
                raise RuntimeError(f"Gemini request failed: {exc}") from exc

        if last_error is not None:
            if self._is_model_unavailable_error(last_error):
                raise RuntimeError(self._build_model_unavailable_message(last_error, self.model_name)) from last_error
            if self._is_rate_limit_error(last_error):
                raise RuntimeError(self._build_rate_limit_message(last_error, self.model_name)) from last_error
            raise RuntimeError(f"Gemini request failed: {last_error}") from last_error
        raise RuntimeError("Gemini request failed without raising an explicit exception.")

    def parse_json_response(self, response: str, model_class: Type[ModelT]) -> ModelT:
        try:
            payload = self._extract_json_payload(response)
            return model_class.model_validate_json(payload)
        except (json.JSONDecodeError, ValidationError, ValueError) as first_error:
            logger.debug(
                "Initial JSON parsing failed for model=%s. Attempting LLM repair. error=%s",
                model_class.__name__,
                first_error,
            )
            repaired_response = self.chat(
                system_prompt=(
                    "You are a strict JSON repair assistant. Return only valid JSON that matches the requested schema. "
                    "Do not add explanations or markdown fences."
                ),
                user_prompt=(
                    f"Schema target: {model_class.__name__}\n"
                    f"Broken response:\n{response}\n\n"
                    "Task: Fix the response so it becomes valid JSON matching the target schema exactly."
                ),
            )
            payload = self._extract_json_payload(repaired_response)
            return model_class.model_validate_json(payload)

    def _resolve_model_name(self, configured_model: str) -> str:
        configured = (configured_model or "").strip()

        if configured and configured.lower() not in {"auto", "default"}:
            normalized = self._normalize_model_name(configured)
            if not self.available_models or normalized in self.available_models:
                return normalized
            logger.warning("Configured model %s not found in available models. Falling back to auto selection.", normalized)

        if not self.available_models:
            fallback = self._normalize_model_name(configured or "gemini-1.5-flash")
            logger.warning("Could not list Gemini models. Falling back to %s", fallback)
            return fallback

        preferred = self._pick_preferred_model(self.available_models)
        logger.debug("Auto-selected Gemini model=%s", preferred)
        return preferred

    def _set_model(self, model_name: str) -> None:
        self.model_name = model_name
        self.model = genai.GenerativeModel(model_name=model_name)

    def _next_fallback_model(self, current_model: str) -> str | None:
        candidates = [model for model in self._ordered_model_preferences(self.available_models) if model != current_model]
        return candidates[0] if candidates else None

    def _list_available_generate_models(self) -> list[str]:
        try:
            models = []
            for model in genai.list_models():
                methods = getattr(model, "supported_generation_methods", []) or []
                if "generateContent" in methods:
                    model_name = getattr(model, "name", "")
                    if model_name:
                        models.append(model_name)
            return models
        except Exception as exc:  # pragma: no cover - depends on SDK/network
            logger.warning("Failed to list Gemini models: %s", exc)
            return []

    def _pick_preferred_model(self, models: list[str]) -> str:
        ordered = self._ordered_model_preferences(models)
        return ordered[0] if ordered else models[0]

    @staticmethod
    def _ordered_model_preferences(models: list[str]) -> list[str]:
        ranked_patterns = [
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemini-1.5-flash",
            "gemini-1.5-pro",
            "flash",
            "pro",
        ]
        excluded_patterns = [
            "gemini-2.0-flash",
            "embedding",
            "aqa",
            "vision",
        ]

        filtered = []
        for model in models:
            lowered = model.lower()
            if any(pattern in lowered for pattern in excluded_patterns):
                continue
            filtered.append(model)

        if not filtered:
            filtered = models[:]

        ordered: list[str] = []
        for pattern in ranked_patterns:
            for model in filtered:
                if pattern in model.lower() and model not in ordered:
                    ordered.append(model)
        for model in filtered:
            if model not in ordered:
                ordered.append(model)
        return ordered

    @staticmethod
    def _normalize_model_name(name: str) -> str:
        return name if name.startswith("models/") else f"models/{name}"

    @staticmethod
    def _extract_response_text(response: object) -> str:
        text = getattr(response, "text", None)
        if text:
            return text

        candidates = getattr(response, "candidates", None) or []
        for candidate in candidates:
            content = getattr(candidate, "content", None)
            parts = getattr(content, "parts", None) or []
            chunks: list[str] = []
            for part in parts:
                part_text = getattr(part, "text", None)
                if part_text:
                    chunks.append(part_text)
            if chunks:
                return "\n".join(chunks)

        raise ValueError("Gemini response did not contain text content.")

    @staticmethod
    def _is_rate_limit_error(error: Exception) -> bool:
        message = str(error).lower()
        return any(marker in message for marker in ("rate limit", "429", "resource exhausted", "quota"))

    @staticmethod
    def _is_model_unavailable_error(error: Exception) -> bool:
        message = str(error).lower()
        return "404" in message or "no longer available" in message or "not found" in message

    @staticmethod
    def _build_rate_limit_message(error: Exception, model_name: str) -> str:
        message = str(error)
        retry_match = re.search(r"retry in ([0-9.]+)s", message, flags=re.IGNORECASE)
        retry_hint = f" Reintenta en ~{retry_match.group(1)} segundos." if retry_match else ""
        return (
            f"Gemini rechazo la solicitud para el modelo {model_name} por limite de cuota o rate limit."
            f"{retry_hint} Verifica tu plan, billing y cuotas del proyecto asociado a la API key."
        )

    @staticmethod
    def _build_model_unavailable_message(error: Exception, model_name: str) -> str:
        return (
            f"El modelo {model_name} no esta disponible para esta API key o para nuevos usuarios. "
            f"Detalle: {error}"
        )

    @staticmethod
    def _extract_json_payload(response: str) -> str:
        fenced_match = re.search(r"```json\s*(.*?)\s*```", response, flags=re.DOTALL | re.IGNORECASE)
        if fenced_match:
            candidate = fenced_match.group(1).strip()
            json.loads(candidate)
            return candidate

        fenced_match = re.search(r"```\s*(.*?)\s*```", response, flags=re.DOTALL)
        if fenced_match:
            candidate = fenced_match.group(1).strip()
            json.loads(candidate)
            return candidate

        start = response.find("{")
        end = response.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("No JSON object found in LLM response.")

        candidate = response[start : end + 1].strip()
        json.loads(candidate)
        return candidate
