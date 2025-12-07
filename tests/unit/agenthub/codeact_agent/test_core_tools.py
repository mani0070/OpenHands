"""Unit tests for the new core tools: pytest_coverage, search_codebase, and git_branch."""
import pytest

from openhands.agenthub.codeact_agent.tools.git_branch import create_git_branch_tool
from openhands.agenthub.codeact_agent.tools.pytest_coverage import (
    create_pytest_coverage_tool,
)
from openhands.agenthub.codeact_agent.tools.search_codebase import (
    create_search_codebase_tool,
)


def test_pytest_coverage_tool_creation():
    """Test that pytest coverage tool can be created."""
    tool = create_pytest_coverage_tool()
    assert tool is not None
    assert tool["type"] == "function"
    assert tool["function"]["name"] == "run_pytest_with_coverage"
    assert "test_path" in tool["function"]["parameters"]["properties"]
    assert "coverage_path" in tool["function"]["parameters"]["properties"]
    assert "timeout" in tool["function"]["parameters"]["properties"]


def test_pytest_coverage_tool_short_description():
    """Test that pytest coverage tool can be created with short description."""
    tool = create_pytest_coverage_tool(use_short_description=True)
    assert tool is not None
    assert len(tool["function"]["description"]) < 500


def test_search_codebase_tool_creation():
    """Test that search codebase tool can be created."""
    tool = create_search_codebase_tool()
    assert tool is not None
    assert tool["type"] == "function"
    assert tool["function"]["name"] == "search_codebase"
    assert "pattern" in tool["function"]["parameters"]["properties"]
    assert "path" in tool["function"]["parameters"]["properties"]
    assert "file_pattern" in tool["function"]["parameters"]["properties"]
    assert "regex" in tool["function"]["parameters"]["properties"]


def test_search_codebase_tool_short_description():
    """Test that search codebase tool can be created with short description."""
    tool = create_search_codebase_tool(use_short_description=True)
    assert tool is not None
    assert len(tool["function"]["description"]) < 500


def test_git_branch_tool_creation():
    """Test that git branch tool can be created."""
    tool = create_git_branch_tool()
    assert tool is not None
    assert tool["type"] == "function"
    assert tool["function"]["name"] == "git_create_branch"
    assert "branch_name" in tool["function"]["parameters"]["properties"]
    assert "checkout" in tool["function"]["parameters"]["properties"]
    assert "start_point" in tool["function"]["parameters"]["properties"]
    assert "force" in tool["function"]["parameters"]["properties"]


def test_git_branch_tool_short_description():
    """Test that git branch tool can be created with short description."""
    tool = create_git_branch_tool(use_short_description=True)
    assert tool is not None
    assert len(tool["function"]["description"]) < 500


def test_all_tools_have_security_risk():
    """Test that all new tools have security_risk parameter."""
    pytest_tool = create_pytest_coverage_tool()
    search_tool = create_search_codebase_tool()
    git_tool = create_git_branch_tool()

    for tool in [pytest_tool, search_tool, git_tool]:
        assert "security_risk" in tool["function"]["parameters"]["properties"]
        assert "security_risk" in tool["function"]["parameters"]["required"]


def test_all_tools_have_correct_required_fields():
    """Test that all tools have the correct required fields."""
    pytest_tool = create_pytest_coverage_tool()
    assert set(pytest_tool["function"]["parameters"]["required"]) == {
        "test_path",
        "security_risk",
    }

    search_tool = create_search_codebase_tool()
    assert set(search_tool["function"]["parameters"]["required"]) == {
        "pattern",
        "security_risk",
    }

    git_tool = create_git_branch_tool()
    assert set(git_tool["function"]["parameters"]["required"]) == {
        "branch_name",
        "security_risk",
    }
