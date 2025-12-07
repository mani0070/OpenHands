import os
import shutil

import pytest

from openhands.controller.state.control_flags import IterationControlFlag
from openhands.controller.state.state import State
from openhands.core.message import Message, TextContent
from openhands.events.observation.agent import MicroagentKnowledge
from openhands.microagent import BaseMicroagent
from openhands.utils.prompt import (
    ConversationInstructions,
    PromptManager,
    RepositoryInfo,
    RuntimeInfo,
)


@pytest.fixture
def prompt_dir(tmp_path):
    # Copy contents from "openhands/agenthub/codeact_agent" to the temp directory
    shutil.copytree(
        "openhands/agenthub/codeact_agent/prompts", tmp_path, dirs_exist_ok=True
    )

    # Return the temporary directory path
    return tmp_path


def test_prompt_manager_template_rendering(prompt_dir):
    """Test PromptManager's template rendering functionality."""
    # Create temporary template files
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("""System prompt: bar""")
    with open(os.path.join(prompt_dir, "user_prompt.j2"), "w") as f:
        f.write("User prompt: foo")
    with open(os.path.join(prompt_dir, "additional_info.j2"), "w") as f:
        f.write("""
{% if repository_info %}
<REPOSITORY_INFO>
At the user's request, repository {{ repository_info.repo_name }} has been cloned to the current working directory {{ repository_info.repo_directory }}.
</REPOSITORY_INFO>
{% endif %}
""")

    # Test without GitHub repo
    manager = PromptManager(prompt_dir)
    assert manager.get_system_message() == "System prompt: bar"
    assert manager.get_example_user_message() == "User prompt: foo"

    # Test with GitHub repo
    manager = PromptManager(prompt_dir=prompt_dir)
    repo_info = RepositoryInfo(
        repo_name="owner/repo", repo_directory="/workspace/repo", branch_name="main"
    )

    # verify its parts are rendered
    system_msg = manager.get_system_message()
    assert "System prompt: bar" in system_msg

    # Test building additional info
    additional_info = manager.build_workspace_context(
        repository_info=repo_info,
        runtime_info=None,
        repo_instructions="",
        conversation_instructions=None,
    )
    assert "<REPOSITORY_INFO>" in additional_info
    assert (
        "At the user's request, repository owner/repo has been cloned to the current working directory /workspace/repo."
        in additional_info
    )
    assert "</REPOSITORY_INFO>" in additional_info
    assert manager.get_example_user_message() == "User prompt: foo"

    # Clean up temporary files
    os.remove(os.path.join(prompt_dir, "system_prompt.j2"))
    os.remove(os.path.join(prompt_dir, "user_prompt.j2"))
    os.remove(os.path.join(prompt_dir, "additional_info.j2"))


def test_prompt_manager_file_not_found(prompt_dir):
    """Test PromptManager behavior when a template file is not found."""
    # Test with a non-existent template
    with pytest.raises(FileNotFoundError):
        BaseMicroagent.load(
            os.path.join(prompt_dir, "micro", "non_existent_microagent.md")
        )


def test_build_microagent_info(prompt_dir):
    """Test the build_microagent_info method with the microagent_info.j2 template."""
    # Prepare a microagent_info.j2 template file if it doesn't exist
    template_path = os.path.join(prompt_dir, "microagent_info.j2")
    if not os.path.exists(template_path):
        with open(template_path, "w") as f:
            f.write("""{% for agent_info in triggered_agents %}
<EXTRA_INFO>
The following information has been included based on a keyword match for "{{ agent_info.trigger }}".
It may or may not be relevant to the user's request.

{{ agent_info.content }}
</EXTRA_INFO>
{% endfor %}
""")

    # Initialize the PromptManager
    manager = PromptManager(prompt_dir=prompt_dir)

    # Test with a single triggered agent
    triggered_agents = [
        MicroagentKnowledge(
            name="test_agent1",
            trigger="keyword1",
            content="This is information from agent 1",
        )
    ]
    result = manager.build_microagent_info(triggered_agents)
    expected = """<EXTRA_INFO>
The following information has been included based on a keyword match for "keyword1".
It may or may not be relevant to the user's request.

This is information from agent 1
</EXTRA_INFO>"""
    assert result.strip() == expected.strip()

    # Test with multiple triggered agents
    triggered_agents = [
        MicroagentKnowledge(
            name="test_agent1",
            trigger="keyword1",
            content="This is information from agent 1",
        ),
        MicroagentKnowledge(
            name="test_agent2",
            trigger="keyword2",
            content="This is information from agent 2",
        ),
    ]
    result = manager.build_microagent_info(triggered_agents)
    expected = """<EXTRA_INFO>
The following information has been included based on a keyword match for "keyword1".
It may or may not be relevant to the user's request.

This is information from agent 1
</EXTRA_INFO>

<EXTRA_INFO>
The following information has been included based on a keyword match for "keyword2".
It may or may not be relevant to the user's request.

This is information from agent 2
</EXTRA_INFO>"""
    assert result.strip() == expected.strip()

    # Test with no triggered agents
    result = manager.build_microagent_info([])
    assert result.strip() == ""


def test_add_turns_left_reminder(prompt_dir):
    """Test adding turns left reminder to messages."""
    # Initialize the PromptManager
    manager = PromptManager(prompt_dir=prompt_dir)

    # Create a State object with specific iteration values
    state = State(
        iteration_flag=IterationControlFlag(
            current_value=3, max_value=10, limit_increase_amount=10
        )
    )

    # Create a list of messages with a user message
    user_message = Message(role="user", content=[TextContent(text="User content")])
    assistant_message = Message(
        role="assistant", content=[TextContent(text="Assistant content")]
    )
    messages = [assistant_message, user_message]

    # Add turns left reminder
    manager.add_turns_left_reminder(messages, state)

    # Check that the reminder was added to the latest user message
    assert len(user_message.content) == 2
    assert (
        "ENVIRONMENT REMINDER: You have 7 turns left to complete the task."
        in user_message.content[1].text
    )


