#!/usr/bin/env python3
"""Demonstration of the structured logging system."""

import os
import sys

# Add the openhands directory to the path
sys.path.insert(0, os.path.dirname(__file__))

from openhands.core.structured_logger import (
    log_agent_action,
    log_llm_call,
    log_tool_call,
)


def demo_tool_call_logging():
    """Demonstrate tool call logging."""
    print('=' * 80)
    print('DEMO: Tool Call Logging')
    print('=' * 80)

    # Example 1: Successful tool call
    print('\n1. Successful command execution:')
    log_tool_call(
        tool_name='CmdRunAction',
        tool_input={'command': 'ls -la /tmp'},
        tool_output={
            'exit_code': 0,
            'output': 'total 0\ndrwxr-xr-x  2 user  wheel  64 Dec  7 12:00 .\ndrwxr-xr-x  3 user  wheel  96 Dec  7 12:00 ..',
        },
        duration_ms=45.3,
    )

    # Example 2: Failed tool call
    print('\n2. Failed command execution:')
    log_tool_call(
        tool_name='CmdRunAction',
        tool_input={'command': 'invalid_command'},
        error='Command not found: invalid_command',
        duration_ms=5.2,
    )

    # Example 3: Tool call with sensitive data (will be redacted)
    print('\n3. Tool call with API key (will be redacted):')
    log_tool_call(
        tool_name='APIRequest',
        tool_input={
            'url': 'https://api.example.com/data',
            'api_key': 'sk-1234567890abcdefghij1234567890',
            'headers': {
                'Authorization': 'Bearer ghp_1234567890abcdefghij1234567890abcdef'
            },
        },
        tool_output={'status': 200, 'data': 'Success'},
        duration_ms=250.7,
    )


def demo_llm_call_logging():
    """Demonstrate LLM call logging."""
    print('\n' + '=' * 80)
    print('DEMO: LLM Call Logging')
    print('=' * 80)

    # Example 1: Successful LLM call
    print('\n1. Successful LLM completion:')
    log_llm_call(
        model='gpt-4',
        prompt='What is the capital of France?',
        response='The capital of France is Paris.',
        cost=0.00015,
        prompt_tokens=12,
        completion_tokens=8,
        total_tokens=20,
        duration_ms=850.5,
    )

    # Example 2: Failed LLM call
    print('\n2. Failed LLM call (rate limit):')
    log_llm_call(
        model='gpt-4',
        prompt='Translate "hello" to Spanish',
        error='Rate limit exceeded. Please retry after 60 seconds.',
        duration_ms=120.3,
    )

    # Example 3: LLM call with message list
    print('\n3. LLM call with message list:')
    messages = [
        {'role': 'system', 'content': 'You are a helpful assistant.'},
        {'role': 'user', 'content': 'What is 2+2?'},
        {'role': 'assistant', 'content': 'The answer is 4.'},
    ]
    log_llm_call(
        model='gpt-3.5-turbo',
        prompt=messages,
        response='4',
        cost=0.00003,
        prompt_tokens=25,
        completion_tokens=3,
        total_tokens=28,
        duration_ms=320.1,
    )

    # Example 4: LLM call with sensitive data in prompt (will be redacted)
    print('\n4. LLM call with sensitive data (will be redacted):')
    log_llm_call(
        model='gpt-4',
        prompt='My OpenAI API key is sk-1234567890abcdefghij and my password is secretPass123',
        response='I cannot help you with sensitive information.',
        cost=0.00012,
        prompt_tokens=20,
        completion_tokens=8,
        total_tokens=28,
        duration_ms=450.0,
    )


def demo_agent_action_logging():
    """Demonstrate agent action logging."""
    print('\n' + '=' * 80)
    print('DEMO: Agent Action Logging')
    print('=' * 80)

    # Example 1: Successful agent action
    print('\n1. Successful agent action:')
    log_agent_action(
        action_type='browse_web',
        action_data={'url': 'https://example.com', 'method': 'GET'},
        result='Page loaded successfully. Found 5 search results.',
    )

    # Example 2: Failed agent action
    print('\n2. Failed agent action:')
    log_agent_action(
        action_type='file_write',
        action_data={'path': '/protected/file.txt', 'content': 'test'},
        error='Permission denied: Cannot write to /protected/file.txt',
    )


def main():
    """Run all demonstrations."""
    print('\n' + '=' * 80)
    print('OpenHands Structured Logging System Demonstration')
    print('=' * 80)
    print('\nThis demonstration shows the structured logging system in action.')
    print('All logs are output in JSON format with automatic sensitive data redaction.')
    print('\nNote: The actual JSON logs are sent to the configured log handler.')
    print('      In production, these would be shipped to a log aggregation service.')

    demo_tool_call_logging()
    demo_llm_call_logging()
    demo_agent_action_logging()

    print('\n' + '=' * 80)
    print('Demonstration Complete!')
    print('=' * 80)
    print('\nKey Features Demonstrated:')
    print('  ✓ Tool call logging with input/output and duration')
    print('  ✓ LLM call logging with tokens, cost, and latency')
    print('  ✓ Agent action logging with results and errors')
    print('  ✓ Automatic sensitive data redaction (API keys, passwords, tokens)')
    print('  ✓ JSON-formatted structured logs')
    print('  ✓ Error vs. success log separation')
    print('\nFor more details, see: AAIW-12_STRUCTURED_LOGGING_SUMMARY.md')
    print()


if __name__ == '__main__':
    main()
