"""Tests for LangGraphController tool filtering."""

from unittest.mock import MagicMock

import pytest

from openhands.controller.langgraph_controller import LangGraphController


class TestToolFiltering:
    """Test dynamic tool filtering in LangGraphController."""

    @pytest.fixture
    def sample_workflow_with_tools(self):
        """Workflow config with tool specifications."""
        return {
            'name': 'Test Workflow',
            'agents': [
                {
                    'name': 'planner',
                    'type': 'SWEAgent',
                    'role': 'Planner',
                    'tools': ['search_codebase', 'str_replace_editor', 'think'],
                },
                {
                    'name': 'coder',
                    'type': 'SWEAgent',
                    'role': 'Coder',
                    'tools': ['str_replace_editor', 'execute_bash', 'ipython', 'think'],
                },
            ],
            'workflow': {
                'start': 'planning',
                'states': {
                    'planning': {'agent': 'planner', 'transitions': []},
                    'coding': {'agent': 'coder', 'transitions': []},
                },
            },
        }

    @pytest.fixture
    def mock_agent_with_tools(self):
        """Mock agent with a full tool list."""
        agent = MagicMock()
        agent.tools = [
            {'function': {'name': 'search_codebase', 'description': 'Search code'}},
            {'function': {'name': 'str_replace_editor', 'description': 'Edit files'}},
            {'function': {'name': 'execute_bash', 'description': 'Run bash'}},
            {'function': {'name': 'ipython', 'description': 'Run Python'}},
            {'function': {'name': 'think', 'description': 'Reasoning'}},
            {'function': {'name': 'git_branch', 'description': 'Git ops'}},
        ]
        return agent

    @pytest.fixture
    def mock_dependencies(self):
        """Create mock dependencies for controller."""
        event_stream = MagicMock()
        event_stream.get_latest_event_id = MagicMock(return_value=0)
        event_stream.add_event = MagicMock()
        conversation_stats = MagicMock()
        return event_stream, conversation_stats

    def test_filter_tools_for_planner_phase(
        self,
        sample_workflow_with_tools,
        mock_agent_with_tools,
        mock_dependencies,
        tmp_path,
    ):
        """Test that planner only gets read-only tools."""
        # Write workflow config to temp file
        import yaml

        workflow_file = tmp_path / 'test_workflow.yaml'
        with open(workflow_file, 'w') as f:
            yaml.dump(sample_workflow_with_tools, f)

        event_stream, conversation_stats = mock_dependencies

        controller = LangGraphController(
            workflow_path=str(workflow_file),
            agent=mock_agent_with_tools,
            sid='test-session',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        filtered = controller._get_tools_for_phase('planning')

        tool_names = [t['function']['name'] for t in filtered]
        assert len(tool_names) == 3
        assert 'search_codebase' in tool_names
        assert 'str_replace_editor' in tool_names
        assert 'think' in tool_names

        # Should NOT have execution tools
        assert 'execute_bash' not in tool_names
        assert 'ipython' not in tool_names

    def test_filter_tools_for_coder_phase(
        self,
        sample_workflow_with_tools,
        mock_agent_with_tools,
        mock_dependencies,
        tmp_path,
    ):
        """Test that coder gets execution tools."""
        # Write workflow config to temp file
        import yaml

        workflow_file = tmp_path / 'test_workflow.yaml'
        with open(workflow_file, 'w') as f:
            yaml.dump(sample_workflow_with_tools, f)

        event_stream, conversation_stats = mock_dependencies

        controller = LangGraphController(
            workflow_path=str(workflow_file),
            agent=mock_agent_with_tools,
            sid='test-session',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        filtered = controller._get_tools_for_phase('coding')

        tool_names = [t['function']['name'] for t in filtered]
        assert len(tool_names) == 4
        assert 'str_replace_editor' in tool_names
        assert 'execute_bash' in tool_names
        assert 'ipython' in tool_names
        assert 'think' in tool_names

        # Should NOT have search
        assert 'search_codebase' not in tool_names

    def test_filter_unknown_phase_returns_all_tools(
        self,
        sample_workflow_with_tools,
        mock_agent_with_tools,
        mock_dependencies,
        tmp_path,
    ):
        """Test fallback when phase not found."""
        # Write workflow config to temp file
        import yaml

        workflow_file = tmp_path / 'test_workflow.yaml'
        with open(workflow_file, 'w') as f:
            yaml.dump(sample_workflow_with_tools, f)

        event_stream, conversation_stats = mock_dependencies

        controller = LangGraphController(
            workflow_path=str(workflow_file),
            agent=mock_agent_with_tools,
            sid='test-session',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        filtered = controller._get_tools_for_phase('unknown_phase')

        # Should return all tools as fallback
        assert len(filtered) == len(mock_agent_with_tools.tools)

    def test_system_message_includes_filtered_tools(
        self,
        sample_workflow_with_tools,
        mock_agent_with_tools,
        mock_dependencies,
        tmp_path,
    ):
        """Test that system message reflects filtered tools."""
        # Write workflow config to temp file
        import yaml

        workflow_file = tmp_path / 'test_workflow.yaml'
        with open(workflow_file, 'w') as f:
            yaml.dump(sample_workflow_with_tools, f)

        event_stream, conversation_stats = mock_dependencies

        # Add prompt_manager to mock agent
        mock_agent_with_tools.prompt_manager = MagicMock()
        mock_agent_with_tools.prompt_manager.get_system_message = MagicMock(
            return_value='Base system prompt'
        )

        controller = LangGraphController(
            workflow_path=str(workflow_file),
            agent=mock_agent_with_tools,
            sid='test-session',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        system_msg = controller._get_system_message_for_phase('planning')

        # Should mention planner tools
        assert 'search_codebase' in system_msg
        assert 'str_replace_editor' in system_msg
        assert 'think' in system_msg

        # Should mention phase
        assert 'PLANNING' in system_msg or 'planning' in system_msg

        # Should include workflow_control instructions
        assert 'workflow_control' in system_msg

    def test_format_tools_for_prompt(
        self,
        sample_workflow_with_tools,
        mock_agent_with_tools,
        mock_dependencies,
        tmp_path,
    ):
        """Test tool formatting for prompt."""
        # Write workflow config to temp file
        import yaml

        workflow_file = tmp_path / 'test_workflow.yaml'
        with open(workflow_file, 'w') as f:
            yaml.dump(sample_workflow_with_tools, f)

        event_stream, conversation_stats = mock_dependencies

        controller = LangGraphController(
            workflow_path=str(workflow_file),
            agent=mock_agent_with_tools,
            sid='test-session',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        tools = [
            {'function': {'name': 'tool1', 'description': 'First tool'}},
            {'function': {'name': 'tool2', 'description': 'Second tool'}},
        ]

        formatted = controller._format_tools_for_prompt(tools)

        assert 'tool1' in formatted
        assert 'tool2' in formatted
        assert 'First tool' in formatted
        assert 'Second tool' in formatted

    def test_format_empty_tools_list(
        self,
        sample_workflow_with_tools,
        mock_agent_with_tools,
        mock_dependencies,
        tmp_path,
    ):
        """Test formatting empty tools list."""
        # Write workflow config to temp file
        import yaml

        workflow_file = tmp_path / 'test_workflow.yaml'
        with open(workflow_file, 'w') as f:
            yaml.dump(sample_workflow_with_tools, f)

        event_stream, conversation_stats = mock_dependencies

        controller = LangGraphController(
            workflow_path=str(workflow_file),
            agent=mock_agent_with_tools,
            sid='test-session',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        formatted = controller._format_tools_for_prompt([])

        assert 'No tools available' in formatted
