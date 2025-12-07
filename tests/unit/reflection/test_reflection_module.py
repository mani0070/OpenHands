"""Unit tests for ReflectionModule."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from openhands.events.action import CmdRunAction, MessageAction
from openhands.events.observation import CmdOutputObservation, ErrorObservation
from openhands.llm.llm import LLM
from openhands.reflection import (
    FailureAnalysis,
    FailureType,
    ReflectionModule,
    Strategy,
)


@pytest.fixture
def mock_llm():
    """Create a mock LLM for testing."""
    llm = MagicMock(spec=LLM)
    
    # Mock completion response
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = """
Root Cause:
The command failed due to incorrect file path.

Mistakes in Reasoning/Execution:
- Did not verify file existence before attempting to read
- Used relative path instead of absolute path

Alternative Approaches:
- Use 'find' command to locate the file
- Check file existence with 'test -f' first
- Use absolute paths

Specific Adjustments for Next Attempt:
- Always verify file existence before operations
- Use absolute paths when possible
- Add error checking
"""
    
    llm.completion = MagicMock(return_value=mock_response)
    return llm


@pytest.fixture
def reflection_module(mock_llm):
    """Create a ReflectionModule instance for testing."""
    return ReflectionModule(llm=mock_llm, max_reflections=3)


@pytest.fixture
def mock_state():
    """Create a mock state for testing."""
    state = MagicMock()
    state.history = [
        MessageAction(content='Read the file test.txt'),
        CmdRunAction(command='cat test.txt'),
    ]
    state.strategy = Strategy()
    state.iteration_flag = MagicMock()
    state.iteration_flag.current_value = 1
    return state


class TestReflectionModuleInitialization:
    """Test ReflectionModule initialization."""

    def test_initialization(self, mock_llm):
        """Test that ReflectionModule initializes correctly."""
        module = ReflectionModule(llm=mock_llm, max_reflections=3)
        
        assert module.llm == mock_llm
        assert module.max_reflections == 3
        assert module.reflection_count == 0
        assert module.failure_detector is not None
        assert module.strategy_adjuster is not None
        assert module.reflection_history == []

    def test_custom_max_reflections(self, mock_llm):
        """Test custom max_reflections value."""
        module = ReflectionModule(llm=mock_llm, max_reflections=5)
        assert module.max_reflections == 5


class TestAnalyzeFailure:
    """Test failure analysis functionality."""

    def test_analyze_command_failure(self, reflection_module, mock_state):
        """Test analyzing a command failure."""
        observation = CmdOutputObservation(
            content='cat: test.txt: No such file or directory',
            command='cat test.txt',
            exit_code=1,
            command_id=-1,
        )
        action = CmdRunAction(command='cat test.txt')
        
        failure_analysis = reflection_module.analyze_failure(
            mock_state, action, observation
        )
        
        assert failure_analysis is not None
        assert failure_analysis.failure_type == FailureType.FILE_NOT_FOUND
        assert failure_analysis.recoverable is True
        assert 'No such file' in failure_analysis.error_message

    def test_analyze_error_observation(self, reflection_module, mock_state):
        """Test analyzing an error observation."""
        observation = ErrorObservation(content='SyntaxError: invalid syntax')
        action = CmdRunAction(command='python script.py')
        
        failure_analysis = reflection_module.analyze_failure(
            mock_state, action, observation
        )
        
        assert failure_analysis is not None
        assert failure_analysis.failure_type == FailureType.SYNTAX_ERROR
        assert 'SyntaxError' in failure_analysis.error_message

    def test_analyze_exception(self, reflection_module, mock_state):
        """Test analyzing an exception."""
        exception = Exception('Connection timeout')
        action = CmdRunAction(command='curl http://example.com')
        
        failure_analysis = reflection_module.analyze_failure(
            mock_state, action, exception
        )
        
        assert failure_analysis is not None
        assert 'timeout' in failure_analysis.error_message.lower()

    def test_no_failure_detected(self, reflection_module, mock_state):
        """Test when no failure is detected."""
        observation = CmdOutputObservation(
            content='File contents here',
            command='cat test.txt',
            exit_code=0,
            command_id=-1,
        )
        action = CmdRunAction(command='cat test.txt')
        
        failure_analysis = reflection_module.analyze_failure(
            mock_state, action, observation
        )
        
        assert failure_analysis is None


class TestGenerateSelfCritique:
    """Test self-critique generation."""

    @pytest.mark.asyncio
    async def test_generate_critique_success(self, reflection_module, mock_llm):
        """Test successful critique generation."""
        failure_analysis = FailureAnalysis(
            failure_type=FailureType.FILE_NOT_FOUND,
            description='File not found error',
            severity=0.5,
            recoverable=True,
            suggested_actions=['Check file path', 'Verify file exists'],
            error_message='No such file or directory',
            observation_content='cat: test.txt: No such file or directory',
        )
        
        critique = await reflection_module.generate_self_critique(
            failure_analysis,
            task_description='Read file contents',
            action_taken='cat test.txt',
        )
        
        assert critique is not None
        assert len(critique.critique_text) > 0
        assert len(critique.mistakes) > 0
        assert len(critique.alternative_approaches) > 0
        assert len(critique.specific_adjustments) > 0
        mock_llm.completion.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_critique_with_previous_attempts(
        self, reflection_module, mock_llm
    ):
        """Test critique generation with previous attempts."""
        failure_analysis = FailureAnalysis(
            failure_type=FailureType.COMMAND_ERROR,
            description='Command failed',
            severity=0.6,
            recoverable=True,
            suggested_actions=['Check command syntax'],
            error_message='Command not found',
            observation_content='bash: cmd: command not found',
        )
        
        previous_attempts = ['Tried with sudo', 'Tried absolute path']
        
        critique = await reflection_module.generate_self_critique(
            failure_analysis,
            task_description='Run command',
            action_taken='cmd arg1 arg2',
            previous_attempts=previous_attempts,
        )
        
        assert critique is not None
        mock_llm.completion.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_critique_llm_failure(self, reflection_module, mock_llm):
        """Test critique generation when LLM fails."""
        mock_llm.completion.side_effect = Exception('LLM error')
        
        failure_analysis = FailureAnalysis(
            failure_type=FailureType.SYNTAX_ERROR,
            description='Syntax error',
            severity=0.7,
            recoverable=True,
            suggested_actions=['Check syntax'],
            error_message='SyntaxError',
            observation_content='SyntaxError: invalid syntax',
        )
        
        critique = await reflection_module.generate_self_critique(
            failure_analysis, task_description='Run code', action_taken='python script.py'
        )
        
        # Should return a basic critique even when LLM fails
        assert critique is not None
        assert 'Failed to generate detailed critique' in critique.critique_text


class TestAdjustStrategy:
    """Test strategy adjustment."""

    def test_adjust_strategy_basic(self, reflection_module):
        """Test basic strategy adjustment."""
        from openhands.reflection.reflection_module import SelfCritique
        
        critique = SelfCritique(
            critique_text='Need to check file existence first',
            root_cause='File not found',
            mistakes=['Did not verify file exists'],
            alternative_approaches=['Use find command', 'Check with test -f'],
            specific_adjustments=['Always verify file existence'],
        )
        
        current_strategy = Strategy()
        failure_analysis = FailureAnalysis(
            failure_type=FailureType.FILE_NOT_FOUND,
            description='File not found',
            severity=0.5,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        new_strategy = reflection_module.adjust_strategy(
            critique, current_strategy, failure_analysis
        )
        
        assert new_strategy is not None
        assert len(new_strategy.learned_lessons) > 0
        assert len(new_strategy.constraints) > 0
        assert 'Always verify file existence' in new_strategy.constraints

    def test_adjust_strategy_accumulates_lessons(self, reflection_module):
        """Test that strategy adjustments accumulate lessons."""
        from openhands.reflection.reflection_module import SelfCritique
        
        # First adjustment
        critique1 = SelfCritique(
            critique_text='Check file first',
            root_cause='File not found',
            mistakes=[],
            alternative_approaches=[],
            specific_adjustments=['Check file existence'],
        )
        
        strategy = Strategy()
        failure_analysis = FailureAnalysis(
            failure_type=FailureType.FILE_NOT_FOUND,
            description='File not found',
            severity=0.5,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        strategy = reflection_module.adjust_strategy(
            critique1, strategy, failure_analysis
        )
        initial_lessons = len(strategy.learned_lessons)
        
        # Second adjustment
        critique2 = SelfCritique(
            critique_text='Use absolute paths',
            root_cause='Path error',
            mistakes=[],
            alternative_approaches=[],
            specific_adjustments=['Use absolute paths'],
        )
        
        strategy = reflection_module.adjust_strategy(
            critique2, strategy, failure_analysis
        )
        
        assert len(strategy.learned_lessons) >= initial_lessons
        assert len(strategy.constraints) > 0


class TestShouldReflect:
    """Test reflection triggering logic."""

    def test_should_reflect_on_recoverable_failure(self, reflection_module):
        """Test that reflection triggers on recoverable failures."""
        failure_analysis = FailureAnalysis(
            failure_type=FailureType.FILE_NOT_FOUND,
            description='File not found',
            severity=0.5,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        assert reflection_module.should_reflect(failure_analysis) is True

    def test_should_not_reflect_on_non_recoverable(self, reflection_module):
        """Test that reflection doesn't trigger on non-recoverable failures."""
        failure_analysis = FailureAnalysis(
            failure_type=FailureType.PERMISSION_ERROR,
            description='Permission denied',
            severity=0.8,
            recoverable=False,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        assert reflection_module.should_reflect(failure_analysis) is False

    def test_should_not_reflect_after_max_reflections(self, reflection_module):
        """Test that reflection stops after max iterations."""
        reflection_module.reflection_count = 3
        
        failure_analysis = FailureAnalysis(
            failure_type=FailureType.COMMAND_ERROR,
            description='Command error',
            severity=0.6,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        assert reflection_module.should_reflect(failure_analysis) is False

    def test_should_not_reflect_on_low_severity(self, reflection_module):
        """Test that reflection doesn't trigger on low severity failures."""
        failure_analysis = FailureAnalysis(
            failure_type=FailureType.COMMAND_ERROR,
            description='Minor error',
            severity=0.2,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        assert reflection_module.should_reflect(failure_analysis) is False

    def test_should_reflect_none_failure(self, reflection_module):
        """Test that reflection doesn't trigger with None failure."""
        assert reflection_module.should_reflect(None) is False


class TestReflectionCount:
    """Test reflection count management."""

    def test_get_reflection_count(self, reflection_module):
        """Test getting reflection count."""
        assert reflection_module.get_reflection_count() == 0

    def test_increment_reflection_count(self, reflection_module):
        """Test incrementing reflection count."""
        reflection_module.increment_reflection_count()
        assert reflection_module.get_reflection_count() == 1
        
        reflection_module.increment_reflection_count()
        assert reflection_module.get_reflection_count() == 2

    def test_reset_reflection_count(self, reflection_module):
        """Test resetting reflection count."""
        reflection_module.reflection_count = 2
        reflection_module.reflection_history = [{'test': 'data'}]
        
        reflection_module.reset_reflection_count()
        
        assert reflection_module.get_reflection_count() == 0
        assert reflection_module.reflection_history == []


class TestReflectionHistory:
    """Test reflection history management."""

    def test_add_to_history(self, reflection_module):
        """Test adding to reflection history."""
        data = {
            'failure_type': 'file_not_found',
            'critique_summary': 'Check file first',
            'reflection_count': 1,
        }
        
        reflection_module.add_to_history(data)
        
        assert len(reflection_module.reflection_history) == 1
        assert reflection_module.reflection_history[0] == data

    def test_get_reflection_summary(self, reflection_module):
        """Test getting reflection summary."""
        # Empty history
        summary = reflection_module.get_reflection_summary()
        assert 'No reflections' in summary
        
        # With history
        reflection_module.add_to_history({
            'failure_type': 'file_not_found',
            'critique_summary': 'Check files',
        })
        reflection_module.add_to_history({
            'failure_type': 'syntax_error',
            'critique_summary': 'Fix syntax',
        })
        
        summary = reflection_module.get_reflection_summary()
        assert 'Total reflections: 2' in summary
        assert 'file_not_found' in summary
        assert 'syntax_error' in summary
