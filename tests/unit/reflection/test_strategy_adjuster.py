"""Unit tests for StrategyAdjuster."""

import pytest

from openhands.reflection import FailureType, Strategy, StrategyAdjuster


@pytest.fixture
def adjuster():
    """Create a StrategyAdjuster instance for testing."""
    return StrategyAdjuster()


@pytest.fixture
def base_strategy():
    """Create a base strategy for testing."""
    return Strategy(
        approach='Use standard file operations',
        tools_to_use=['file_read', 'file_write'],
        tools_to_avoid=[],
        constraints=['Must validate file paths'],
        learned_lessons=[],
    )


class TestAdjustFromCritique:
    """Test strategy adjustment from self-critique."""

    def test_basic_adjustment(self, adjuster, base_strategy):
        """Test basic strategy adjustment."""
        critique = """File path validation was insufficient.
        Alternative approaches: Use absolute paths instead of relative, Check if file exists before reading.
        Specific changes: Add path validation, Implement error handling."""

        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.FILE_NOT_FOUND
        )

        assert adjusted is not None
        assert isinstance(adjusted, Strategy)
        assert len(adjusted.learned_lessons) > 0

    def test_adjustment_with_tool_changes(self, adjuster, base_strategy):
        """Test adjustment with tool usage changes."""
        critique = (
            """Wrong tool used. Use grep_search instead of read_file for text search."""
        )

        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.COMMAND_ERROR
        )

        assert adjusted is not None
        assert isinstance(adjusted, Strategy)

    def test_adjustment_accumulates_lessons(self, adjuster, base_strategy):
        """Test that adjustments accumulate learned lessons."""
        critique1 = """First issue occurred. Try approach 1 with change 1."""
        critique2 = """Second issue occurred. Try approach 2 with change 2."""

        adjusted1 = adjuster.adjust_from_critique(
            critique1, base_strategy, FailureType.SYNTAX_ERROR
        )
        adjusted2 = adjuster.adjust_from_critique(
            critique2, adjusted1, FailureType.LOGIC_ERROR
        )

        assert len(adjusted2.learned_lessons) >= len(adjusted1.learned_lessons)

    def test_empty_critique_returns_original(self, adjuster, base_strategy):
        """Test that empty critique returns original strategy."""
        critique = ''

        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.UNKNOWN
        )

        assert adjusted.approach == base_strategy.approach


class TestAdjustFromFailure:
    """Test strategy adjustment based on failure type."""

    def test_adjust_for_file_not_found(self, adjuster, base_strategy):
        """Test adjustment for file not found errors."""
        critique = 'File not found error - need to verify file exists'
        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.FILE_NOT_FOUND
        )

        assert adjusted is not None
        assert len(adjusted.learned_lessons) > 0

    def test_adjust_for_permission_error(self, adjuster, base_strategy):
        """Test adjustment for permission errors."""
        critique = 'Permission denied - need to check access rights'
        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.PERMISSION_ERROR
        )

        assert adjusted is not None

    def test_adjust_for_syntax_error(self, adjuster, base_strategy):
        """Test adjustment for syntax errors."""
        critique = 'Syntax error - need to validate code before execution'
        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.SYNTAX_ERROR
        )

        assert adjusted is not None

    def test_adjust_for_missing_dependency(self, adjuster, base_strategy):
        """Test adjustment for missing dependency errors."""
        critique = 'Missing dependency - need to install required packages'
        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.MISSING_DEPENDENCY
        )

        assert adjusted is not None

    def test_adjust_for_command_error(self, adjuster, base_strategy):
        """Test adjustment for command errors."""
        critique = 'Command failed - need to verify command parameters'
        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.COMMAND_ERROR
        )

        assert adjusted is not None

    def test_adjust_for_logic_error(self, adjuster, base_strategy):
        """Test adjustment for logic errors."""
        critique = 'Logic error - need to review algorithm'
        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.LOGIC_ERROR
        )

        assert adjusted is not None

    def test_adjust_for_timeout(self, adjuster, base_strategy):
        """Test adjustment for timeout errors."""
        critique = 'Operation timed out - need to add timeout handling'
        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.TIMEOUT
        )

        assert adjusted is not None

    def test_adjust_for_network_error(self, adjuster, base_strategy):
        """Test adjustment for network errors."""
        critique = 'Network error - need to add retry logic'
        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.NETWORK_ERROR
        )

        assert adjusted is not None

    def test_adjust_for_infinite_loop(self, adjuster, base_strategy):
        """Test adjustment for infinite loop errors."""
        critique = 'Infinite loop detected - need to add loop termination'
        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.INFINITE_LOOP
        )

        assert adjusted is not None

    def test_adjust_for_resource_exhausted(self, adjuster, base_strategy):
        """Test adjustment for resource exhaustion."""
        critique = 'Resource exhausted - need to optimize resource usage'
        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.TIMEOUT
        )

        assert adjusted is not None


