"""Unit tests for task classifier."""

import pytest

from openhands.core.message import Message, TextContent, ImageContent
from openhands.llm.router.task_classifier import TaskClassifier, TaskType


def create_message(content: str, role: str = 'user') -> Message:
    """Helper to create a Message with text content."""
    return Message(role=role, content=[TextContent(text=content)])


class TestTaskClassifier:
    """Test suite for TaskClassifier."""

    def test_empty_messages(self):
        """Test classification with empty message list."""
        result = TaskClassifier.classify([])
        assert result == TaskType.SIMPLE_QUERY

    def test_planning_keywords(self):
        """Test classification of planning-related messages."""
        test_cases = [
            "Let's plan the architecture for this system",
            "I need help designing the overall structure",
            "Can you outline an approach for solving this?",
            "What's the best strategy for implementing this feature?",
            "Help me create a roadmap for this project",
            "Design a high-level workflow for the data pipeline",
        ]

        for content in test_cases:
            msg = create_message(content)
            result = TaskClassifier.classify([msg])
            assert result == TaskType.PLANNING, f"Failed for: {content}"

    def test_code_generation_keywords(self):
        """Test classification of code generation messages."""
        test_cases = [
            "Implement a function to sort the array",
            "Write a class for handling user authentication",
            "Create a method that validates email addresses",
            "Debug this function - it's not working correctly",
            "Refactor this code to improve performance",
            "Build an API endpoint for fetching user data",
            "Develop a script to automate the deployment",
        ]

        for content in test_cases:
            msg = create_message(content)
            result = TaskClassifier.classify([msg])
            assert result == TaskType.CODE_GENERATION, f"Failed for: {content}"

    def test_code_patterns(self):
        """Test classification based on code patterns."""
        test_cases = [
            "Here's some code:\n```python\ndef hello():\n    print('world')\n```",
            "I have this function:\ndef calculate(x, y):\n    return x + y",
            "This class is broken:\nclass MyClass:\n    pass",
            "import numpy as np\nimport pandas as pd",
            "function myFunc() {\n    console.log('test');\n}",
            "public class Test {\n    private int value;\n}",
        ]

        for content in test_cases:
            msg = create_message(content)
            result = TaskClassifier.classify([msg])
            assert result == TaskType.CODE_GENERATION, f"Failed for: {content}"

    def test_simple_query_patterns(self):
        """Test classification of simple queries."""
        test_cases = [
            "What is the current date?",
            "How do I install Python?",
            "Where is the config file?",
            "Can you help me?",
            "Tell me about this project",
            "Explain what this does",
            "List all the features",
            "Show me the options",
        ]

        for content in test_cases:
            msg = create_message(content)
            result = TaskClassifier.classify([msg])
            assert result == TaskType.SIMPLE_QUERY, f"Failed for: {content}"

    def test_short_messages_default_to_simple(self):
        """Test that short ambiguous messages default to simple query."""
        test_cases = [
            "Hello",
            "Yes",
            "No thanks",
            "Ok",
            "Help",
        ]

        for content in test_cases:
            msg = create_message(content)
            result = TaskClassifier.classify([msg])
            assert result == TaskType.SIMPLE_QUERY, f"Failed for: {content}"

    def test_long_messages_suggest_planning(self):
        """Test that very long messages without code suggest planning."""
        long_content = (
            "I need to understand the overall approach for building a distributed "
            "system that can handle millions of concurrent users. We need to consider "
            "scalability, reliability, and maintainability. The system should include "
            "load balancing, caching layers, database sharding, and message queues. "
            "What would be the best architectural pattern to use here?"
        )
        msg = create_message(long_content)
        result = TaskClassifier.classify([msg])
        assert result == TaskType.PLANNING

    def test_mixed_keywords_planning_wins(self):
        """Test that when both planning and code keywords exist with equal scores, planning wins."""
        content = "Plan the overall design and strategy for this project"
        msg = create_message(content)
        result = TaskClassifier.classify([msg])
        assert result == TaskType.PLANNING

    def test_code_keywords_dominate(self):
        """Test that multiple code keywords lead to code classification."""
        content = "Implement, debug, and refactor the authentication module"
        msg = create_message(content)
        result = TaskClassifier.classify([msg])
        assert result == TaskType.CODE_GENERATION

    def test_multipart_content(self):
        """Test classification with multipart content (text and images)."""
        # Simulate multipart content structure
        msg = Message(
            role='user',
            content=[
                TextContent(text='Implement a function to process this image'),
                ImageContent(image_urls=['http://example.com/img.png']),
            ],
        )
        result = TaskClassifier.classify([msg])
        assert result == TaskType.CODE_GENERATION

    def test_no_content_attribute(self):
        """Test handling of messages without content attribute."""
        msg = Message(role='user')
        # Message without content should default to simple query
        result = TaskClassifier.classify([msg])
        assert result == TaskType.SIMPLE_QUERY

    def test_multiple_messages_uses_last(self):
        """Test that classification uses the last message in the list."""
        messages = [
            create_message('What is the time?'),
            create_message('The time is 2:00 PM', role='assistant'),
            create_message('Implement a sorting algorithm'),
        ]
        result = TaskClassifier.classify(messages)
        assert result == TaskType.CODE_GENERATION

    def test_case_insensitive_classification(self):
        """Test that classification is case-insensitive."""
        test_cases = [
            ("IMPLEMENT A FUNCTION", TaskType.CODE_GENERATION),
            ("Plan The Architecture", TaskType.PLANNING),
            ("what is the date?", TaskType.SIMPLE_QUERY),
        ]

        for content, expected in test_cases:
            msg = create_message(content)
            result = TaskClassifier.classify([msg])
            assert result == expected, f"Failed for: {content}"

    def test_count_keyword_matches(self):
        """Test the keyword counting helper method."""
        content = "implement write create function"
        count = TaskClassifier._count_keyword_matches(
            content, TaskClassifier.CODE_KEYWORDS
        )
        assert count >= 4  # Should match: implement, write, create, function

    def test_contains_code_patterns(self):
        """Test the code pattern detection helper method."""
        assert TaskClassifier._contains_code_patterns("```python\ncode\n```")
        assert TaskClassifier._contains_code_patterns("def my_function():")
        assert TaskClassifier._contains_code_patterns("class MyClass:")
        assert TaskClassifier._contains_code_patterns("import os")
        assert not TaskClassifier._contains_code_patterns("This is plain text")

    def test_is_simple_query(self):
        """Test the simple query detection helper method."""
        assert TaskClassifier._is_simple_query("what is this?", 14)
        assert TaskClassifier._is_simple_query("help", 4)
        assert TaskClassifier._is_simple_query("how do i do this?", 17)
        assert not TaskClassifier._is_simple_query(
            "implement a complex algorithm with multiple steps", 100
        )

    def test_edge_case_only_code_block(self):
        """Test message that is only a code block."""
        content = "```\nprint('hello')\n```"
        msg = create_message(content)
        result = TaskClassifier.classify([msg])
        assert result == TaskType.CODE_GENERATION

    def test_edge_case_question_about_code(self):
        """Test question about code should be code generation."""
        content = "How do I implement a binary search tree in Python?"
        msg = create_message(content)
        result = TaskClassifier.classify([msg])
        assert result == TaskType.CODE_GENERATION

    def test_edge_case_architectural_question(self):
        """Test architectural questions should be planning."""
        content = "What architecture should I use for a microservices system?"
        msg = create_message(content)
        result = TaskClassifier.classify([msg])
        assert result == TaskType.PLANNING


