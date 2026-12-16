
import unittest
import httpx

from unittest.mock import patch, MagicMock
from groq import RateLimitError

from backend.groq_handler import (
    generate_response,
    get_retry_delay,
    GroqHandlerError
)


MESSAGES = [
    {
        "role": "user",
        "content": "Return a JSON object."
    }
]


def create_rate_limit_error(seconds=10.695):

    request = httpx.Request(
        "POST",
        "https://api.groq.com/openai/v1/chat/completions"
    )

    response = httpx.Response(
        429,
        request=request
    )

    return RateLimitError(
        f"Rate limit reached. Please try again in {seconds}s.",
        response=response,
        body=None
    )


def create_success_response():

    response = MagicMock()

    response.choices[0].message.content = (
        '{"status": "success"}'
    )

    return response


class TestGroqHandler(unittest.TestCase):

    def test_retry_delay(self):

        error = create_rate_limit_error()

        delay = get_retry_delay(error, 0)

        self.assertAlmostEqual(delay, 11.695)


    @patch.dict(
        "os.environ",
        {"GROQ_API_KEY": "mock-test-key"}
    )
    @patch("backend.groq_handler.Groq")
    def test_successful_response(self, mock_groq):

        client = mock_groq.return_value.__enter__.return_value

        client.chat.completions.create.return_value = (
            create_success_response()
        )

        result = generate_response(MESSAGES)

        self.assertEqual(
            result,
            '{"status": "success"}'
        )

        self.assertEqual(
            client.chat.completions.create.call_count,
            1
        )


    @patch.dict(
        "os.environ",
        {"GROQ_API_KEY": "mock-test-key"}
    )
    @patch("backend.groq_handler.time.sleep")
    @patch("backend.groq_handler.Groq")
    def test_rate_limit_retry(
        self,
        mock_groq,
        mock_sleep
    ):

        client = mock_groq.return_value.__enter__.return_value

        client.chat.completions.create.side_effect = [
            create_rate_limit_error(),
            create_success_response()
        ]

        result = generate_response(MESSAGES)

        self.assertEqual(
            result,
            '{"status": "success"}'
        )

        self.assertEqual(
            client.chat.completions.create.call_count,
            2
        )

        mock_sleep.assert_called_once()

        self.assertAlmostEqual(
            mock_sleep.call_args.args[0],
            11.695
        )


    @patch.dict(
        "os.environ",
        {"GROQ_API_KEY": "mock-test-key"}
    )
    @patch("backend.groq_handler.time.sleep")
    @patch("backend.groq_handler.Groq")
    def test_maximum_retries(
        self,
        mock_groq,
        mock_sleep
    ):

        client = mock_groq.return_value.__enter__.return_value

        client.chat.completions.create.side_effect = (
            create_rate_limit_error()
        )

        with self.assertRaises(GroqHandlerError):

            generate_response(MESSAGES)

        self.assertEqual(
            client.chat.completions.create.call_count,
            5
        )

        self.assertEqual(
            mock_sleep.call_count,
            4
        )


    @patch.dict(
        "os.environ",
        {"GROQ_API_KEY": ""}
    )
    def test_missing_api_key(self):

        with self.assertRaises(GroqHandlerError):

            generate_response(MESSAGES)


    @patch.dict(
        "os.environ",
        {"GROQ_API_KEY": "mock-test-key"}
    )
    @patch("backend.groq_handler.time.sleep")
    @patch("backend.groq_handler.Groq")
    def test_long_quota_wait(
        self,
        mock_groq,
        mock_sleep
    ):

        client = mock_groq.return_value.__enter__.return_value

        client.chat.completions.create.side_effect = (
            create_rate_limit_error(300)
        )

        with self.assertRaises(GroqHandlerError):

            generate_response(MESSAGES)

        mock_sleep.assert_not_called()

        self.assertEqual(
            client.chat.completions.create.call_count,
            1
        )


    @patch.dict(
        "os.environ",
        {"GROQ_API_KEY": "mock-test-key"}
    )
    @patch("backend.groq_handler.Groq")
    def test_empty_response(self, mock_groq):

        client = mock_groq.return_value.__enter__.return_value

        response = MagicMock()

        response.choices[0].message.content = ""

        client.chat.completions.create.return_value = response

        with self.assertRaises(GroqHandlerError):

            generate_response(MESSAGES)


if __name__ == "__main__":

    unittest.main(verbosity=2)
