"""Structured logging system for OpenHands using structlog.

This module provides structured logging capabilities with JSON formatting,
automatic sensitive data redaction, and specialized loggers for tracking
tool calls and LLM interactions.
"""

import re
from typing import Any

import structlog
from structlog.processors import JSONRenderer, TimeStamper, add_log_level

# Patterns for sensitive data detection
SENSITIVE_PATTERNS = [
    # GitHub tokens (check this first as it's most specific)
    (r"(gh[ps]_[A-Za-z0-9_]{36,})", r"***REDACTED_GITHUB_TOKEN***"),
    # API Keys - match "sk-" prefix and similar patterns
    (
        r'(api[_-]?key|apikey)[\s]*[=:][\s]*["\']?([A-Za-z0-9_\-]{20,})["\']?',
        r"\1=***REDACTED***",
    ),
    (
        r'(OPENAI_API_KEY|ANTHROPIC_API_KEY|AZURE_API_KEY|GITHUB_TOKEN|JIRA_TOKEN)[\s]*[=:][\s]*["\']?([A-Za-z0-9_\-]{10,})["\']?',
        r"\1=***REDACTED***",
    ),
    (r"(sk-[A-Za-z0-9_\-]{20,})", r"***REDACTED_API_KEY***"),
    # Tokens
    (
        r'(token|bearer|auth)[\s]*[=:][\s]*["\']?([A-Za-z0-9_\-\.]{20,})["\']?',
        r"\1=***REDACTED***",
    ),
    # Passwords
    (
        r'(password|passwd|pwd)[\s]*[=:][\s]*["\']?([^\s"\']{8,})["\']?',
        r"\1=***REDACTED***",
    ),
    # AWS Keys
    (
        r'(aws[_-]?secret[_-]?access[_-]?key)[\s]*[=:][\s]*["\']?([A-Za-z0-9/+=]{40})["\']?',
        r"\1=***REDACTED***",
    ),
    (
        r'(aws[_-]?access[_-]?key[_-]?id)[\s]*[=:][\s]*["\']?([A-Z0-9]{20})["\']?',
        r"\1=***REDACTED***",
    ),
    # Generic secrets in JSON/dict format
    (
        r'"(secret|key|token|password)"[\s]*:[\s]*"([^"]{8,})"',
        r'"\1": "***REDACTED***"',
    ),
]


# Sensitive key names that should have their values redacted
SENSITIVE_KEYS = {
    "api_key",
    "apikey",
    "api-key",
    "secret",
    "secret_key",
    "secret-key",
    "password",
    "passwd",
    "pwd",
    "token",
    "auth_token",
    "auth-token",
    "access_key",
    "access-key",
    "private_key",
    "private-key",
}


