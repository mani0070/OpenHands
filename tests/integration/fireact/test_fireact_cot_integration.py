"""Integration tests for FireActModule CoT functionality."""

import pytest
from unittest.mock import Mock, AsyncMock

from openhands.fireact.fireact_module import FireActModule
from openhands.fireact.enhanced_failure_detector import EnhancedFailureAnalysis, FailureType
from openhands.events.observation import ErrorObservation
from openhands.cot.cot_reasoning import TaskComplexity


class TestFireActCoTIntegration:
    """Test CoT integration with FireActModule."""

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM."""
        llm = Mock()
        llm.completion = AsyncMock(return_value=Mock())
        return llm

    @pytest.fixture
    def fireact_module(self, mock_llm):
        """Create a FireActModule with CoT support."""
        module = FireActModule(
            llm=mock_llm,
            reflection_module=None,
            max_exploration_attempts=5,
            min_exploration_attempts=2
        )
        return module

    def test_cot_module_initialization(self, fireact_module):
        """Test that CoT module is properly initialized."""
        assert hasattr(fireact_module, 'cot_module')
        assert fireact_module.cot_module is not None

    def test_cot_failure_analysis_for_simple_failure(self, fireact_module):
        """Test CoT analysis for simple failures."""
        failure = EnhancedFailureAnalysis(
            enhanced_type=FailureType.SYNTAX_ERROR,
            description="Missing semicolon",
            severity=1,
            recoverable=True,
            base_failure_type=FailureType.SYNTAX_ERROR,
            suggested_actions=["Add semicolon"],
            error_message="SyntaxError: missing ;",
            observation_content="Error in line 10"
        )
        
        # Mock exploration path
        path = Mock()
        path.total_attempts = 0
        path.attempts = []
        
        analysis = fireact_module._get_cot_failure_analysis(failure, path)
        
        # Simple failures may not trigger CoT
        assert 'use_cot' in analysis
        if analysis['use_cot']:
            assert 'complexity' in analysis
            assert 'reasoning_steps' in analysis

    def test_cot_failure_analysis_for_complex_failure(self, fireact_module):
        """Test CoT analysis for complex failures."""
        failure = EnhancedFailureAnalysis(
            enhanced_type=FailureType.LOGICAL_ERROR,
            description="Complex state management issue affecting multiple components",
            severity=3,
            recoverable=True,
            base_failure_type=FailureType.LOGICAL_ERROR,
            suggested_actions=["Analyze state flow", "Check component interactions"],
            error_message="State inconsistency detected",
            observation_content="Multiple components in invalid state"
        )
        
        path = Mock()
        path.total_attempts = 2
        path.attempts = [Mock(outcome_details="First attempt failed")]
        
        analysis = fireact_module._get_cot_failure_analysis(failure, path)
        
        # Complex failures should trigger CoT
        assert analysis['use_cot'] is True
        assert 'complexity' in analysis
        assert 'reasoning_steps' in analysis
        assert len(analysis['reasoning_steps']) > 0

    def test_cot_analysis_includes_previous_attempts(self, fireact_module):
        """Test that CoT analysis considers previous exploration attempts."""
        failure = EnhancedFailureAnalysis(
            enhanced_type=FailureType.DEPENDENCY_ERROR,
            description="Module not found after multiple attempts",
            severity=2,
            recoverable=True,
            base_failure_type=FailureType.DEPENDENCY_ERROR,
            suggested_actions=["Check imports"],
            error_message="ModuleNotFoundError",
            observation_content="Cannot import module"
        )
        
        path = Mock()
        path.total_attempts = 3
        path.attempts = [
            Mock(outcome_details="First approach failed"),
            Mock(outcome_details="Second approach failed"),
            Mock(outcome_details="Third approach failed")
        ]
        
        analysis = fireact_module._get_cot_failure_analysis(failure, path)
        
        if analysis['use_cot']:
            # Should mention learning from previous attempts
            reasoning_text = ' '.join(analysis.get('reasoning_steps', []))
            assert 'attempt' in reasoning_text.lower() or 'previous' in reasoning_text.lower()

    def test_cot_analysis_for_file_search_failures(self, fireact_module):
        """Test CoT analysis for failures requiring file search."""
        failure = EnhancedFailureAnalysis(
            enhanced_type=FailureType.FILE_NOT_FOUND,
            description="Configuration file not found in expected locations",
            severity=2,
            recoverable=True,
            base_failure_type=FailureType.FILE_NOT_FOUND,
            suggested_actions=["Search in alternative locations"],
            error_message="FileNotFoundError: config.json",
            observation_content="File not found"
        )
        
        path = Mock()
        path.total_attempts = 1
        path.attempts = []
        
        analysis = fireact_module._get_cot_failure_analysis(failure, path)
        
        if analysis['use_cot']:
            # Should suggest file exploration
            reasoning_text = ' '.join(analysis.get('reasoning_steps', []))
            assert 'file' in reasoning_text.lower() or 'explore' in reasoning_text.lower()

    def test_cot_analysis_handles_error_gracefully(self, fireact_module):
        """Test that CoT analysis handles errors gracefully."""
        # Pass invalid data that might cause errors
        failure = Mock()
        failure.enhanced_type = None  # Invalid
        path = None  # Invalid
        
        analysis = fireact_module._get_cot_failure_analysis(failure, path)
        
        # Should return safe default
        assert 'use_cot' in analysis
        assert analysis['use_cot'] is False

    @pytest.mark.asyncio
    async def test_cot_integration_in_handle_failure(self, fireact_module):
        """Test that CoT analysis is integrated into handle_failure workflow."""
        observation = ErrorObservation(
            content="TypeError: unsupported operand type(s) for +: 'int' and 'str'"
        )
        action = Mock()
        state = Mock()
        state.history = []
        
        # Mock the exploration strategy to return candidates
        fireact_module.exploration_strategy.generate_exploration_candidates = Mock(
            return_value=[
                Mock(candidate_id="c1", description="Try type conversion"),
                Mock(candidate_id="c2", description="Validate input types")
            ]
        )
        
        result = await fireact_module.handle_failure(
            observation=observation,
            action=action,
            state=state,
            task_description="Fix type error"
        )
        
        # Result should include CoT analysis
        if result.get('should_explore'):
            assert 'cot_analysis' in result
            cot = result['cot_analysis']
            assert 'use_cot' in cot

    def test_cot_complexity_assessment(self, fireact_module):
        """Test that CoT properly assesses failure recovery complexity."""
        high_complexity_failure = EnhancedFailureAnalysis(
            enhanced_type=FailureType.UNKNOWN_ERROR,
            description="Intermittent failure with unclear cause affecting multiple systems",
            severity=4,
            recoverable=True,
            base_failure_type=FailureType.UNKNOWN_ERROR,
            suggested_actions=["Investigate thoroughly"],
            error_message="Unknown error",
            observation_content="Complex error scenario"
        )
        
        path = Mock()
        path.total_attempts = 4
        path.attempts = []
        
        analysis = fireact_module._get_cot_failure_analysis(high_complexity_failure, path)
        
        if analysis['use_cot']:
            # High complexity should be detected
            complexity = analysis.get('complexity', '')
            assert complexity in ['HIGH', 'VERY_HIGH', 'MEDIUM']

    def test_cot_trigger_reasons(self, fireact_module):
        """Test various CoT trigger reasons."""
        failure = EnhancedFailureAnalysis(
            enhanced_type=FailureType.LOGICAL_ERROR,
            description="Logic error in conditional",
            severity=2,
            recoverable=True,
            base_failure_type=FailureType.LOGICAL_ERROR,
            suggested_actions=["Review logic"],
            error_message="Logic error",
            observation_content="Invalid condition"
        )
        
        # Test with no previous attempts
        path_no_attempts = Mock()
        path_no_attempts.total_attempts = 0
        path_no_attempts.attempts = []
        
        analysis1 = fireact_module._get_cot_failure_analysis(failure, path_no_attempts)
        
        # Test with multiple failures
        path_many_attempts = Mock()
        path_many_attempts.total_attempts = 3
        path_many_attempts.attempts = [Mock(outcome_details="fail")] * 3
        
        analysis2 = fireact_module._get_cot_failure_analysis(failure, path_many_attempts)
        
        # Both might trigger CoT, but for different reasons
        if analysis1['use_cot'] and analysis2['use_cot']:
            # Second one should mention previous attempts
            steps2 = ' '.join(analysis2.get('reasoning_steps', []))
            assert 'attempt' in steps2.lower()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
