"""Task classifier for intelligent LLM routing based on task complexity and type.

This module provides classification logic to determine the appropriate model
for different types of tasks, enabling cost-effective routing decisions.
"""

from enum import Enum

from openhands.core.logger import openhands_logger as logger
from openhands.core.message import Message


class TaskType(Enum):
    """Enumeration of task types for LLM routing.

    Attributes:
        PLANNING: High-level planning, design, and architectural tasks requiring
                 complex reasoning and broad context understanding.
        CODE_GENERATION: Code implementation, debugging, and modification tasks
                        requiring technical expertise and code understanding.
        SIMPLE_QUERY: Simple questions, information retrieval, and basic interactions
                     that don't require complex reasoning or code generation.
    """

    PLANNING = 'planning'
    CODE_GENERATION = 'code_generation'
    SIMPLE_QUERY = 'simple_query'


class TaskClassifier:
    """Classifier to determine task type from message content and context.

    Uses keyword-based heuristics and pattern matching to classify messages
    into appropriate task types for routing to the most suitable LLM model.
    """

    # Keywords indicating planning/design tasks
    PLANNING_KEYWORDS = [
        'plan',
        'design',
        'architect',
        'architecture',
        'approach',
        'strategy',
        'outline',
        'roadmap',
        'structure',
        'organize',
        'breakdown',
        'high-level',
        'overview',
        'workflow',
        'process',
        'methodology',
        'framework',
    ]

    # Keywords indicating code generation tasks
    CODE_KEYWORDS = [
        'implement',
        'write',
        'create',
        'code',
        'function',
        'class',
        'method',
        'debug',
        'fix',
        'refactor',
        'optimize',
        'develop',
        'build',
        'program',
        'script',
        'module',
        'package',
        'library',
        'api',
        'endpoint',
    ]

    # Patterns indicating code content
    CODE_PATTERNS = [
        '```',  # Code blocks
        'def ',  # Python function definition
        'class ',  # Class definition
        'import ',  # Import statements
        'function ',  # Function keyword
        'const ',  # JavaScript const
        'let ',  # JavaScript let
        'var ',  # JavaScript var
        'public ',  # Java/C# public
        'private ',  # Java/C# private
        '#!/',  # Shebang
    ]

    # Simple query patterns
    SIMPLE_PATTERNS = [
        'what is',
        'what are',
        'how do i',
        'where is',
        'when was',
        'who is',
        'why does',
        'can you',
        'could you',
        'tell me',
        'explain',
        'show me',
        'list',
        'help',
    ]

    # Minimum message length for complex tasks (characters)
    MIN_COMPLEX_LENGTH = 50

    @classmethod
    def classify(cls, messages: list[Message]) -> TaskType:
        """Classify the task type based on message content.

        Args:
            messages: List of Message objects representing the conversation context.
                     Typically uses the last user message for classification.

        Returns:
            TaskType: The classified task type (PLANNING, CODE_GENERATION, or SIMPLE_QUERY).

        Note:
            Classification is conservative - defaults to higher-capability models
            when uncertain to maintain quality.
        """
        if not messages:
            logger.debug('No messages provided, defaulting to SIMPLE_QUERY')
            return TaskType.SIMPLE_QUERY

        # Analyze the last message (most recent user input)
        last_message = messages[-1]

        # Extract content safely
        content = ''
        if hasattr(last_message, 'content'):
            if isinstance(last_message.content, str):
                content = last_message.content
            elif isinstance(last_message.content, list):
                # Handle multi-part content (TextContent, ImageContent objects)
                text_parts = []
                for part in last_message.content:
                    if hasattr(part, 'text'):
                        # TextContent object
                        text_parts.append(part.text)
                    elif isinstance(part, dict) and part.get('type') == 'text':
                        # Dict format
                        text_parts.append(part.get('text', ''))
                content = ' '.join(text_parts)

        if not content:
            logger.debug('No content in message, defaulting to SIMPLE_QUERY')
            return TaskType.SIMPLE_QUERY

        content_lower = content.lower()
        content_length = len(content)

        # Log the classification process
        logger.debug(
            f'Classifying message (length: {content_length}): {content[:100]}...'
        )

        # Check for code patterns first (most specific)
        if cls._contains_code_patterns(content):
            logger.info('Classified as CODE_GENERATION (code patterns detected)')
            return TaskType.CODE_GENERATION

        # Check for planning keywords
        planning_score = cls._count_keyword_matches(
            content_lower, cls.PLANNING_KEYWORDS
        )
        code_score = cls._count_keyword_matches(content_lower, cls.CODE_KEYWORDS)

        # Check for simple query patterns
        # But only classify as simple if we don't have strong code/planning indicators
        if cls._is_simple_query(content_lower, content_length):
            if code_score >= 1 or planning_score >= 1:
                pass  # Continue to other checks - keywords take priority
            else:
                logger.info('Classified as SIMPLE_QUERY (simple patterns detected)')
                return TaskType.SIMPLE_QUERY

        # Determine task type based on keyword scores
        if planning_score > 0 and planning_score >= code_score:
            logger.info(
                f'Classified as PLANNING (planning_score: {planning_score}, code_score: {code_score})'
            )
            return TaskType.PLANNING

        if code_score > 0:
            logger.info(
                f'Classified as CODE_GENERATION (code_score: {code_score}, planning_score: {planning_score})'
            )
            return TaskType.CODE_GENERATION

        # Check message length as a heuristic
        # Longer messages often indicate more complex tasks
        if content_length > cls.MIN_COMPLEX_LENGTH * 3:
            logger.info(
                f'Classified as PLANNING (long message: {content_length} chars)'
            )
            return TaskType.PLANNING

        # Default to SIMPLE_QUERY for short, ambiguous messages
        logger.info(
            'Classified as SIMPLE_QUERY (no strong indicators, default choice)'
        )
        return TaskType.SIMPLE_QUERY

    @classmethod
    def _contains_code_patterns(cls, content: str) -> bool:
        """Check if content contains code patterns.

        Args:
            content: The message content to analyze.

        Returns:
            bool: True if code patterns are detected.
        """
        return any(pattern in content for pattern in cls.CODE_PATTERNS)

    @classmethod
    def _count_keyword_matches(cls, content: str, keywords: list[str]) -> int:
        """Count how many keywords appear in the content.

        Args:
            content: The message content (lowercase) to analyze.
            keywords: List of keywords to search for.

        Returns:
            int: Number of keyword matches found.
        """
        return sum(1 for keyword in keywords if keyword in content)

    @classmethod
    def _is_simple_query(cls, content_lower: str, content_length: int) -> bool:
        """Determine if the message is a simple query.

        Args:
            content_lower: The message content in lowercase.
            content_length: The length of the message.

        Returns:
            bool: True if the message appears to be a simple query.
        """
        # Check for simple query patterns
        has_simple_pattern = any(
            pattern in content_lower for pattern in cls.SIMPLE_PATTERNS
        )

        # Short messages are more likely to be simple queries
        is_short = content_length < cls.MIN_COMPLEX_LENGTH

        return has_simple_pattern or is_short
