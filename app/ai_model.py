"""The actor: one AI that can play any role we hand it.

The rest of the project only knows ask() and ask_json(). It never knows, or cares,
whether the AI runs on this laptop or on somebody else's server.
"""

from abc import ABC, abstractmethod

import requests
from pydantic import BaseModel, ValidationError


class AIError(Exception):
    """Something went wrong with the AI. The message is safe to show on the screen."""


class AIModel(ABC):
    def ask(self, card, messages):
        """Act: return the next spoken line."""
        text = self._send(self._with_card(card, messages), temperature=0.8, max_tokens=90)
        if not text.strip():
            raise AIError("The AI gave an empty reply. Please try again.")
        return text.strip()

    def ask_json(self, card, messages, shape: type[BaseModel], temperature=0.0):
        """Judge: return an answer in a fixed shape, so that code can use it."""
        for _ in range(2):  # a small AI sometimes breaks the shape, so allow one retry
            text = self._send(
                self._with_card(card, messages),
                temperature=temperature,
                max_tokens=220,
                schema=shape.model_json_schema(),
            )
            try:
                return shape.model_validate_json(text)
            except ValidationError:
                continue
        raise AIError("The AI answered in the wrong format twice. Please try again.")

    def wake_up(self):
        """Get ready before the first call. Most models need nothing here."""

    @staticmethod
    def _with_card(card, messages):
        # The card (system prompt) goes first: it tells the AI who to be.
        return [{"role": "system", "content": card}] + messages

    @abstractmethod
    def _send(self, messages, temperature, max_tokens, schema=None) -> str:
        """Send the messages to the AI and return its text."""


class OllamaModel(AIModel):
    """An AI running on this computer. Free, private, and works offline."""

    def __init__(self, name, url):
        self.name = name
        self.url = url

    def wake_up(self):
        # Sending no messages just loads the AI into memory, so the first line is fast.
        self._post({"model": self.name, "messages": [], "stream": False})

    def _send(self, messages, temperature, max_tokens, schema=None):
        body = {
            "model": self.name,
            "messages": messages,
            "stream": False,  # wait for the full reply, not word by word
            "think": False,  # answer straight away, without long reasoning
            "keep_alive": "10m",
            "options": {"temperature": temperature, "num_predict": max_tokens, "num_ctx": 4096},
        }
        if schema:
            body["format"] = schema
        return self._post(body)["message"]["content"]

    def _post(self, body):
        try:
            # The first load can be slow on a laptop, so wait up to five minutes.
            response = requests.post(f"{self.url}/api/chat", json=body, timeout=300)
        except requests.ConnectionError:
            raise AIError("I can't reach Ollama. Open the Ollama app and try again.")
        except requests.Timeout:
            raise AIError("The AI took too long. Close some heavy apps and try again.")
        if response.status_code == 404:
            raise AIError(f"Ollama doesn't have this model. Run: ollama pull {self.name}")
        if not response.ok:
            raise AIError(f"Ollama had a problem (error {response.status_code}).")
        return response.json()


class OnlineModel(AIModel):
    """A hosted AI, for visitors whose computers can't run one."""

    PROBLEMS = {
        401: "The online AI rejected the key. Check ONLINE_API_KEY.",
        402: "The online AI account is out of credit.",
        429: "The online AI is busy. Wait a minute and try again.",
    }

    def __init__(self, name, url, api_key):
        self.name = name
        self.url = url
        self.api_key = api_key

    def wake_up(self):
        if not self.api_key:
            raise AIError("The online AI needs a key. Set ONLINE_API_KEY.")

    def _send(self, messages, temperature, max_tokens, schema=None):
        body = {
            "model": self.name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "reasoning": {"effort": "none"},
        }
        if schema:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "schema": schema},
            }
        try:
            response = requests.post(
                f"{self.url}/chat/completions",
                json=body,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=60,
            )
        except requests.RequestException:
            raise AIError("I can't reach the online AI. Check the internet connection.")
        if not response.ok:
            code = response.status_code
            raise AIError(self.PROBLEMS.get(code, f"The online AI had a problem (error {code})."))
        try:
            return response.json()["choices"][0]["message"]["content"] or ""
        except (ValueError, KeyError, IndexError):
            raise AIError("The online AI sent a reply I can't read.")


def load_model(settings) -> AIModel:
    """Pick the actor. This is the only place that knows both kinds exist."""
    if settings.ai_provider == "online":
        key = settings.online_api_key.get_secret_value()
        return OnlineModel(settings.online_model, settings.online_url, key)
    return OllamaModel(settings.ollama_model, settings.ollama_url)
