
import os
import re
import time
import logging
from pathlib import Path

from dotenv import load_dotenv
from groq import (
    Groq,
    RateLimitError,
    APIConnectionError,
    APITimeoutError,
    APIStatusError
)


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

MODEL = "openai/gpt-oss-120b"

MAX_ATTEMPTS = 5
MAX_WAIT_SECONDS = 120

logger = logging.getLogger(__name__)


class GroqHandlerError(RuntimeError):
    """Raised when the AI service cannot complete a request."""
    pass


def get_retry_delay(error, attempt):

    response = getattr(error, "response", None)

    if response is not None:

        retry_after = response.headers.get("retry-after")

        if retry_after:

            try:
                return max(1.0, float(retry_after) + 1)

            except ValueError:
                pass

    message = str(error)

    match = re.search(
        r"try again in\s+(\d+(?:\.\d+)?)\s*(ms|s|m|h)\b",
        message,
        re.IGNORECASE
    )

    if match:

        duration = float(match.group(1))
        unit = match.group(2).lower()

        multipliers = {
            "ms": 0.001,
            "s": 1,
            "m": 60,
            "h": 3600
        }

        return max(
            1.0,
            duration * multipliers[unit] + 1
        )

    return min(5 * (2 ** attempt), 60)


def generate_response(
    messages,
    temperature=0.1,
    max_completion_tokens=4096
):

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise GroqHandlerError(
            "GROQ_API_KEY is missing from the .env file."
        )

    if not isinstance(messages, list) or not messages:
        raise ValueError("Messages must be a non-empty list.")

    if (
        not isinstance(max_completion_tokens, int)
        or max_completion_tokens <= 0
    ):
        raise ValueError(
            "max_completion_tokens must be a positive integer."
        )

    with Groq(
        api_key=api_key,
        timeout=30.0,
        max_retries=0
    ) as client:

        for attempt in range(MAX_ATTEMPTS):

            try:

                response = client.chat.completions.create(
                    model=MODEL,
                    messages=messages,
                    temperature=temperature,
                    max_completion_tokens=max_completion_tokens,
                    response_format={
                        "type": "json_object"
                    }
                )

                content = response.choices[0].message.content

                if not content or not content.strip():
                    raise GroqHandlerError(
                        "Groq returned an empty response."
                    )

                return content

            except RateLimitError as error:

                if attempt == MAX_ATTEMPTS - 1:
                    raise GroqHandlerError(
                        "Groq rate limit exceeded after "
                        "multiple attempts. Please try again later."
                    ) from error

                delay = get_retry_delay(error, attempt)

                if delay > MAX_WAIT_SECONDS:
                    raise GroqHandlerError(
                        "Groq quota requires a longer waiting "
                        "period. Please try again later."
                    ) from error

                logger.warning(
                    "Groq rate limit reached. "
                    "Retrying in %.2f seconds (%d/%d).",
                    delay,
                    attempt + 2,
                    MAX_ATTEMPTS
                )

                time.sleep(delay)

            except (APIConnectionError, APITimeoutError) as error:

                if attempt == MAX_ATTEMPTS - 1:
                    raise GroqHandlerError(
                        "Unable to connect to Groq. "
                        "Please check your internet connection."
                    ) from error

                delay = min(2 ** (attempt + 1), 30)

                logger.warning(
                    "Groq connection issue. "
                    "Retrying in %d seconds.",
                    delay
                )

                time.sleep(delay)

            except APIStatusError as error:

                if error.status_code >= 500:

                    if attempt == MAX_ATTEMPTS - 1:
                        raise GroqHandlerError(
                            "Groq service is temporarily unavailable."
                        ) from error

                    delay = min(2 ** (attempt + 1), 30)

                    logger.warning(
                        "Groq server error. "
                        "Retrying in %d seconds.",
                        delay
                    )

                    time.sleep(delay)

                else:
                    raise GroqHandlerError(
                        f"Groq rejected the request "
                        f"(HTTP {error.status_code})."
                    ) from error

    raise GroqHandlerError(
        "Unable to generate an AI response."
    )
