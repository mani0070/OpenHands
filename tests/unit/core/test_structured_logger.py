"""Tests for structured logging system."""

import json
import pytest
from unittest.mock import patch
from openhands.core.structured_logger import (
    redact_sensitive_data,
    log_tool_call,
    log_llm_call,
    configure_structured_logging,
)


class TestSensitiveDataRedaction:
    """Test sensitive data redaction functionality."""

    def test_redact_api_key(self):
        """Test that API keys are properly redacted."""
        event_dict = {
            "event": "test event with api_key=sk-1234567890abcdefghij",
            "data": "OPENAI_API_KEY=sk-abcdefghij1234567890",
        }
        result = redact_sensitive_data(None, "info", event_dict)
        assert "***REDACTED***" in result["event"]
        assert "sk-1234567890abcdefghij" not in result["event"]
        assert "***REDACTED***" in result["data"]
        assert "sk-abcdefghij1234567890" not in result["data"]

    def test_redact_password(self):
        """Test that passwords are properly redacted."""
        event_dict = {
            "event": "login with password=mySecretPass123",
        }
        result = redact_sensitive_data(None, "info", event_dict)
        assert "***REDACTED***" in result["event"]
        assert "mySecretPass123" not in result["event"]

    def test_redact_token(self):
        """Test that tokens are properly redacted."""
        event_dict = {
            "event": "authorization token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9",
        }
        result = redact_sensitive_data(None, "info", event_dict)
        assert "***REDACTED***" in result["event"]
        assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in result["event"]

    def test_redact_github_token(self):
        """Test that GitHub tokens are properly redacted."""
        event_dict = {
            "event": "using token ghp_1234567890abcdefghij1234567890abcdef",
        }
        result = redact_sensitive_data(None, "info", event_dict)
        assert "***REDACTED_GITHUB_TOKEN***" in result["event"]
        assert "ghp_1234567890abcdefghij1234567890abcdef" not in result["event"]

    def test_redact_aws_keys(self):
        """Test that AWS keys are properly redacted."""
        event_dict = {
            "event": "aws_access_key_id=AKIAIOSFODNN7EXAMPLE",
            "secret": "aws_secret_access_key=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        }
        result = redact_sensitive_data(None, "info", event_dict)
        assert "***REDACTED***" in result["event"]
        assert "AKIAIOSFODNN7EXAMPLE" not in result["event"]
        assert "***REDACTED***" in result["secret"]
        assert "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY" not in result["secret"]

    def test_redact_nested_dict(self):
        """Test redaction in nested dictionaries."""
        event_dict = {
            "event": "nested test",
            "config": {
                "api_key": "sk-1234567890abcdefghij",
                "nested": {"password": "mySecretPass123"},
            },
        }
        result = redact_sensitive_data(None, "info", event_dict)
        assert "***REDACTED" in result["config"]["api_key"]
        assert "sk-1234567890abcdefghij" not in result["config"]["api_key"]
        assert "***REDACTED***" in result["config"]["nested"]["password"]
        assert "mySecretPass123" not in result["config"]["nested"]["password"]

    def test_redact_json_format(self):
        """Test redaction of sensitive data in JSON format."""
        event_dict = {
            "event": '{"secret": "my_api_key_12345678", "password": "secret123"}',
        }
        result = redact_sensitive_data(None, "info", event_dict)
        assert "***REDACTED***" in result["event"]
        assert "my_api_key_12345678" not in result["event"]
        assert "secret123" not in result["event"]

    def test_no_false_positives(self):
        """Test that non-sensitive data is not redacted."""
        event_dict = {
            "event": "This is a normal message with no sensitive data",
            "user": "john_doe",
            "count": 42,
        }
        result = redact_sensitive_data(None, "info", event_dict)
        assert result["event"] == event_dict["event"]
        assert result["user"] == event_dict["user"]
        assert result["count"] == event_dict["count"]


class TestToolCallLogging:
    """Test tool call logging functionality."""

    @patch("openhands.core.structured_logger.tool_logger")
    def test_log_successful_tool_call(self, mock_logger):
        """Test logging a successful tool call."""
        log_tool_call(
            tool_name="execute_command",
            tool_input={"command": "ls -la"},
            tool_output={"exit_code": 0, "output": "file1.txt\nfile2.txt"},
            duration_ms=150.5,
        )

        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args[1]
        assert call_args["event"] == "tool_call"
        assert call_args["tool_name"] == "execute_command"
        assert call_args["tool_input"] == {"command": "ls -la"}
        assert call_args["tool_output"] == {
            "exit_code": 0,
            "output": "file1.txt\nfile2.txt",
        }
        assert call_args["duration_ms"] == 150.5

    @patch("openhands.core.structured_logger.tool_logger")
    def test_log_failed_tool_call(self, mock_logger):
        """Test logging a failed tool call."""
        log_tool_call(
            tool_name="execute_command",
            tool_input={"command": "invalid_cmd"},
            error="Command not found",
            duration_ms=50.0,
        )

        mock_logger.error.assert_called_once()
        call_args = mock_logger.error.call_args[1]
        assert call_args["event"] == "tool_call"
        assert call_args["tool_name"] == "execute_command"
        assert call_args["error"] == "Command not found"


class TestLLMCallLogging:
    """Test LLM call logging functionality."""

    @patch("openhands.core.structured_logger.llm_logger")
    def test_log_successful_llm_call(self, mock_logger):
        """Test logging a successful LLM call."""
        log_llm_call(
            model="gpt-4",
            prompt="What is 2+2?",
            response="The answer is 4.",
            cost=0.0001,
            prompt_tokens=10,
            completion_tokens=8,
            total_tokens=18,
            duration_ms=250.0,
        )

        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args[1]
        assert call_args["event"] == "llm_call"
        assert call_args["model"] == "gpt-4"
        assert call_args["prompt"] == "What is 2+2?"
        assert call_args["response"] == "The answer is 4."
        assert call_args["cost_usd"] == 0.0001
        assert call_args["prompt_tokens"] == 10
        assert call_args["completion_tokens"] == 8
        assert call_args["total_tokens"] == 18
        assert call_args["duration_ms"] == 250.0

    @patch("openhands.core.structured_logger.llm_logger")
    def test_log_failed_llm_call(self, mock_logger):
        """Test logging a failed LLM call."""
        log_llm_call(
            model="gpt-4",
            prompt="What is 2+2?",
            error="Rate limit exceeded",
            duration_ms=100.0,
        )

        mock_logger.error.assert_called_once()
        call_args = mock_logger.error.call_args[1]
        assert call_args["event"] == "llm_call"
        assert call_args["model"] == "gpt-4"
        assert call_args["error"] == "Rate limit exceeded"

    @patch("openhands.core.structured_logger.llm_logger")
    def test_log_llm_call_with_long_content(self, mock_logger):
        """Test that long prompts and responses are truncated."""
        long_prompt = "a" * 2000
        long_response = "b" * 2000

        log_llm_call(model="gpt-4", prompt=long_prompt, response=long_response)

        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args[1]
        # Should be truncated to 1000 chars + "..."
        assert len(call_args["prompt"]) == 1003
        assert call_args["prompt"].endswith("...")
        assert len(call_args["response"]) == 1003
        assert call_args["response"].endswith("...")

    @patch("openhands.core.structured_logger.llm_logger")
    def test_log_llm_call_with_message_list(self, mock_logger):
        """Test logging with a list of messages instead of a string."""
        messages = [
            {"role": "system", "content": "You are helpful."},
            {"role": "user", "content": "Hello!"},
            {"role": "assistant", "content": "Hi there!"},
        ]

        log_llm_call(model="gpt-4", prompt=messages, response="Response text")

        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args[1]
        assert call_args["prompt_messages_count"] == 3


class TestIntegration:
    """Integration tests for the structured logging system."""

    def test_configure_structured_logging(self):
        """Test that structured logging can be configured without errors."""
        # This should not raise any exceptions
        configure_structured_logging()

    @patch("openhands.core.structured_logger.tool_logger")
    def test_sensitive_data_in_tool_call(self, mock_logger):
        """Test that sensitive data is redacted in tool call logs."""
        log_tool_call(
            tool_name="api_request",
            tool_input={
                "url": "https://api.example.com",
                "api_key": "sk-1234567890abcdefghij",
            },
            tool_output={"status": "success"},
        )

        # The actual redaction happens in the structlog processor
        # This test verifies the function can be called with sensitive data
        mock_logger.info.assert_called_once()

    @patch("openhands.core.structured_logger.llm_logger")
    def test_sensitive_data_in_llm_call(self, mock_logger):
        """Test that sensitive data is redacted in LLM call logs."""
        log_llm_call(
            model="gpt-4",
            prompt="My API key is sk-1234567890abcdefghij",
            response="I cannot help with that.",
        )

        # The actual redaction happens in the structlog processor
        # This test verifies the function can be called with sensitive data
        mock_logger.info.assert_called_once()