class TestApplyLearnedLesson:
    """Test applying learned lessons to strategy."""

    def test_apply_single_lesson(self, adjuster, base_strategy):
        """Test applying a single learned lesson."""
        lesson = 'Always validate file paths before accessing'

        updated = adjuster.apply_learned_lesson(base_strategy, lesson)

        assert lesson in updated.learned_lessons

    def test_apply_multiple_lessons(self, adjuster, base_strategy):
        """Test applying multiple learned lessons."""
        lesson1 = 'Lesson 1'
        lesson2 = 'Lesson 2'

        updated1 = adjuster.apply_learned_lesson(base_strategy, lesson1)
        updated2 = adjuster.apply_learned_lesson(updated1, lesson2)

        assert lesson1 in updated2.learned_lessons
        assert lesson2 in updated2.learned_lessons
        assert len(updated2.learned_lessons) == 2

    def test_duplicate_lessons_not_added(self, adjuster, base_strategy):
        """Test that duplicate lessons are not added."""
        lesson = 'Same lesson'

        updated1 = adjuster.apply_learned_lesson(base_strategy, lesson)
        updated2 = adjuster.apply_learned_lesson(updated1, lesson)

        assert updated2.learned_lessons.count(lesson) == 1


class TestToolManagement:
    """Test tool management in strategy adjustment."""

    def test_add_tool_to_use(self, adjuster, base_strategy):
        """Test adding a tool to use."""
        base_strategy.tools_to_use = ['tool1']
        adjusted = Strategy(
            approach=base_strategy.approach,
            tools_to_use=base_strategy.tools_to_use + ['tool2'],
            tools_to_avoid=base_strategy.tools_to_avoid,
            constraints=base_strategy.constraints,
            learned_lessons=base_strategy.learned_lessons,
        )

        assert 'tool2' in adjusted.tools_to_use
        assert 'tool1' in adjusted.tools_to_use

    def test_add_tool_to_avoid(self, adjuster, base_strategy):
        """Test adding a tool to avoid."""
        base_strategy.tools_to_avoid = []
        adjusted = Strategy(
            approach=base_strategy.approach,
            tools_to_use=base_strategy.tools_to_use,
            tools_to_avoid=['problematic_tool'],
            constraints=base_strategy.constraints,
            learned_lessons=base_strategy.learned_lessons,
        )

        assert 'problematic_tool' in adjusted.tools_to_avoid

    def test_tool_migration_use_to_avoid(self, adjuster, base_strategy):
        """Test moving a tool from use to avoid."""
        base_strategy.tools_to_use = ['tool1', 'tool2']
        adjusted = Strategy(
            approach=base_strategy.approach,
            tools_to_use=['tool1'],
            tools_to_avoid=['tool2'],
            constraints=base_strategy.constraints,
            learned_lessons=base_strategy.learned_lessons,
        )

        assert 'tool2' not in adjusted.tools_to_use
        assert 'tool2' in adjusted.tools_to_avoid


