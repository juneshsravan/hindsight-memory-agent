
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


# ==========================================
# MODEL CONFIGURATION
# ==========================================

MODEL = "openai/gpt-oss-120b"

FALLBACK_MODEL = "openai/gpt-oss-20b"

MAX_ATTEMPTS = 5

MAX_WAIT_SECONDS = 120

logger = logging.getLogger(__name__)


# ==========================================
# CUSTOM ERRORS
# ==========================================


class GroqHandlerError(RuntimeError):
    """Raised when the AI service cannot complete a request."""
    pass


class GroqQuotaError(GroqHandlerError):
    """Raised when a model's rate limit prevents completion."""
    pass


# ==========================================
# RETRY DELAY CALCULATION
# ==========================================


def get_retry_delay(error, attempt):

    response = getattr(error, "response", None)

    if response is not None:

        retry_after = response.headers.get("retry-after")

        if retry_after:

            try:

                return max(
                    1.0,
                    float(retry_after) + 1
                )

            except ValueError:

                pass

    message = str(error)

    match = re.search(
        r"try again in\s+((?:\d+(?:\.\d+)?\s*(?:ms|h|m|s)\s*)+)",
        message,
        re.IGNORECASE
    )

    if match:

        durations = re.findall(
            r"(\d+(?:\.\d+)?)\s*(ms|h|m|s)",
            match.group(1),
            re.IGNORECASE
        )

        multipliers = {
            "ms": 0.001,
            "s": 1,
            "m": 60,
            "h": 3600
        }

        total_seconds = sum(
            float(duration) * multipliers[unit.lower()]
            for duration, unit in durations
        )

        return max(
            1.0,
            total_seconds + 1
        )

    return min(
        5 * (2 ** attempt),
        60
    )


# ==========================================
# INDIVIDUAL MODEL REQUEST
# ==========================================


def request_model(
    client,
    model,
    messages,
    temperature,
    max_completion_tokens
):

    for attempt in range(MAX_ATTEMPTS):

        try:

            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_completion_tokens=max_completion_tokens,
                response_format={
                    "type": "json_object"
                }
            )

            if not response.choices:

                raise GroqHandlerError(
                    "Groq returned no response choices."
                )

            content = response.choices[0].message.content

            if not content or not content.strip():

                raise GroqHandlerError(
                    "Groq returned an empty response."
                )

            logger.info(
                "AI response generated using %s.",
                model
            )

            return content

        # ----------------------------------
        # RATE LIMIT HANDLING
        # ----------------------------------

        except RateLimitError as error:

            if attempt == MAX_ATTEMPTS - 1:

                raise GroqQuotaError(
                    f"Rate limit exceeded for {model} "
                    "after multiple attempts."
                ) from error

            delay = get_retry_delay(
                error,
                attempt
            )

            if delay > MAX_WAIT_SECONDS:

                raise GroqQuotaError(
                    f"Quota for {model} requires a "
                    "longer waiting period."
                ) from error

            logger.warning(
                "Groq rate limit reached for %s. "
                "Retrying in %.2f seconds (%d/%d).",
                model,
                delay,
                attempt + 2,
                MAX_ATTEMPTS
            )

            time.sleep(delay)

        # ----------------------------------
        # CONNECTION ERROR HANDLING
        # ----------------------------------

        except (
            APIConnectionError,
            APITimeoutError
        ) as error:

            if attempt == MAX_ATTEMPTS - 1:

                raise GroqHandlerError(
                    "Unable to connect to Groq. "
                    "Please check your internet connection."
                ) from error

            delay = min(
                2 ** (attempt + 1),
                30
            )

            logger.warning(
                "Groq connection issue. "
                "Retrying in %d seconds.",
                delay
            )

            time.sleep(delay)

        # ----------------------------------
        # API ERROR HANDLING
        # ----------------------------------

        except APIStatusError as error:

            if error.status_code >= 500:

                if attempt == MAX_ATTEMPTS - 1:

                    raise GroqHandlerError(
                        "Groq service is temporarily unavailable."
                    ) from error

                delay = min(
                    2 ** (attempt + 1),
                    30
                )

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


# ==========================================
# MAIN AI GENERATION FUNCTION
# ==========================================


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

        raise ValueError(
            "Messages must be a non-empty list."
        )

    if (
        type(max_completion_tokens) is not int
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

        # ----------------------------------
        # PRIMARY MODEL
        # ----------------------------------

        try:

            return request_model(
                client=client,
                model=MODEL,
                messages=messages,
                temperature=temperature,
                max_completion_tokens=max_completion_tokens
            )

        except GroqQuotaError:

            logger.warning(
                "Primary model quota unavailable. "
                "Switching from %s to %s.",
                MODEL,
                FALLBACK_MODEL
            )

        # ----------------------------------
        # FALLBACK MODEL
        # ----------------------------------

        try:

            return request_model(
                client=client,
                model=FALLBACK_MODEL,
                messages=messages,
                temperature=temperature,
                max_completion_tokens=max_completion_tokens
            )

        except GroqQuotaError as error:

            raise GroqHandlerError(
                "Both primary and fallback models "
                "have reached their rate limits. "
                "Please try again later."
            ) from error