def test_build_workspace_context_with_repo_and_runtime(prompt_dir):
    """Test building additional info with repository and runtime information."""
    # Create an additional_info.j2 template file
    with open(os.path.join(prompt_dir, "additional_info.j2"), "w") as f:
        f.write("""
{% if repository_info %}
<REPOSITORY_INFO>
At the user's request, repository {{ repository_info.repo_name }} has been cloned to directory {{ repository_info.repo_directory }}.
</REPOSITORY_INFO>
{% endif %}

{% if repository_instructions %}
<REPOSITORY_INSTRUCTIONS>
{{ repository_instructions }}
</REPOSITORY_INSTRUCTIONS>
{% endif %}

{% if runtime_info and (runtime_info.available_hosts or runtime_info.additional_agent_instructions) -%}
<RUNTIME_INFORMATION>
{% if runtime_info.available_hosts %}
The user has access to the following hosts for accessing a web application,
each of which has a corresponding port:
{% for host, port in runtime_info.available_hosts.items() %}
* {{ host }} (port {{ port }})
{% endfor %}
{% endif %}

{% if runtime_info.additional_agent_instructions %}
{{ runtime_info.additional_agent_instructions }}
{% endif %}

Today's date is {{ runtime_info.date }}
</RUNTIME_INFORMATION>
{% if conversation_instructions.content %}
<CONVERSATION_INSTRUCTIONS>
{{ conversation_instructions.content }}
</CONVERSATION_INSTRUCTIONS>
{% endif %}
{% endif %}
""")

    # Initialize the PromptManager
    manager = PromptManager(prompt_dir=prompt_dir)

    # Create repository and runtime information
    repo_info = RepositoryInfo(
        repo_name="owner/repo", repo_directory="/workspace/repo", branch_name="main"
    )
    runtime_info = RuntimeInfo(
        date="02/12/1232",
        available_hosts={"example.com": 8080},
        additional_agent_instructions="You know everything about this runtime.",
        working_dir="/workspace",
    )
    repo_instructions = "This repository contains important code."

    conversation_instructions = ConversationInstructions(content="additional context")

    # Build additional info
    result = manager.build_workspace_context(
        repository_info=repo_info,
        runtime_info=runtime_info,
        repo_instructions=repo_instructions,
        conversation_instructions=conversation_instructions,
    )

    # Check that all information is included
    assert "<REPOSITORY_INFO>" in result
    assert "owner/repo" in result
    assert "/workspace/repo" in result
    assert "<REPOSITORY_INSTRUCTIONS>" in result
    assert "This repository contains important code." in result
    assert "<RUNTIME_INFORMATION>" in result
    assert "example.com (port 8080)" in result
    assert "You know everything about this runtime." in result
    assert "Today's date is 02/12/1232" in result
    assert "additional context" in result

    # Clean up
    os.remove(os.path.join(prompt_dir, "additional_info.j2"))


def test_prompt_manager_initialization_error():
    """Test that PromptManager raises an error if the prompt directory is not set."""
    with pytest.raises(ValueError, match="Prompt directory is not set"):
        PromptManager(None)


def test_prompt_manager_custom_system_prompt_filename(prompt_dir):
    """Test that PromptManager can use a custom system prompt filename."""
    # Create a custom system prompt file
    with open(os.path.join(prompt_dir, "custom_system.j2"), "w") as f:
        f.write("Custom system prompt: {{ custom_var }}")

    # Create default system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("Default system prompt")

    # Test with custom system prompt filename
    manager = PromptManager(
        prompt_dir=prompt_dir, system_prompt_filename="custom_system.j2"
    )
    system_msg = manager.get_system_message()
    assert "Custom system prompt:" in system_msg

    # Test without custom system prompt filename (should use default)
    manager_default = PromptManager(prompt_dir=prompt_dir)
    default_msg = manager_default.get_system_message()
    assert "Default system prompt" in default_msg

    # Clean up
    os.remove(os.path.join(prompt_dir, "custom_system.j2"))
    os.remove(os.path.join(prompt_dir, "system_prompt.j2"))


def test_prompt_manager_custom_system_prompt_filename_not_found(prompt_dir):
    """Test that PromptManager raises an error if custom system prompt file is not found."""
    with pytest.raises(
        FileNotFoundError,
        match=r"Prompt file .*/non_existent\.j2 not found",
    ):
        PromptManager(prompt_dir=prompt_dir, system_prompt_filename="non_existent.j2")