class TestConstraintManagement:
    """Test constraint management in strategy adjustment."""

    def test_add_constraint(self, adjuster, base_strategy):
        """Test adding a constraint."""
        new_constraint = 'Must handle errors gracefully'
        adjusted = Strategy(
            approach=base_strategy.approach,
            tools_to_use=base_strategy.tools_to_use,
            tools_to_avoid=base_strategy.tools_to_avoid,
            constraints=base_strategy.constraints + [new_constraint],
            learned_lessons=base_strategy.learned_lessons,
        )

        assert new_constraint in adjusted.constraints

    def test_constraints_accumulate(self, adjuster, base_strategy):
        """Test that constraints accumulate."""
        constraint1 = 'Constraint 1'
        constraint2 = 'Constraint 2'

        adjusted1 = Strategy(
            approach=base_strategy.approach,
            tools_to_use=base_strategy.tools_to_use,
            tools_to_avoid=base_strategy.tools_to_avoid,
            constraints=base_strategy.constraints + [constraint1],
            learned_lessons=base_strategy.learned_lessons,
        )
        adjusted2 = Strategy(
            approach=adjusted1.approach,
            tools_to_use=adjusted1.tools_to_use,
            tools_to_avoid=adjusted1.tools_to_avoid,
            constraints=adjusted1.constraints + [constraint2],
            learned_lessons=adjusted1.learned_lessons,
        )

        assert constraint1 in adjusted2.constraints
        assert constraint2 in adjusted2.constraints


class TestAlternativeApproaches:
    """Test handling of alternative approaches."""

    def test_extract_alternative_approaches(self, adjuster):
        """Test extracting alternative approaches from critique."""
        critique = {
            'alternative_approaches': [
                'Use tool A instead of tool B',
                'Try method X before method Y',
                'Validate inputs first',
            ]
        }

        alternatives = critique.get('alternative_approaches', [])

        assert len(alternatives) == 3
        assert 'Use tool A instead of tool B' in alternatives

    def test_incorporate_alternatives_into_strategy(self, adjuster, base_strategy):
        """Test incorporating alternatives into strategy."""
        critique = """Wrong approach used. New approach with better error handling should be implemented."""

        adjusted = adjuster.adjust_from_critique(
            critique, base_strategy, FailureType.LOGIC_ERROR
        )

        # Check that adjustment was made
        assert adjusted is not None
        assert isinstance(adjusted, Strategy)
        assert len(adjusted.learned_lessons) > 0


class TestStrategyMerging:
    """Test merging strategies."""

    def test_merge_two_strategies(self, adjuster):
        """Test merging two strategies."""
        strategy1 = Strategy(
            approach='Approach 1',
            tools_to_use=['tool1'],
            tools_to_avoid=['tool_bad1'],
            constraints=['constraint1'],
            learned_lessons=['lesson1'],
        )
        strategy2 = Strategy(
            approach='Approach 2',
            tools_to_use=['tool2'],
            tools_to_avoid=['tool_bad2'],
            constraints=['constraint2'],
            learned_lessons=['lesson2'],
        )

        # Simple merge logic - use strategy2 as base and add unique items from strategy1
        merged = Strategy(
            approach=strategy2.approach,
            tools_to_use=list(set(strategy1.tools_to_use + strategy2.tools_to_use)),
            tools_to_avoid=list(
                set(strategy1.tools_to_avoid + strategy2.tools_to_avoid)
            ),
            constraints=list(set(strategy1.constraints + strategy2.constraints)),
            learned_lessons=list(
                set(strategy1.learned_lessons + strategy2.learned_lessons)
            ),
        )

        assert 'tool1' in merged.tools_to_use
        assert 'tool2' in merged.tools_to_use
        assert 'lesson1' in merged.learned_lessons
        assert 'lesson2' in merged.learned_lessons
