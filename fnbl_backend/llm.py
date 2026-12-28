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
MAX_CONTEXT = 65536  # the default of the setting
CHARACTERS_PER_TOKEN = 2.5  # careful, as folder names tokenize badly


class Cancelled(Exception):
    pass


def create_client(url: str) -> ollama.Client:
    return ollama.Client(host=url, timeout=httpx.Timeout(TIMEOUT_SECONDS, connect=10))


class Llm:
    def __init__(self, client: ollama.Client, model: str, max_context: int = MAX_CONTEXT):
        self._client = client
        self._model = model
        self._max_context = max_context
        self._context = min(MIN_CONTEXT, max_context)

    def room(self, prompt: str) -> int:
        """How many characters can be added to the prompt without exceeding the context."""
        tokens = self._max_context - MAX_ANSWER_TOKENS - IMAGE_TOKENS
        return max(0, int(tokens * CHARACTERS_PER_TOKEN) - len(prompt))

    def ask(self, prompt: str, image: bytes | None, properties: dict) -> dict[str, str]:
        # Ollama silently drops the start of prompts exceeding the context window.
        needed = int(len(prompt) / CHARACTERS_PER_TOKEN) + MAX_ANSWER_TOKENS
        message = {"role": "user", "content": prompt}
        if image:
            message["images"] = [image]
            needed += IMAGE_TOKENS
        # Ollama reloads the model whenever the context size changes, so only grow it.
        self._context = min(self._max_context, max(self._context, (needed // 4096 + 1) * 4096))
        if needed > self._max_context:
            logger.warning("The prompt may exceed the limit of %d tokens", self._max_context)

        logger.info("Asking %s, context %d", self._model, self._context)
        logger.info("Prompt%s: %s", " (with an image)" if image else "", prompt)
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