def test_jinja2_template_inheritance(prompt_dir):
    """Test that PromptManager._load_template works with Jinja2 template inclusion.

    This test demonstrates that we can use {% include %} to import a base system_prompt.j2
    into other templates without defining any blocks in the base template, and that
    PromptManager._load_template can load these templates correctly.
    """
    # Create base system prompt template (no blocks defined here)
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("""You are OpenHands agent, a helpful AI assistant that can interact with a computer to solve tasks.

<ROLE>
Your primary role is to assist users by executing commands, modifying code, and solving technical problems effectively.
</ROLE>
""")

    # Create interactive system prompt that imports the base template and adds content
    with open(os.path.join(prompt_dir, "system_prompt_interactive.j2"), "w") as f:
        f.write("""{% include "system_prompt.j2" %}

<INTERACTION_RULES>
1. Always respond in a friendly, helpful manner
2. Ask clarifying questions when needed
3. Provide step-by-step explanations
</INTERACTION_RULES>
""")

    # Create long horizon system prompt that imports the base template and adds content
    with open(os.path.join(prompt_dir, "system_prompt_long_horizon.j2"), "w") as f:
        f.write("""{% include "system_prompt.j2" %}

<TASK_MANAGEMENT>
1. Break down complex tasks into smaller steps
2. Track progress through a TODO list
3. Focus on one task at a time
</TASK_MANAGEMENT>
""")

    # Test PromptManager._load_template with base system prompt
    base_manager = PromptManager(prompt_dir=prompt_dir)
    base_template = base_manager._load_template("system_prompt.j2")
    base_msg = base_template.render().strip()
    assert "You are OpenHands agent" in base_msg
    assert "<ROLE>" in base_msg
    assert "<INTERACTION_RULES>" not in base_msg
    assert "<TASK_MANAGEMENT>" not in base_msg

    # Test PromptManager._load_template with interactive system prompt
    interactive_manager = PromptManager(
        prompt_dir=prompt_dir, system_prompt_filename="system_prompt_interactive.j2"
    )
    interactive_template = interactive_manager._load_template(
        "system_prompt_interactive.j2"
    )
    interactive_msg = interactive_template.render().strip()
    assert "You are OpenHands agent" in interactive_msg
    assert "<ROLE>" in interactive_msg
    assert "<INTERACTION_RULES>" in interactive_msg
    assert "Ask clarifying questions when needed" in interactive_msg
    assert "<TASK_MANAGEMENT>" not in interactive_msg

    # Test PromptManager._load_template with long horizon system prompt
    long_horizon_manager = PromptManager(
        prompt_dir=prompt_dir, system_prompt_filename="system_prompt_long_horizon.j2"
    )
    long_horizon_template = long_horizon_manager._load_template(
        "system_prompt_long_horizon.j2"
    )
    long_horizon_msg = long_horizon_template.render().strip()
    assert "You are OpenHands agent" in long_horizon_msg
    assert "<ROLE>" in long_horizon_msg
    assert "<INTERACTION_RULES>" not in long_horizon_msg
    assert "<TASK_MANAGEMENT>" in long_horizon_msg
    assert "Track progress through a TODO list" in long_horizon_msg

    # Clean up
    os.remove(os.path.join(prompt_dir, "system_prompt.j2"))
    os.remove(os.path.join(prompt_dir, "system_prompt_interactive.j2"))
    os.remove(os.path.join(prompt_dir, "system_prompt_long_horizon.j2"))


def test_prompt_manager_cli_mode_context(prompt_dir):
    """Test that PromptManager.get_system_message() supports cli_mode context parameter."""
    # Create a system prompt template that uses cli_mode conditional
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("""You are OpenHands agent.

{% if cli_mode %}
<CLI_MODE>
You are running in CLI mode. Direct file system access is available.
</CLI_MODE>
{% else %}
<SANDBOX_MODE>
You are running inside sandbox. Container-scoped operations are available.
</SANDBOX_MODE>
{% endif %}

<COMMON_INSTRUCTIONS>
Always be helpful and follow user instructions.
</COMMON_INSTRUCTIONS>""")

    manager = PromptManager(prompt_dir)

    # Test with cli_mode=True
    cli_message = manager.get_system_message(cli_mode=True)
    assert "You are OpenHands agent" in cli_message
    assert "<CLI_MODE>" in cli_message
    assert "CLI mode" in cli_message
    assert "Direct file system access" in cli_message
    assert "<SANDBOX_MODE>" not in cli_message
    assert "inside sandbox" not in cli_message
    assert "<COMMON_INSTRUCTIONS>" in cli_message

    # Test with cli_mode=False
    sandbox_message = manager.get_system_message(cli_mode=False)
    assert "You are OpenHands agent" in sandbox_message
    assert "<SANDBOX_MODE>" in sandbox_message
    assert "inside sandbox" in sandbox_message
    assert "Container-scoped operations" in sandbox_message
    assert "<CLI_MODE>" not in sandbox_message
    assert "CLI mode" not in sandbox_message
    assert "<COMMON_INSTRUCTIONS>" in sandbox_message

    # Test without cli_mode parameter (backward compatibility)
    default_message = manager.get_system_message()
    assert "You are OpenHands agent" in default_message
    assert "<COMMON_INSTRUCTIONS>" in default_message
    # Without cli_mode, the conditional should evaluate to False
    assert "<SANDBOX_MODE>" in default_message
    assert "<CLI_MODE>" not in default_message

    # Test with additional context parameters
    mixed_message = manager.get_system_message(cli_mode=True, custom_var="test_value")
    assert "<CLI_MODE>" in mixed_message
    assert "<COMMON_INSTRUCTIONS>" in mixed_message

    # Verify messages are different based on cli_mode
    assert cli_message != sandbox_message
    assert len(cli_message) != len(sandbox_message)

    # Clean up
    os.remove(os.path.join(prompt_dir, "system_prompt.j2"))


def test_error_template_loading(prompt_dir):
    """Test that error templates are loaded correctly."""
    # Create error template files
    with open(os.path.join(prompt_dir, "error_syntax.j2"), "w") as f:
        f.write("Syntax error: {{ error_output }}")
    with open(os.path.join(prompt_dir, "error_timeout.j2"), "w") as f:
        f.write("Timeout error for command: {{ command }}")
    with open(os.path.join(prompt_dir, "error_blocked.j2"), "w") as f:
        f.write("Blocked action: {{ reason }}")
    with open(os.path.join(prompt_dir, "error_format.j2"), "w") as f:
        f.write("Format error: {{ error_details }}")
    with open(os.path.join(prompt_dir, "error_default.j2"), "w") as f:
        f.write("Default error: {{ error_message }}")
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")
    with open(os.path.join(prompt_dir, "user_prompt.j2"), "w") as f:
        f.write("User prompt")

    manager = PromptManager(prompt_dir)

    # Verify error templates are loaded
    assert "syntax_error" in manager.error_templates
    assert "timeout_error" in manager.error_templates
    assert "blocked_action" in manager.error_templates
    assert "format_error" in manager.error_templates
    assert manager.default_error_template is not None

    # Clean up
    for filename in [
        "error_syntax.j2",
        "error_timeout.j2",
        "error_blocked.j2",
        "error_format.j2",
        "error_default.j2",
        "system_prompt.j2",
        "user_prompt.j2",
    ]:
        os.remove(os.path.join(prompt_dir, filename))