def redact_sensitive_data(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Processor to redact sensitive data from log events.

    Args:
        logger: The logger instance (required by structlog processor signature)
        method_name: The log method name (required by structlog processor signature)
        event_dict: The log event dictionary

    Returns:
        The event dict with sensitive data redacted
    """
    # Redact sensitive data from the event message
    if "event" in event_dict and isinstance(event_dict["event"], str):
        for pattern, replacement in SENSITIVE_PATTERNS:
            event_dict["event"] = re.sub(
                pattern, replacement, event_dict["event"], flags=re.IGNORECASE
            )

    # Recursively redact from nested dictionaries and strings
    for key, value in event_dict.items():
        # Check if the key name itself indicates sensitive data
        if isinstance(value, str) and key.lower() in SENSITIVE_KEYS:
            event_dict[key] = "***REDACTED***"
        elif isinstance(value, str):
            redacted_value = value
            for pattern, replacement in SENSITIVE_PATTERNS:
                redacted_value = re.sub(
                    pattern, replacement, redacted_value, flags=re.IGNORECASE
                )
            event_dict[key] = redacted_value
        elif isinstance(value, dict):
            event_dict[key] = redact_sensitive_data(logger, method_name, value)
        elif isinstance(value, list):
            event_dict[key] = [
                redact_sensitive_data(logger, method_name, item)
                if isinstance(item, dict)
                else item
                for item in value
            ]

    return event_dict


def configure_structured_logging() -> None:
    """Configure structlog with JSON formatting and sensitive data redaction."""
    structlog.configure(
        processors=[
            add_log_level,
            TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            redact_sensitive_data,
            JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


# Configure structured logging on module import
configure_structured_logging()


def get_structured_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Get a structured logger instance.

    Args:
        name: The name of the logger

    Returns:
        A bound structlog logger instance
    """
    return structlog.get_logger(name)


# Specialized loggers for different components
tool_logger = get_structured_logger("openhands.tools")
llm_logger = get_structured_logger("openhands.llm")
agent_logger = get_structured_logger("openhands.agent")


def log_tool_call(
    tool_name: str,
    tool_input: dict[str, Any],
    tool_output: Any = None,
    error: str | None = None,
    duration_ms: float | None = None,
) -> None:
    """Log a tool call with structured data.

    Args:
        tool_name: The name of the tool being called
        tool_input: The input arguments to the tool
        tool_output: The output from the tool (optional)
        error: Error message if the tool call failed (optional)
        duration_ms: Duration of the tool call in milliseconds (optional)
    """
    log_data = {
        "event": "tool_call",
        "tool_name": tool_name,
        "tool_input": tool_input,
    }

    if tool_output is not None:
        log_data["tool_output"] = tool_output

    if error is not None:
        log_data["error"] = error
        tool_logger.error(**log_data)
    else:
        if duration_ms is not None:
            log_data["duration_ms"] = duration_ms
        tool_logger.info(**log_data)


def log_llm_call(
    model: str,
    prompt: str | list[dict[str, Any]],
    response: str | dict[str, Any] | None = None,
    error: str | None = None,
    cost: float | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    total_tokens: int | None = None,
    duration_ms: float | None = None,
) -> None:
    """Log an LLM call with structured data.

    Args:
        model: The model name/identifier
        prompt: The prompt sent to the LLM (string or message list)
        response: The response from the LLM (optional)
        error: Error message if the LLM call failed (optional)
        cost: Cost of the LLM call in dollars (optional)
        prompt_tokens: Number of tokens in the prompt (optional)
        completion_tokens: Number of tokens in the completion (optional)
        total_tokens: Total number of tokens used (optional)
        duration_ms: Duration of the LLM call in milliseconds (optional)
    """
    log_data = {
        "event": "llm_call",
        "model": model,
    }

    # Include prompt/response with size limits to avoid huge logs
    if isinstance(prompt, str):
        log_data["prompt"] = prompt[:1000] + "..." if len(prompt) > 1000 else prompt
    else:
        log_data["prompt_messages_count"] = (
            len(prompt) if isinstance(prompt, list) else 0
        )

    if response is not None:
        if isinstance(response, str):
            log_data["response"] = (
                response[:1000] + "..." if len(response) > 1000 else response
            )
        else:
            log_data["response"] = str(response)[:1000]

    # Add token and cost metrics
    if cost is not None:
        log_data["cost_usd"] = cost
    if prompt_tokens is not None:
        log_data["prompt_tokens"] = prompt_tokens
    if completion_tokens is not None:
        log_data["completion_tokens"] = completion_tokens
    if total_tokens is not None:
        log_data["total_tokens"] = total_tokens
    if duration_ms is not None:
        log_data["duration_ms"] = duration_ms

    if error is not None:
        log_data["error"] = error
        llm_logger.error(**log_data)
    else:
        llm_logger.info(**log_data)


def log_agent_action(
    action_type: str,
    action_data: dict[str, Any],
    result: str | None = None,
    error: str | None = None,
) -> None:
    """Log an agent action with structured data.

    Args:
        action_type: The type of action being performed
        action_data: Data associated with the action
        result: Result of the action (optional)
        error: Error message if the action failed (optional)
    """
    log_data = {
        "event": "agent_action",
        "action_type": action_type,
        "action_data": action_data,
    }

    if result is not None:
        log_data["result"] = result

    if error is not None:
        log_data["error"] = error
        agent_logger.error(**log_data)
    else:
        agent_logger.info(**log_data)
