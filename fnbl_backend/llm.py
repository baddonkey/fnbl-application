"""Asks the LLM for an answer in a given JSON schema."""

import json
import logging

import httpx
import ollama

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 600  # loading a model and reading an image may take minutes on a CPU
MAX_ANSWER_TOKENS = 512
IMAGE_TOKENS = 2048
MIN_CONTEXT = 8192
MAX_CONTEXT = 32768


class Cancelled(Exception):
    pass


def create_client(url: str) -> ollama.Client:
    return ollama.Client(host=url, timeout=httpx.Timeout(TIMEOUT_SECONDS, connect=10))


class Llm:
    def __init__(self, client: ollama.Client, model: str):
        self._client = client
        self._model = model
        self._context = MIN_CONTEXT

    def ask(self, prompt: str, image: bytes | None, properties: dict) -> dict[str, str]:
        # Ollama silently drops the start of prompts exceeding the context window.
        # Folder names tokenize badly, hence the careful 2.5 characters per token.
        needed = int(len(prompt) / 2.5) + MAX_ANSWER_TOKENS
        message = {"role": "user", "content": prompt}
        if image:
            message["images"] = [image]
            needed += IMAGE_TOKENS
        # Ollama reloads the model whenever the context size changes, so only grow it.
        self._context = min(MAX_CONTEXT, max(self._context, (needed // 4096 + 1) * 4096))

        logger.info("Asking %s, context %d", self._model, self._context)
        response = self._client.chat(
            model=self._model,
            messages=[message],
            format={"type": "object", "properties": properties, "required": list(properties)},
            stream=False,
            options={
                "temperature": 0,
                "num_ctx": self._context,
                "num_predict": MAX_ANSWER_TOKENS,
            },
        )

        raw = response.message.content or ""
        logger.info("Answer: %s", raw)
        try:
            answer = json.loads(raw)
            return {name: str(answer[name]).strip() for name in properties}
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError("The model returned an unusable answer") from error