def test_error_message_rendering(prompt_dir):
    """Test that error messages are rendered correctly with context."""
    # Create error template files
    with open(os.path.join(prompt_dir, "error_syntax.j2"), "w") as f:
        f.write("Syntax error detected:\n{{ error_output }}\nPlease fix the syntax.")
    with open(os.path.join(prompt_dir, "error_timeout.j2"), "w") as f:
        f.write('Command "{{ command }}" timed out after {{ timeout }} seconds.')
    with open(os.path.join(prompt_dir, "error_blocked.j2"), "w") as f:
        f.write("Action blocked due to: {{ reason }}")
    with open(os.path.join(prompt_dir, "error_default.j2"), "w") as f:
        f.write("Error occurred: {{ error_message }}")
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")
    with open(os.path.join(prompt_dir, "user_prompt.j2"), "w") as f:
        f.write("User prompt")

    manager = PromptManager(prompt_dir)

    # Test syntax error rendering
    syntax_msg = manager.get_error_message(
        "syntax_error", error_output="bash: syntax error near unexpected token"
    )
    assert "Syntax error detected:" in syntax_msg
    assert "bash: syntax error near unexpected token" in syntax_msg
    assert "Please fix the syntax." in syntax_msg

    # Test timeout error rendering
    timeout_msg = manager.get_error_message(
        "timeout_error", command="long_running_script.sh", timeout=30
    )
    assert "long_running_script.sh" in timeout_msg
    assert "30" in timeout_msg
    assert "timed out" in timeout_msg

    # Test blocked action rendering
    blocked_msg = manager.get_error_message("blocked_action", reason="filesystem")
    assert "Action blocked due to: filesystem" in blocked_msg

    # Test default error rendering
    default_msg = manager.get_error_message(
        "unknown_error", error_message="Something went wrong"
    )
    assert "Error occurred: Something went wrong" in default_msg

    # Clean up
    for filename in [
        "error_syntax.j2",
        "error_timeout.j2",
        "error_blocked.j2",
        "error_default.j2",
        "system_prompt.j2",
        "user_prompt.j2",
    ]:
        os.remove(os.path.join(prompt_dir, filename))


def test_error_template_fallback(prompt_dir):
    """Test that PromptManager falls back to default template when specific template is missing."""
    manager = PromptManager(prompt_dir)

    # Test that get_error_message uses specific template if available
    # or falls back to default for unknown types
    error_msg = manager.get_error_message(
        "unknown_custom_error", error_message="Some custom error"
    )
    assert "Some custom error" in error_msg


def test_error_template_missing_default(prompt_dir):
    """Test that PromptManager creates a simple default template when error_default.j2 is missing."""
    # Don't create error_default.j2
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")
    with open(os.path.join(prompt_dir, "user_prompt.j2"), "w") as f:
        f.write("User prompt")

    manager = PromptManager(prompt_dir)

    # Verify default template was created programmatically
    assert manager.default_error_template is not None

    # Test that it works
    error_msg = manager.get_error_message(
        "unknown_error", error_message="Test error message"
    )
    assert "Test error message" in error_msg

    # Clean up
    for filename in ["system_prompt.j2", "user_prompt.j2"]:
        os.remove(os.path.join(prompt_dir, filename))


def test_instance_prompt_rendering():
    """Test instance_prompt.j2 template rendering with various contexts."""
    from jinja2 import Environment, BaseLoader

    template_str = """<TASK_DESCRIPTION>
{{ task_description }}
</TASK_DESCRIPTION>
{% if repository_info %}
<REPOSITORY_CONTEXT>
Repository: {{ repository_info.repo_name }}
</REPOSITORY_CONTEXT>
{% endif %}"""

    env = Environment(loader=BaseLoader())
    instance_template = env.from_string(template_str)

    # Test with task description only
    result = instance_template.render(task_description="Fix the bug in main.py")
    assert "<TASK_DESCRIPTION>" in result
    assert "Fix the bug in main.py" in result
    assert "<REPOSITORY_CONTEXT>" not in result

    # Test with repository info
    repo_info = RepositoryInfo()
    repo_info.repo_name = "test-repo"
    result = instance_template.render(
        task_description="Implement feature X", repository_info=repo_info
    )
    assert "Implement feature X" in result
    assert "<REPOSITORY_CONTEXT>" in result
    assert "test-repo" in result


def test_demonstration_template_rendering():
    """Test demonstration.j2 template rendering."""
    from jinja2 import Environment, BaseLoader

    template_str = """<DEMONSTRATION_EXAMPLE>
Example of systematic problem-solving workflow
</DEMONSTRATION_EXAMPLE>"""

    env = Environment(loader=BaseLoader())
    demo_template = env.from_string(template_str)

    result = demo_template.render()
    assert "<DEMONSTRATION_EXAMPLE>" in result
    assert "systematic problem-solving workflow" in result


