"""Test phase-specific guidance in LangGraphController."""

from unittest.mock import Mock

import pytest

from openhands.controller.langgraph_controller import LangGraphController


class TestPhaseSpecificGuidance:
    """Test that phase-specific guidance is correctly generated."""

    def test_planning_phase_guidance(self):
        """Test that planning phase includes planning-specific instructions."""
        # Create a mock controller with minimal setup
        controller = Mock(spec=LangGraphController)
        controller.workflow_config = {
            'agents': [
                {'name': 'planner', 'role': 'Requirements analysis and planning'}
            ],
            'workflow': {'states': {'planning': {'agent': 'planner'}}},
        }

        # Call the actual method
        guidance = LangGraphController._get_phase_specific_guidance(
            controller, 'planning', 'Requirements analysis and planning'
        )

        # Verify planning-specific content
        assert 'SOLE responsibility' in guidance
        assert 'Create a detailed task list' in guidance
        assert 'WHAT YOU MUST DO' in guidance
        assert 'WHAT YOU MUST NOT DO' in guidance
        assert 'Do NOT write any code' in guidance
        assert 'Do NOT create or edit files' in guidance
        assert 'EXAMPLE GOOD PLANNING OUTPUT' in guidance
        assert 'TASK LIST:' in guidance

        # Verify it does NOT encourage implementation
        assert (
            'implement' not in guidance.lower()
            or 'do not implement' in guidance.lower()
        )

    def test_coding_phase_guidance(self):
        """Test that coding phase includes implementation-specific instructions."""
        controller = Mock(spec=LangGraphController)
        controller.workflow_config = {
            'agents': [{'name': 'coder', 'role': 'Implementation and coding'}],
            'workflow': {'states': {'coding': {'agent': 'coder'}}},
        }

        guidance = LangGraphController._get_phase_specific_guidance(
            controller, 'coding', 'Implementation and coding'
        )

        # Verify coding-specific content
        assert 'CODING PHASE RESPONSIBILITIES' in guidance
        assert 'Implement the plan' in guidance
        assert 'Create/modify files' in guidance
        assert 'Write clean, working code' in guidance

    def test_testing_phase_guidance(self):
        """Test that testing phase includes test-specific instructions."""
        controller = Mock(spec=LangGraphController)

        guidance = LangGraphController._get_phase_specific_guidance(
            controller, 'testing', 'Testing and validation'
        )

        # Verify testing-specific content
        assert 'TESTING PHASE RESPONSIBILITIES' in guidance
        assert 'Run all tests' in guidance
        assert 'Verify functionality' in guidance

    def test_review_phase_guidance(self):
        """Test that review phase includes review-specific instructions."""
        controller = Mock(spec=LangGraphController)

        guidance = LangGraphController._get_phase_specific_guidance(
            controller, 'review', 'Code review and quality assurance'
        )

        # Verify review-specific content
        assert 'REVIEW PHASE RESPONSIBILITIES' in guidance
        assert 'Review code quality' in guidance
        assert 'Approve or reject' in guidance

    def test_default_phase_guidance(self):
        """Test that unknown phases get default guidance."""
        controller = Mock(spec=LangGraphController)

        guidance = LangGraphController._get_phase_specific_guidance(
            controller, 'unknown_phase', 'Some role'
        )

        # Verify default content
        assert 'WORKFLOW CONTROL' in guidance
        assert 'workflow_control' in guidance

    def test_planning_guidance_forbids_implementation(self):
        """Test that planning guidance explicitly forbids implementation actions."""
        controller = Mock(spec=LangGraphController)

        guidance = LangGraphController._get_phase_specific_guidance(
            controller, 'planning', 'Planner'
        )

        # Verify explicit prohibitions
        forbidden_actions = [
            'Do NOT write any code',
            'Do NOT create or edit files',
            'Do NOT execute commands',
            'Do NOT implement solutions',
        ]

        for action in forbidden_actions:
            assert action in guidance, f'Missing prohibition: {action}'

    def test_planning_guidance_encourages_analysis(self):
        """Test that planning guidance encourages analysis activities."""
        controller = Mock(spec=LangGraphController)

        guidance = LangGraphController._get_phase_specific_guidance(
            controller, 'planning', 'Planner'
        )

        # Verify encouraged actions
        encouraged_actions = [
            'Read and understand',
            'Search the workspace',
            'Analyze requirements',
            'Create a detailed task list',
            'Use search_codebase',
            'Use think',
        ]

        for action in encouraged_actions:
            assert action in guidance, f'Missing encouraged action: {action}'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