# Additional test for integration scenarios
class TestTaskClassifierIntegration:
    """Integration tests for task classifier in realistic scenarios."""

    def test_realistic_planning_scenario(self):
        """Test realistic planning conversation."""
        messages = [
            create_message(
                "I'm building a new e-commerce platform and need to plan the "
                "overall architecture. We need to handle user authentication, "
                "product catalog, shopping cart, payment processing, and order "
                "management. What's the best approach to structure this?"
            )
        ]
        result = TaskClassifier.classify(messages)
        assert result == TaskType.PLANNING

    def test_realistic_code_scenario(self):
        """Test realistic code generation conversation."""
        messages = [
            create_message(
                "Can you implement a function that validates credit card numbers "
                "using the Luhn algorithm? It should return True for valid cards "
                "and False otherwise."
            )
        ]
        result = TaskClassifier.classify(messages)
        assert result == TaskType.CODE_GENERATION

    def test_realistic_simple_scenario(self):
        """Test realistic simple query conversation."""
        messages = [
            create_message('What version of Python is required for this project?')
        ]
        result = TaskClassifier.classify(messages)
        assert result == TaskType.SIMPLE_QUERY

    def test_conversation_context_switch(self):
        """Test that classification adapts to context switches in conversation."""
        # Start with planning
        messages = [
            create_message('Help me plan the database schema'),
        ]
        assert TaskClassifier.classify(messages) == TaskType.PLANNING

        # Switch to code
        messages.append(
            create_message('Here is a suggested schema...', role='assistant')
        )
        messages.append(
            create_message('Now implement the migration script for this schema')
        )
        assert TaskClassifier.classify(messages) == TaskType.CODE_GENERATION

        # Switch to simple query
        messages.append(
            create_message('Here is the migration script...', role='assistant')
        )
        messages.append(create_message('What file should I save this in?'))
        assert TaskClassifier.classify(messages) == TaskType.SIMPLE_QUERY