def test_swe_agent_system_prompt_rendering():
    """Test SWEAgent system prompt with state variables."""
    from jinja2 import Environment, BaseLoader

    template_str = """<STATE_AWARENESS>
{% if working_dir %}Working Directory: {{ working_dir }}{% endif %}
{% if open_file %}Open File: {{ open_file }}{% endif %}
{% if last_command %}Last Command: {{ last_command }}{% endif %}
</STATE_AWARENESS>"""

    env = Environment(loader=BaseLoader())
    system_template = env.from_string(template_str)

    # Test with no state variables
    result = system_template.render()
    assert "<STATE_AWARENESS>" in result

    # Test with state variables
    result = system_template.render(
        working_dir="/workspace/src", open_file="main.py", last_command="python test.py"
    )
    assert "Working Directory: /workspace/src" in result
    assert "Open File: main.py" in result
    assert "Last Command: python test.py" in result


# ============================================================================
# Task 5: Enhanced PromptManager Integration Tests
# ============================================================================


def test_prompt_manager_instance_template_loading(prompt_dir):
    """Test that instance template is loaded correctly when available."""
    # Create instance template file
    instance_template_path = os.path.join(prompt_dir, "instance_prompt.j2")
    with open(instance_template_path, "w") as f:
        f.write("""<TASK>
{{ task_description }}
</TASK>
{% if repository_info %}
<REPOSITORY>{{ repository_info.repo_name }}</REPOSITORY>
{% endif %}""")

    # Create minimal system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    # Check that instance template was loaded
    assert manager.has_instance_template()
    assert manager.instance_template is not None


def test_prompt_manager_instance_template_missing(prompt_dir):
    """Test that PromptManager works when instance template is not available."""
    # Remove instance template if it exists
    instance_template_path = os.path.join(prompt_dir, "instance_prompt.j2")
    if os.path.exists(instance_template_path):
        os.remove(instance_template_path)
    
    # Create minimal system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    # Check that instance template is None
    assert not manager.has_instance_template()
    assert manager.instance_template is None


def test_prompt_manager_demonstration_template_loading(prompt_dir):
    """Test that demonstration template is loaded correctly when available."""
    # Create demonstration template file
    demo_template_path = os.path.join(prompt_dir, "demonstration.j2")
    with open(demo_template_path, "w") as f:
        f.write("""<DEMONSTRATION>
Example: Step-by-step problem solving
</DEMONSTRATION>""")

    # Create minimal system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    # Check that demonstration template was loaded
    assert manager.has_demonstration_template()
    assert manager.demonstration_template is not None


def test_prompt_manager_demonstration_template_missing(prompt_dir):
    """Test that PromptManager works when demonstration template is not available."""
    # Remove demonstration template if it exists
    demo_template_path = os.path.join(prompt_dir, "demonstration.j2")
    if os.path.exists(demo_template_path):
        os.remove(demo_template_path)
    
    # Create minimal system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    # Check that demonstration template is None
    assert not manager.has_demonstration_template()
    assert manager.demonstration_template is None


def test_prompt_manager_next_step_template_loading(prompt_dir):
    """Test that next-step template is loaded correctly when available."""
    # Create next-step template file
    next_step_template_path = os.path.join(prompt_dir, "next_step.j2")
    with open(next_step_template_path, "w") as f:
        f.write("""<CURRENT_STATE>
Working Dir: {{ working_dir }}
</CURRENT_STATE>
<OBSERVATION>
{{ observation }}
</OBSERVATION>""")

    # Create minimal system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    # Check that next-step template was loaded
    assert manager.has_next_step_template()
    assert manager.next_step_template is not None


def test_prompt_manager_next_step_template_missing(prompt_dir):
    """Test that PromptManager works when next-step template is not available."""
    # Remove next-step template if it exists
    next_step_template_path = os.path.join(prompt_dir, "next_step.j2")
    if os.path.exists(next_step_template_path):
        os.remove(next_step_template_path)
    
    # Create minimal system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    # Check that next-step template is None
    assert not manager.has_next_step_template()
    assert manager.next_step_template is None


def test_get_instance_message_with_template(prompt_dir):
    """Test get_instance_message() renders correctly when template exists."""
    # Create instance template
    instance_template_path = os.path.join(prompt_dir, "instance_prompt.j2")
    with open(instance_template_path, "w") as f:
        f.write("""<TASK_DESCRIPTION>
{{ task_description }}
</TASK_DESCRIPTION>
{% if repository_info %}
<REPOSITORY>
Name: {{ repository_info.repo_name }}
{% endif %}""")

    # Create minimal system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    # Test with just task description
    result = manager.get_instance_message(task_description="Fix bug in main.py")
    assert "<TASK_DESCRIPTION>" in result
    assert "Fix bug in main.py" in result
    assert "<REPOSITORY>" not in result

    # Test with repository info
    repo_info = RepositoryInfo(repo_name="test-repo")
    result = manager.get_instance_message(
        task_description="Implement feature X", repository_info=repo_info
    )
    assert "<TASK_DESCRIPTION>" in result
    assert "Implement feature X" in result
    assert "<REPOSITORY>" in result
    assert "test-repo" in result


def test_get_instance_message_without_template(prompt_dir):
    """Test get_instance_message() returns empty string when template doesn't exist."""
    # Remove instance template if it exists
    instance_template_path = os.path.join(prompt_dir, "instance_prompt.j2")
    if os.path.exists(instance_template_path):
        os.remove(instance_template_path)
    
    # Create minimal system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    # Should return empty string
    result = manager.get_instance_message(task_description="Some task")
    assert result == ""


