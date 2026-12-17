
import unittest
import httpx

from types import SimpleNamespace
from unittest.mock import patch
from groq import RateLimitError, APIStatusError

from backend.groq_handler import (
    generate_response,
    get_retry_delay,
    GroqHandlerError,
    MODEL,
    FALLBACK_MODEL
)


MESSAGES = [
    {
        "role": "user",
        "content": "Return a JSON object."
    }
]


def create_rate_limit_error(
    seconds=10.695,
    message=None,
    headers=None
):

    request = httpx.Request(
        "POST",
        "https://api.groq.com/openai/v1/chat/completions"
    )

    response = httpx.Response(
        429,
        request=request,
        headers=headers or {}
    )

    return RateLimitError(
        message or (
            f"Rate limit reached. "
            f"Please try again in {seconds}s."
        ),
        response=response,
        body=None
    )


def create_success_response(
    content='{"status": "success"}'
):

    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=content
                )
            )
        ]
    )


class TestGroqHandler(unittest.TestCase):

    def setUp(self):

        env_patch = patch.dict(
            "os.environ",
            {"GROQ_API_KEY": "mock-test-key"}
        )

        groq_patch = patch(
            "backend.groq_handler.Groq"
        )

        sleep_patch = patch(
            "backend.groq_handler.time.sleep"
        )

        env_patch.start()

        self.mock_groq = groq_patch.start()

        self.mock_sleep = sleep_patch.start()

        self.addCleanup(env_patch.stop)
        self.addCleanup(groq_patch.stop)
        self.addCleanup(sleep_patch.stop)

        self.client = (
            self.mock_groq.return_value
            .__enter__.return_value
        )

        self.create = (
            self.client.chat.completions.create
        )

    def called_models(self):

        return [
            call.kwargs["model"]
            for call in self.create.call_args_list
        ]

    # TEST 1: Retry delay

    def test_retry_delay(self):

        error = create_rate_limit_error()

        delay = get_retry_delay(error, 0)

        self.assertAlmostEqual(delay, 11.695)

    # TEST 2: Compound retry duration

    def test_compound_retry_delay(self):

        error = create_rate_limit_error(
            message="Please try again in 2m30s."
        )

        self.assertAlmostEqual(
            get_retry_delay(error, 0),
            151.0
        )

    # TEST 3: Retry-after header

    def test_retry_after_header(self):

        error = create_rate_limit_error(
            headers={"retry-after": "15"}
        )

        self.assertAlmostEqual(
            get_retry_delay(error, 0),
            16.0
        )

    # TEST 4: Primary model success

    def test_successful_response(self):

        self.create.return_value = (
            create_success_response()
        )

        result = generate_response(MESSAGES)

        self.assertEqual(
            result,
            '{"status": "success"}'
        )

        self.assertEqual(
            self.called_models(),
            [MODEL]
        )

        self.mock_sleep.assert_not_called()

    # TEST 5: Short rate limit retry

    def test_rate_limit_retry(self):

        self.create.side_effect = [
            create_rate_limit_error(),
            create_success_response()
        ]

        result = generate_response(MESSAGES)

        self.assertEqual(
            result,
            '{"status": "success"}'
        )

        self.assertEqual(
            self.called_models(),
            [MODEL, MODEL]
        )

        self.mock_sleep.assert_called_once()

        self.assertAlmostEqual(
            self.mock_sleep.call_args.args[0],
            11.695
        )

    # TEST 6: Maximum retries for both models

    def test_maximum_retries(self):

        self.create.side_effect = (
            create_rate_limit_error()
        )

        with self.assertRaises(GroqHandlerError):

            generate_response(MESSAGES)

        self.assertEqual(
            self.create.call_count,
            10
        )

        self.assertEqual(
            self.called_models(),
            [MODEL] * 5 + [FALLBACK_MODEL] * 5
        )

        self.assertEqual(
            self.mock_sleep.call_count,
            8
        )

    # TEST 7: Missing API key

    def test_missing_api_key(self):

        with patch.dict(
            "os.environ",
            {"GROQ_API_KEY": ""}
        ):

            with self.assertRaises(GroqHandlerError):

                generate_response(MESSAGES)

        self.create.assert_not_called()

    # TEST 8: Immediate fallback for long quota wait

    def test_long_quota_wait(self):

        self.create.side_effect = [
            create_rate_limit_error(300),
            create_success_response()
        ]

        result = generate_response(MESSAGES)

        self.assertEqual(
            result,
            '{"status": "success"}'
        )

        self.assertEqual(
            self.called_models(),
            [MODEL, FALLBACK_MODEL]
        )

        self.mock_sleep.assert_not_called()

    # TEST 9: Both models quota exhausted

    def test_both_models_quota_exhausted(self):

        self.create.side_effect = [
            create_rate_limit_error(300),
            create_rate_limit_error(600)
        ]

        with self.assertRaisesRegex(
            GroqHandlerError,
            "Both primary and fallback models"
        ):

            generate_response(MESSAGES)

        self.assertEqual(
            self.called_models(),
            [MODEL, FALLBACK_MODEL]
        )

        self.mock_sleep.assert_not_called()

    # TEST 10: Fallback after primary retries

    def test_fallback_after_primary_retries(self):

        self.create.side_effect = [
            create_rate_limit_error()
            for _ in range(5)
        ] + [
            create_success_response()
        ]

        result = generate_response(MESSAGES)

        self.assertEqual(
            result,
            '{"status": "success"}'
        )

        self.assertEqual(
            self.called_models(),
            [MODEL] * 5 + [FALLBACK_MODEL]
        )

        self.assertEqual(
            self.mock_sleep.call_count,
            4
        )

    # TEST 11: Fallback model can also retry

    def test_fallback_model_retry(self):

        self.create.side_effect = [
            create_rate_limit_error(300),
            create_rate_limit_error(),
            create_success_response()
        ]

        result = generate_response(MESSAGES)

        self.assertEqual(
            result,
            '{"status": "success"}'
        )

        self.assertEqual(
            self.called_models(),
            [MODEL, FALLBACK_MODEL, FALLBACK_MODEL]
        )

        self.mock_sleep.assert_called_once()

    # TEST 12: Empty response

    def test_empty_response(self):

        self.create.return_value = (
            create_success_response("")
        )

        with self.assertRaises(GroqHandlerError):

            generate_response(MESSAGES)

        self.assertEqual(
            self.called_models(),
            [MODEL]
        )

    # TEST 13: No response choices

    def test_no_response_choices(self):

        self.create.return_value = (
            SimpleNamespace(choices=[])
        )

        with self.assertRaises(GroqHandlerError):

            generate_response(MESSAGES)

        self.assertEqual(
            self.called_models(),
            [MODEL]
        )

    # TEST 14: Invalid messages

    def test_invalid_messages(self):

        with self.assertRaises(ValueError):

            generate_response([])

        self.create.assert_not_called()

    # TEST 15: Invalid token limit

    def test_invalid_token_limit(self):

        with self.assertRaises(ValueError):

            generate_response(
                MESSAGES,
                max_completion_tokens=0
            )

        self.create.assert_not_called()

    # TEST 16: Authentication error must not fallback

    def test_authentication_error_no_fallback(self):

        request = httpx.Request(
            "POST",
            "https://api.groq.com/openai/v1/chat/completions"
        )

        response = httpx.Response(
            401,
            request=request
        )

        self.create.side_effect = APIStatusError(
            "Invalid API key",
            response=response,
            body=None
        )

        with self.assertRaises(GroqHandlerError):

            generate_response(MESSAGES)

        self.assertEqual(
            self.called_models(),
            [MODEL]
        )

        self.mock_sleep.assert_not_called()

    # TEST 17: Preserve request parameters on fallback

    def test_fallback_preserves_parameters(self):

        self.create.side_effect = [
            create_rate_limit_error(300),
            create_success_response()
        ]

        generate_response(
            MESSAGES,
            temperature=0.1,
            max_completion_tokens=2048
        )

        for call in self.create.call_args_list:

            self.assertEqual(
                call.kwargs["messages"],
                MESSAGES
            )

            self.assertEqual(
                call.kwargs["temperature"],
                0.1
            )

            self.assertEqual(
                call.kwargs["max_completion_tokens"],
                2048
            )

            self.assertEqual(
                call.kwargs["response_format"],
                {"type": "json_object"}
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)
