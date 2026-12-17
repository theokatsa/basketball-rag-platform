import json
from abc import ABC, abstractmethod
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.config import (
    LLM_EXTRA,
    LLM_HEADERS,
    LLM_TIMEOUT_SECONDS,
    LLM_PROVIDER,
    ON_OPENROUTER,
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    OPENROUTER_MODEL,
)


class LLMError(RuntimeError):
    pass


class LLMProvider(ABC):
    name: str
    model: str

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        raise NotImplementedError

    @staticmethod
    def _post(url: str, payload: dict, headers: dict | None = None) -> dict:
        request = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", **(headers or {})},
            method="POST",
        )
        try:
            with urlopen(request, timeout=LLM_TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise LLMError(f"LLM request failed ({exc.code}): {detail}") from exc
        except (URLError, TimeoutError) as exc:
            raise LLMError(f"Unable to reach the configured LLM: {exc}") from exc


# An answer is a sentence and up to five short points (rag_service.SYSTEM_PROMPT), about 150-300 tokens; a whole list up to 900. Without a cap
# OpenRouter reserves the model's whole output (16,384 tokens) for every call, and refuses it when the balance is low.
MAX_ANSWER_TOKENS = 1200


class OpenRouterProvider(LLMProvider):
    """OpenRouter, or Gemini through Google's OpenAI-compatible endpoint (LLM_PROVIDER=gemini): the same requests."""
    name = LLM_PROVIDER

    def __init__(self):
        if not OPENROUTER_API_KEY:
            raise LLMError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini" if LLM_PROVIDER == "gemini"
                           else "OPENROUTER_API_KEY is required when LLM_PROVIDER=openrouter")
        self.model = OPENROUTER_MODEL
        self.last_tokens = 0  # prompt + completion tokens of the last answer, for the cost

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        data = self._post(
            f"{OPENROUTER_BASE_URL}/chat/completions",
            {
                "model": self.model, "max_tokens": MAX_ANSWER_TOKENS, **LLM_EXTRA,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
            {"Authorization": f"Bearer {OPENROUTER_API_KEY}", **LLM_HEADERS},
        )
        usage = data.get("usage") or {}
        self.last_tokens = int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)
        try:
            return data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("The OpenRouter response did not contain message content") from exc

    def generate_stream(self, system_prompt: str, user_prompt: str, on_text) -> str:
        """The same answer, sent piece by piece as the model writes it (server-sent events): on_text(piece) for each
        piece, and the whole text returned at the end. Nothing has been shown when it fails before the first piece."""
        import httpx

        pieces: list[str] = []
        try:
            with httpx.stream(
                "POST", f"{OPENROUTER_BASE_URL}/chat/completions",
                json={"model": self.model, "stream": True, "max_tokens": MAX_ANSWER_TOKENS, **LLM_EXTRA,
                      # the tokens used, in the last piece: OpenRouter's way, or the OpenAI way Gemini follows
                      **({"usage": {"include": True}} if ON_OPENROUTER else {"stream_options": {"include_usage": True}}),
                      "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]},
                headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}", **LLM_HEADERS},
                timeout=LLM_TIMEOUT_SECONDS,
            ) as response:
                if response.status_code != 200:
                    raise LLMError(f"LLM request failed ({response.status_code}): {response.read().decode('utf-8', errors='replace')[:300]}")
                for line in response.iter_lines():
                    if not line.startswith("data: "):
                        continue  # ": OPENROUTER PROCESSING" keeps the connection open
                    body = line[6:].strip()
                    if body == "[DONE]":
                        break
                    data = json.loads(body)
                    if usage := data.get("usage"):
                        self.last_tokens = int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)
                    for choice in data.get("choices") or []:
                        if piece := (choice.get("delta") or {}).get("content"):
                            pieces.append(piece)
                            on_text(piece)
        except httpx.HTTPError as exc:
            raise LLMError(f"Unable to reach the configured LLM: {exc}") from exc
        text = "".join(pieces).strip()
        if not text:
            raise LLMError("The OpenRouter response did not contain message content")
        return text


def get_llm_provider() -> LLMProvider:
    return OpenRouterProvider()