def test_get_demonstration_message_with_template(prompt_dir):
    """Test get_demonstration_message() renders correctly when template exists."""
    # Create demonstration template
    demo_template_path = os.path.join(prompt_dir, "demonstration.j2")
    with open(demo_template_path, "w") as f:
        f.write("""<DEMONSTRATION_EXAMPLE>
Step 1: Explore the codebase
Step 2: Understand the problem
Step 3: Implement solution
Step 4: Verify with tests
</DEMONSTRATION_EXAMPLE>

<COMMON_PATTERNS>
Pattern 1: Use find to locate files
Pattern 2: Use grep to search content
</COMMON_PATTERNS>""")

    # Create minimal system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    result = manager.get_demonstration_message()
    assert "<DEMONSTRATION_EXAMPLE>" in result
    assert "Step 1: Explore the codebase" in result
    assert "<COMMON_PATTERNS>" in result
    assert "Pattern 1: Use find to locate files" in result


def test_get_demonstration_message_without_template(prompt_dir):
    """Test get_demonstration_message() returns empty string when template doesn't exist."""
    # Create minimal system prompt without demonstration template
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    # Should return empty string
    result = manager.get_demonstration_message()
    assert result == ""


def test_get_next_step_message_with_template(prompt_dir):
    """Test get_next_step_message() renders correctly when template exists."""
    # Create next-step template
    next_step_template_path = os.path.join(prompt_dir, "next_step.j2")
    with open(next_step_template_path, "w") as f:
        f.write("""<CURRENT_STATE>
Working Directory: {{ working_dir }}
Open File: {{ open_file }}
Last Command: {{ last_command }}
Exit Code: {{ last_exit_code }}
Modified Files: {{ modified_files }}
</CURRENT_STATE>

<LAST_OBSERVATION>
{{ observation }}
</LAST_OBSERVATION>

<NEXT_STEP_GUIDANCE>
Consider your next action carefully based on the above state and observation.
</NEXT_STEP_GUIDANCE>""")

    # Create minimal system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    result = manager.get_next_step_message(
        working_dir="/workspace/src",
        open_file="main.py",
        last_command="python test.py",
        last_exit_code=0,
        modified_files="main.py, utils.py",
        observation="Tests passed successfully",
    )

    assert "<CURRENT_STATE>" in result
    assert "Working Directory: /workspace/src" in result
    assert "Open File: main.py" in result
    assert "Last Command: python test.py" in result
    assert "Exit Code: 0" in result
    assert "Modified Files: main.py, utils.py" in result
    assert "<LAST_OBSERVATION>" in result
    assert "Tests passed successfully" in result
    assert "<NEXT_STEP_GUIDANCE>" in result


def test_get_next_step_message_without_template(prompt_dir):
    """Test get_next_step_message() returns empty string when template doesn't exist."""
    # Remove next-step template if it exists
    next_step_template_path = os.path.join(prompt_dir, "next_step.j2")
    if os.path.exists(next_step_template_path):
        os.remove(next_step_template_path)
    
    # Create minimal system prompt
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    manager = PromptManager(prompt_dir)

    # Should return empty string
    result = manager.get_next_step_message(
        working_dir="/workspace", observation="Some observation"
    )
    assert result == ""


def test_all_templates_loaded_together(prompt_dir):
    """Test that all templates can be loaded together without conflicts."""
    # Create all template files
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt with {{ working_dir }}")

    with open(os.path.join(prompt_dir, "instance_prompt.j2"), "w") as f:
        f.write("<TASK>{{ task_description }}</TASK>")

    with open(os.path.join(prompt_dir, "demonstration.j2"), "w") as f:
        f.write("<DEMO>Example demonstrations</DEMO>")

    with open(os.path.join(prompt_dir, "next_step.j2"), "w") as f:
        f.write("<STATE>{{ working_dir }}</STATE>")

    with open(os.path.join(prompt_dir, "error_syntax.j2"), "w") as f:
        f.write("Syntax error: {{ error_output }}")

    with open(os.path.join(prompt_dir, "error_default.j2"), "w") as f:
        f.write("Error: {{ error_message }}")

    # Load all templates
    manager = PromptManager(prompt_dir)

    # Verify all templates are available
    assert manager.system_template is not None
    assert manager.has_instance_template()
    assert manager.has_demonstration_template()
    assert manager.has_next_step_template()
    assert len(manager.error_templates) > 0

    # Test rendering each template type
    system_msg = manager.get_system_message(working_dir="/workspace")
    assert "System prompt with /workspace" in system_msg

    instance_msg = manager.get_instance_message(task_description="Test task")
    assert "<TASK>Test task</TASK>" in instance_msg

    demo_msg = manager.get_demonstration_message()
    assert "<DEMO>Example demonstrations</DEMO>" in demo_msg

    next_step_msg = manager.get_next_step_message(working_dir="/workspace")
    assert "<STATE>/workspace</STATE>" in next_step_msg

    error_msg = manager.get_error_message("syntax_error", error_output="bash error")
    assert "Syntax error: bash error" in error_msg


def test_template_backward_compatibility(prompt_dir):
    """Test that PromptManager maintains backward compatibility without new templates."""
    # Remove new optional templates if they exist
    for template in ['instance_prompt.j2', 'demonstration.j2', 'next_step.j2']:
        template_path = os.path.join(prompt_dir, template)
        if os.path.exists(template_path):
            os.remove(template_path)
    
    # Create only traditional templates (system, user, additional_info, microagent_info)
    with open(os.path.join(prompt_dir, "system_prompt.j2"), "w") as f:
        f.write("System prompt")

    with open(os.path.join(prompt_dir, "user_prompt.j2"), "w") as f:
        f.write("User prompt")

    with open(os.path.join(prompt_dir, "additional_info.j2"), "w") as f:
        f.write("Additional info")

    with open(os.path.join(prompt_dir, "microagent_info.j2"), "w") as f:
        f.write("Microagent info")

    # PromptManager should work without errors
    manager = PromptManager(prompt_dir)

    # Traditional methods should work
    assert manager.get_system_message() == "System prompt"
    assert manager.get_example_user_message() == "User prompt"

    # New methods should return empty strings gracefully
    assert manager.get_instance_message(task_description="test") == ""
    assert manager.get_demonstration_message() == ""
    assert manager.get_next_step_message(observation="test") == ""

    # Template checks should return False
    assert not manager.has_instance_template()
    assert not manager.has_demonstration_template()
    assert not manager.has_next_step_template()


