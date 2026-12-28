"""Asks the LLM for an answer in a given JSON schema."""

import json
import logging
from dataclasses import dataclass

import httpx
import ollama

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 600  # loading a model and reading an image may take minutes on a CPU
MAX_ANSWER_TOKENS = 512
IMAGE_TOKENS = 2048
DOCUMENT_CHARACTERS = 5000  # usual size of what follows a shared prompt
KEEP_ALIVE = "30m"  # Ollama forgets the prompt when it unloads the model, by default after 5 minutes
MIN_CONTEXT = 8192
MAX_CONTEXT = 65536  # the default of the setting
CHARACTERS_PER_TOKEN = 2.5  # careful, as folder names tokenize badly


class Cancelled(Exception):
    pass


@dataclass
class Usage:
    """What Ollama reports about its work, added up over several requests."""

    requests: int = 0
    tokens_in: int = 0  # also those Ollama still knows from the previous prompt
    tokens_out: int = 0
    seconds_in: float = 0
    seconds_out: float = 0
    seconds_loading: float = 0
    seconds: float = 0

    def add(self, other: "Usage"):
        for name, value in vars(other).items():
            setattr(self, name, getattr(self, name) + value)

    @classmethod
    def of(cls, response) -> "Usage":
        def value(name: str) -> int:
            return getattr(response, name, None) or 0

        return cls(
            1,
            value("prompt_eval_count"),
            value("eval_count"),
            value("prompt_eval_duration") / 1e9,
            value("eval_duration") / 1e9,
            value("load_duration") / 1e9,
            value("total_duration") / 1e9,
        )

    def __str__(self) -> str:
        if not self.tokens_in and not self.tokens_out:
            return ""

        def speed(tokens: int, seconds: float) -> str:
            return f" ({tokens / seconds:,.0f}/s)" if seconds else ""

        parts = [
            f"{self.tokens_in:,} tokens in{speed(self.tokens_in, self.seconds_in)}",
            f"{self.tokens_out:,} out{speed(self.tokens_out, self.seconds_out)}",
            f"{self.seconds:,.1f} s",
        ]
        if self.seconds_loading >= 1:
            parts[-1] += f", {self.seconds_loading:,.1f} s of it loading the model"
        if self.requests > 1:
            parts.insert(0, f"{self.requests} requests")
        return " · ".join(parts)


def create_client(url: str) -> ollama.Client:
    return ollama.Client(host=url, timeout=httpx.Timeout(TIMEOUT_SECONDS, connect=10))


class Llm:
    def __init__(self, client: ollama.Client, model: str, max_context: int = MAX_CONTEXT):
        self._client = client
        self._model = model
        self.usage = Usage()
        self.shared = ""  # of the last request
        self._max_context = max_context
        self._context = min(MIN_CONTEXT, max_context)

    def room(self, prompt: str) -> int:
        """How many characters can be added to the prompt without exceeding the context."""
        tokens = self._max_context - MAX_ANSWER_TOKENS - IMAGE_TOKENS
        return max(0, int(tokens * CHARACTERS_PER_TOKEN) - len(prompt))

    def ask(
        self, prompt: str, image: bytes | None, properties: dict, shared: str = ""
    ) -> dict[str, str]:
        """`shared` is the start of the prompt which is the same for many files.

        Ollama does not process the start of a prompt again if it is the same as in the
        previous request. That needs a message of its own, as the image comes before the
        text of its message."""
        self.shared = shared
        # Ollama silently drops the start of prompts exceeding the context window.
        needed = int(len(shared + prompt) / CHARACTERS_PER_TOKEN) + MAX_ANSWER_TOKENS
        message = {"role": "user", "content": prompt}
        if image:
            message["images"] = [image]
            needed += IMAGE_TOKENS
        # Ollama reloads the model whenever the context size changes, so only grow it.
        # It would also forget the shared part, so take the same size for all documents.
        size = needed
        if shared:
            length = len(shared) + max(len(prompt), DOCUMENT_CHARACTERS)
            size = int(length / CHARACTERS_PER_TOKEN) + MAX_ANSWER_TOKENS + IMAGE_TOKENS
        self._context = min(self._max_context, max(self._context, (size // 4096 + 1) * 4096))
        if needed > self._max_context:
            logger.warning("The prompt may exceed the limit of %d tokens", self._max_context)

        logger.info("Asking %s, context %d", self._model, self._context)
        logger.info("Prompt%s: %s", " (with an image)" if image else "", shared + prompt)
        response = self._client.chat(
            model=self._model,
            messages=[{"role": "system", "content": shared}, message] if shared else [message],
            keep_alive=KEEP_ALIVE,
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
        usage = Usage.of(response)
        self.usage.add(usage)
        logger.info("Statistics: %s", str(usage) or "none")
        try:
            answer = json.loads(raw)
            return {name: str(answer[name]).strip() for name in properties}
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError("The model returned an unusable answer") from error