# ============================================================================
# Phase 2A/2B Tests - Error Templates, Versioning, and A/B Testing
# ============================================================================


def test_error_template_loading(prompt_dir):
    """Test that error templates are loaded correctly."""
    manager = PromptManager(prompt_dir)
    
    # Error templates should be loaded
    assert isinstance(manager.error_templates, dict)
    
    # Check that the templates we created exist
    assert 'syntax_error' in manager.error_templates
    assert 'timeout_error' in manager.error_templates
    assert 'blocked_action' in manager.error_templates
    assert 'format_error' in manager.error_templates


def test_get_error_message_syntax(prompt_dir):
    """Test rendering syntax error messages."""
    manager = PromptManager(prompt_dir)
    
    error_msg = manager.get_error_message(
        'syntax_error',
        error_output='bash: line 1: unexpected EOF while looking for matching `"\'',
    )
    
    assert 'SYNTAX ERROR' in error_msg
    assert 'unexpected EOF' in error_msg
    assert 'GUIDANCE' in error_msg
    assert 'Quotes' in error_msg or 'quotes' in error_msg


def test_get_error_message_timeout(prompt_dir):
    """Test rendering timeout error messages."""
    manager = PromptManager(prompt_dir)
    
    error_msg = manager.get_error_message(
        'timeout_error',
        command='while true; do echo test; done',
        timeout=30,
    )
    
    assert 'TIMEOUT' in error_msg
    assert 'while true' in error_msg
    assert '30' in error_msg
    assert 'GUIDANCE' in error_msg or 'STRATEGIES' in error_msg


def test_get_error_message_blocked(prompt_dir):
    """Test rendering blocked action error messages."""
    manager = PromptManager(prompt_dir)
    
    error_msg = manager.get_error_message(
        'blocked_action',
        action='rm -rf /',
        reason='dangerous_command',
    )
    
    assert 'BLOCKED' in error_msg
    assert 'rm -rf' in error_msg
    assert 'GUIDANCE' in error_msg or 'SAFE' in error_msg


def test_get_error_message_format(prompt_dir):
    """Test rendering format error messages."""
    manager = PromptManager(prompt_dir)
    
    error_msg = manager.get_error_message(
        'format_error',
        error_message='Missing closing tag for <execute_bash>',
    )
    
    assert 'FORMAT' in error_msg
    assert 'Missing closing tag' in error_msg
    assert 'GUIDANCE' in error_msg or 'FORMATTING' in error_msg


def test_get_error_message_default(prompt_dir):
    """Test fallback to default error template for unknown error types."""
    manager = PromptManager(prompt_dir)
    
    error_msg = manager.get_error_message(
        'unknown_error_type',
        error_message='Something went wrong',
    )
    
    assert 'error' in error_msg.lower()
    assert 'Something went wrong' in error_msg


def test_instance_template_rendering(prompt_dir):
    """Test instance template rendering with task context."""
    manager = PromptManager(prompt_dir)
    
    if manager.has_instance_template():
        repo_info = RepositoryInfo(
            repo_name='test/repo',
            repo_directory='/workspace/test',
            branch_name='main',
        )
        
        instance_msg = manager.get_instance_message(
            task_description='Fix the bug in main.py',
            repository_info=repo_info,
            workspace_dir='/workspace',
        )
        
        assert 'Fix the bug in main.py' in instance_msg
        assert 'test/repo' in instance_msg or 'TASK' in instance_msg


def test_demonstration_template_rendering(prompt_dir):
    """Test demonstration template rendering."""
    manager = PromptManager(prompt_dir)
    
    if manager.has_demonstration_template():
        demonstrations = [
            {
                'description': 'Example 1: Simple bug fix',
                'content': 'Step 1: Identify the error\nStep 2: Fix the code',
                'outcome': 'Bug fixed successfully',
            }
        ]
        
        demo_msg = manager.get_demonstration_message(demonstrations=demonstrations)
        
        assert 'Example 1' in demo_msg or 'DEMONSTRATION' in demo_msg


def test_next_step_template_rendering(prompt_dir):
    """Test next-step template rendering with state."""
    manager = PromptManager(prompt_dir)
    
    if manager.has_next_step_template():
        next_step_msg = manager.get_next_step_message(
            working_dir='/workspace/project',
            open_file='/workspace/project/main.py',
            last_command='edit main.py',
            last_exit_code=0,
            modified_files=['main.py'],
            observation='File edited successfully',
        )
        
        assert (
            '/workspace/project' in next_step_msg or
            'main.py' in next_step_msg or
            'STATE' in next_step_msg
        )


def test_prompt_manager_from_config(prompt_dir):
    """Test loading PromptManager from a configuration file."""
    import yaml
    
    # Create a test configuration file
    config_path = os.path.join(prompt_dir, 'test_config.yaml')
    config_data = {
        'version': '1.0.0-test',
        'description': 'Test configuration',
        'features': {
            'error_templates': True,
            'state_tracking': True,
        },
        'templates': {
            'system_template_file': 'system_prompt.j2',
        },
        'metadata': {
            'author': 'Test Suite',
        },
    }
    
    with open(config_path, 'w') as f:
        yaml.dump(config_data, f)
    
    # Load manager from config
    manager = PromptManager.from_config(config_path)
    
    # Verify version and config are loaded
    assert manager.version == '1.0.0-test'
    assert manager.config['description'] == 'Test configuration'
    
    # Verify version info method
    version_info = manager.get_version_info()
    assert version_info['version'] == '1.0.0-test'
    assert version_info['features']['error_templates'] is True
    assert version_info['metadata']['author'] == 'Test Suite'
    
    # Clean up
    os.remove(config_path)


def test_prompt_manager_version_info_without_config(prompt_dir):
    """Test version info when not loaded from config."""
    manager = PromptManager(prompt_dir)
    
    version_info = manager.get_version_info()
    assert version_info['version'] == 'unknown'
    assert version_info['description'] == ''
    assert version_info['features'] == {}


def test_ab_testing_framework():
    """Test A/B testing framework basics."""
    from openhands.utils.ab_testing import (
        ABTestConfig,
        ABTestManager,
        TestResult,
        create_baseline_config,
    )
    
    # Create a test configuration
    config = create_baseline_config(
        name='test_ab',
        control_version='path/to/control.yaml',
        treatment_version='path/to/treatment.yaml',
        description='Test A/B configuration',
        allocation_percent=50,
    )
    
    assert config.name == 'test_ab'
    assert config.allocation_percent == 50
    assert config.enabled is True


def test_ab_testing_version_selection(prompt_dir):
    """Test consistent version selection based on instance ID."""
    from openhands.utils.ab_testing import ABTestConfig, ABTestManager
    import yaml
    
    # Create mock config files
    control_config = os.path.join(prompt_dir, 'control_v1.yaml')
    with open(control_config, 'w') as f:
        yaml.dump({'version': '1.0', 'templates': {}}, f)
    
    config = ABTestConfig(
        name='test',
        description='Test',
        control_version=control_config,
        treatment_version=control_config,  # Use same file for simplicity
        allocation_percent=50,
        enabled=False,  # Disable to avoid full initialization
    )
    
    manager = ABTestManager(config)
    
    # Test that same instance ID always gets same version
    version1, _ = manager.select_version('instance_123')
    version2, _ = manager.select_version('instance_123')
    assert version1 == version2
    
    # When disabled, should always return control
    assert version1 == 'control'


def test_ab_testing_result_recording():
    """Test recording and summarizing A/B test results."""
    from openhands.utils.ab_testing import ABTestConfig, ABTestManager, TestResult
    
    config = ABTestConfig(
        name='test',
        description='Test',
        control_version='control.yaml',
        treatment_version='treatment.yaml',
        allocation_percent=50,
        enabled=False,
    )
    
    manager = ABTestManager(config)
    
    # Record some test results
    manager.record_result(
        TestResult(
            instance_id='test1',
            version='control',
            success=True,
            completion_time=10.5,
            tool_calls=5,
            tokens_used=1000,
            error_count=0,
        )
    )
    
    manager.record_result(
        TestResult(
            instance_id='test2',
            version='treatment',
            success=True,
            completion_time=8.2,
            tool_calls=4,
            tokens_used=950,
            error_count=0,
        )
    )
    
    # Get summary
    summary = manager.get_summary()
    
    assert summary['test_name'] == 'test'
    assert summary['total_instances'] == 2
    assert summary['control']['count'] == 1
    assert summary['treatment']['count'] == 1
    assert summary['control']['success_rate'] == 1.0
    assert summary['treatment']['success_rate'] == 1.0


def test_ab_testing_save_and_load_results(tmp_path):
    """Test saving and loading A/B test results."""
    from openhands.utils.ab_testing import ABTestConfig, ABTestManager, TestResult
    
    config = ABTestConfig(
        name='test',
        description='Test',
        control_version='control.yaml',
        treatment_version='treatment.yaml',
        allocation_percent=50,
        enabled=False,
    )
    
    manager = ABTestManager(config)
    
    # Record a result
    manager.record_result(
        TestResult(
            instance_id='test1',
            version='control',
            success=True,
            completion_time=10.5,
            tool_calls=5,
        )
    )
    
    # Save results
    results_path = os.path.join(tmp_path, 'test_results.json')
    manager.save_results(results_path)
    
    assert os.path.exists(results_path)
    
    # Load results into new manager
    new_manager = ABTestManager(config)
    new_manager.load_results(results_path)
    
    assert len(new_manager.results) == 1
    assert new_manager.results[0].instance_id == 'test1'
    assert new_manager.results[0].version == 'control'


def test_prompt_manager_handles_missing_optional_templates(prompt_dir):
    """Test that PromptManager gracefully handles missing optional templates."""
    # Remove any optional template files that might exist
    optional_templates = [
        'instance_prompt.j2',
        'demonstration.j2',
        'next_step.j2',
        'error_syntax.j2',
        'error_timeout.j2',
        'error_blocked.j2',
        'error_format.j2',
    ]
    
    for template in optional_templates:
        template_path = os.path.join(prompt_dir, template)
        if os.path.exists(template_path):
            os.remove(template_path)
    
    # Should not raise an error
    manager = PromptManager(prompt_dir)
    
    # Optional templates should be None
    assert manager.instance_template is None or not manager.has_instance_template()
    assert manager.demonstration_template is None or not manager.has_demonstration_template()
    assert manager.next_step_template is None or not manager.has_next_step_template()
    
    # Should return empty strings for optional templates
    assert manager.get_instance_message(task_description='test') == ''
    assert manager.get_demonstration_message() == ''
    assert manager.get_next_step_message(observation='test') == ''
    
    # Error messages should still work (fallback to default)
    error_msg = manager.get_error_message('syntax_error', error_output='test error')
    assert len(error_msg) > 0
