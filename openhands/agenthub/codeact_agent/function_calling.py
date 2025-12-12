"""This file contains the function calling implementation for different actions.

This is similar to the functionality of `CodeActResponseParser`.
"""

import json

from litellm import (
    ModelResponse,
)

from openhands.agenthub.codeact_agent.tools import (
    BrowserTool,
    CondensationRequestTool,
    FinishTool,
    IPythonTool,
    LLMBasedFileEditTool,
    ThinkTool,
    create_cmd_run_tool,
    create_git_branch_tool,
    create_pytest_coverage_tool,
    create_search_codebase_tool,
    create_str_replace_editor_tool,
)
from openhands.agenthub.codeact_agent.tools.security_utils import RISK_LEVELS
from openhands.core.exceptions import (
    FunctionCallNotExistsError,
    FunctionCallValidationError,
)
from openhands.core.logger import openhands_logger as logger
from openhands.events.action import (
    Action,
    ActionSecurityRisk,
    AgentDelegateAction,
    AgentFinishAction,
    AgentThinkAction,
    BrowseInteractiveAction,
    CmdRunAction,
    FileEditAction,
    FileReadAction,
    IPythonRunCellAction,
    MessageAction,
    TaskTrackingAction,
)
from openhands.events.action.agent import CondensationRequestAction
from openhands.events.action.mcp import MCPAction
from openhands.events.event import FileEditSource, FileReadSource
from openhands.events.tool import ToolCallMetadata
from openhands.llm.tool_names import TASK_TRACKER_TOOL_NAME


def combine_thought(action: Action, thought: str) -> Action:
    if not hasattr(action, 'thought'):
        return action
    if thought and action.thought:
        action.thought = f'{thought}\n{action.thought}'
    elif thought:
        action.thought = thought
    return action


def set_security_risk(action: Action, arguments: dict) -> None:
    """Set the security risk level for the action."""

    # Set security_risk attribute if provided
    if 'security_risk' in arguments:
        if arguments['security_risk'] in RISK_LEVELS:
            if hasattr(action, 'security_risk'):
                action.security_risk = getattr(
                    ActionSecurityRisk, arguments['security_risk']
                )
        else:
            logger.warning(f'Invalid security_risk value: {arguments["security_risk"]}')


def response_to_actions(
    response: ModelResponse, mcp_tool_names: list[str] | None = None
) -> list[Action]:
    actions: list[Action] = []
    assert len(response.choices) == 1, 'Only one choice is supported for now'
    choice = response.choices[0]
    assistant_msg = choice.message
    if hasattr(assistant_msg, 'tool_calls') and assistant_msg.tool_calls:
        # Check if there's assistant_msg.content. If so, add it to the thought
        thought = ''
        if isinstance(assistant_msg.content, str):
            thought = assistant_msg.content
        elif isinstance(assistant_msg.content, list):
            for msg in assistant_msg.content:
                if msg['type'] == 'text':
                    thought += msg['text']

        # Process each tool call to OpenHands action
        for i, tool_call in enumerate(assistant_msg.tool_calls):
            action: Action
            logger.debug(f'Tool call in function_calling.py: {tool_call}')
            try:
                arguments = json.loads(tool_call.function.arguments)
            except json.decoder.JSONDecodeError as e:
                raise FunctionCallValidationError(
                    f'Failed to parse tool call arguments: {tool_call.function.arguments}'
                ) from e

            # ================================================
            # CmdRunTool (Bash)
            # ================================================

            if tool_call.function.name == create_cmd_run_tool()['function']['name']:
                if 'command' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "command" in tool call {tool_call.function.name}'
                    )
                # convert is_input to boolean
                is_input = arguments.get('is_input', 'false') == 'true'
                action = CmdRunAction(command=arguments['command'], is_input=is_input)

                # Set hard timeout if provided
                if 'timeout' in arguments:
                    try:
                        action.set_hard_timeout(float(arguments['timeout']))
                    except ValueError as e:
                        raise FunctionCallValidationError(
                            f"Invalid float passed to 'timeout' argument: {arguments['timeout']}"
                        ) from e
                set_security_risk(action, arguments)

            # ================================================
            # IPythonTool (Jupyter)
            # ================================================
            elif tool_call.function.name == IPythonTool['function']['name']:
                if 'code' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "code" in tool call {tool_call.function.name}'
                    )
                action = IPythonRunCellAction(code=arguments['code'])
                set_security_risk(action, arguments)

            # ================================================
            # AgentDelegateAction (Delegation to another agent)
            # ================================================
            elif tool_call.function.name == 'delegate_to_browsing_agent':
                action = AgentDelegateAction(
                    agent='BrowsingAgent',
                    inputs=arguments,
                )

            # ================================================
            # AgentFinishAction
            # ================================================
            elif tool_call.function.name == FinishTool['function']['name']:
                action = AgentFinishAction(
                    final_thought=arguments.get('message', ''),
                )

            # ================================================
            # LLMBasedFileEditTool (LLM-based file editor, deprecated)
            # ================================================
            elif tool_call.function.name == LLMBasedFileEditTool['function']['name']:
                if 'path' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "path" in tool call {tool_call.function.name}'
                    )
                if 'content' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "content" in tool call {tool_call.function.name}'
                    )
                action = FileEditAction(
                    path=arguments['path'],
                    content=arguments['content'],
                    start=arguments.get('start', 1),
                    end=arguments.get('end', -1),
                    impl_source=arguments.get(
                        'impl_source', FileEditSource.LLM_BASED_EDIT
                    ),
                )
            elif (
                tool_call.function.name
                == create_str_replace_editor_tool()['function']['name']
            ):
                if 'command' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "command" in tool call {tool_call.function.name}'
                    )
                if 'path' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "path" in tool call {tool_call.function.name}'
                    )
                path = arguments['path']
                command = arguments['command']
                other_kwargs = {
                    k: v for k, v in arguments.items() if k not in ['command', 'path']
                }

                if command == 'view':
                    action = FileReadAction(
                        path=path,
                        impl_source=FileReadSource.OH_ACI,
                        view_range=other_kwargs.get('view_range', None),
                    )
                else:
                    if 'view_range' in other_kwargs:
                        # Remove view_range from other_kwargs since it is not needed for FileEditAction
                        other_kwargs.pop('view_range')

                    # Filter out unexpected arguments
                    valid_kwargs_for_editor = {}
                    # Get valid parameters from the str_replace_editor tool definition
                    str_replace_editor_tool = create_str_replace_editor_tool()
                    valid_params = set(
                        str_replace_editor_tool['function']['parameters'][
                            'properties'
                        ].keys()
                    )

                    for key, value in other_kwargs.items():
                        if key in valid_params:
                            # security_risk is valid but should NOT be part of editor kwargs
                            if key != 'security_risk':
                                valid_kwargs_for_editor[key] = value
                        else:
                            raise FunctionCallValidationError(
                                f'Unexpected argument {key} in tool call {tool_call.function.name}. Allowed arguments are: {valid_params}'
                            )

                    action = FileEditAction(
                        path=path,
                        command=command,
                        impl_source=FileEditSource.OH_ACI,
                        **valid_kwargs_for_editor,
                    )

                set_security_risk(action, arguments)
            # ================================================
            # AgentThinkAction
            # ================================================
            elif tool_call.function.name == ThinkTool['function']['name']:
                action = AgentThinkAction(thought=arguments.get('thought', ''))

            # ================================================
            # CondensationRequestAction
            # ================================================
            elif tool_call.function.name == CondensationRequestTool['function']['name']:
                action = CondensationRequestAction()

            # ================================================
            # BrowserTool
            # ================================================
            elif tool_call.function.name == BrowserTool['function']['name']:
                if 'code' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "code" in tool call {tool_call.function.name}'
                    )
                action = BrowseInteractiveAction(browser_actions=arguments['code'])
                set_security_risk(action, arguments)

            # ================================================
            # PytestCoverageTool
            # ================================================
            elif (
                tool_call.function.name
                == create_pytest_coverage_tool()['function']['name']
            ):
                if 'test_path' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "test_path" in tool call {tool_call.function.name}'
                    )

                # Build pytest command with coverage
                command_parts = ['pytest', arguments['test_path']]

                # Add coverage options if coverage_path is specified
                if 'coverage_path' in arguments and arguments['coverage_path']:
                    command_parts.extend(['--cov', arguments['coverage_path']])
                    command_parts.append('--cov-report=term-missing')

                # Add additional arguments if provided
                if 'additional_args' in arguments and arguments['additional_args']:
                    command_parts.append(arguments['additional_args'])

                command = ' '.join(command_parts)
                action = CmdRunAction(command=command)

                # Set hard timeout if provided
                if 'timeout' in arguments:
                    try:
                        action.set_hard_timeout(float(arguments['timeout']))
                    except ValueError as e:
                        raise FunctionCallValidationError(
                            f"Invalid float passed to 'timeout' argument: {arguments['timeout']}"
                        ) from e
                set_security_risk(action, arguments)

            # ================================================
            # SearchCodebaseTool (ripgrep)
            # ================================================
            elif (
                tool_call.function.name
                == create_search_codebase_tool()['function']['name']
            ):
                if 'pattern' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "pattern" in tool call {tool_call.function.name}'
                    )

                # Build ripgrep command
                command_parts = ['rg']

                # Add regex flag if specified
                if not arguments.get('regex', False):
                    command_parts.append('--fixed-strings')

                # Add case sensitivity flag
                if arguments.get('case_sensitive', False):
                    command_parts.append('--case-sensitive')
                else:
                    command_parts.append('--ignore-case')

                # Add context lines if specified
                if 'context_lines' in arguments and arguments['context_lines']:
                    command_parts.extend(['-C', str(arguments['context_lines'])])

                # Add max results limit
                max_results = arguments.get('max_results', 100)
                command_parts.extend(['--max-count', str(max_results)])

                # Add line numbers
                command_parts.append('--line-number')

                # Add file pattern if specified
                if 'file_pattern' in arguments and arguments['file_pattern']:
                    command_parts.extend(['--glob', arguments['file_pattern']])

                # Add the search pattern (properly quoted)
                import shlex

                command_parts.append(shlex.quote(arguments['pattern']))

                # Add path if specified
                if 'path' in arguments and arguments['path']:
                    command_parts.append(shlex.quote(arguments['path']))

                command = ' '.join(command_parts)
                action = CmdRunAction(command=command)
                set_security_risk(action, arguments)

            # ================================================
            # GitCreateBranchTool
            # ================================================
            elif (
                tool_call.function.name == create_git_branch_tool()['function']['name']
            ):
                if 'branch_name' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "branch_name" in tool call {tool_call.function.name}'
                    )

                # Build git branch command
                command_parts = []

                # Change to path if specified
                path = arguments.get('path', '')
                if path:
                    command_parts.append(f'cd {shlex.quote(path)} &&')

                # Build the git command
                git_cmd = ['git', 'branch']

                # Add force flag if specified
                if arguments.get('force', False):
                    git_cmd.append('-f')

                # Add branch name
                import shlex

                git_cmd.append(shlex.quote(arguments['branch_name']))

                # Add start point if specified
                if 'start_point' in arguments and arguments['start_point']:
                    git_cmd.append(shlex.quote(arguments['start_point']))

                command_parts.append(' '.join(git_cmd))

                # Add checkout command if specified (default is True)
                if arguments.get('checkout', True):
                    command_parts.append('&&')
                    command_parts.append(
                        f'git checkout {shlex.quote(arguments["branch_name"])}'
                    )

                command = ' '.join(command_parts)
                action = CmdRunAction(command=command)
                set_security_risk(action, arguments)

            # ================================================
            # TaskTrackingAction
            # ================================================
            elif tool_call.function.name == TASK_TRACKER_TOOL_NAME:
                if 'command' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "command" in tool call {tool_call.function.name}'
                    )
                if arguments['command'] == 'plan' and 'task_list' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "task_list" for "plan" command in tool call {tool_call.function.name}'
                    )

                raw_task_list = arguments.get('task_list', [])
                if not isinstance(raw_task_list, list):
                    raise FunctionCallValidationError(
                        f'Invalid format for "task_list". Expected a list but got {type(raw_task_list)}.'
                    )

                # Normalize task_list to ensure it's always a list of dictionaries
                normalized_task_list = []
                for i, task in enumerate(raw_task_list):
                    if isinstance(task, dict):
                        # Task is already in correct format, ensure required fields exist
                        normalized_task = {
                            'id': task.get('id', f'task-{i + 1}'),
                            'title': task.get('title', 'Untitled task'),
                            'status': task.get('status', 'todo'),
                            'notes': task.get('notes', ''),
                        }
                    else:
                        # Unexpected format, raise validation error
                        logger.warning(
                            f'Unexpected task format in task_list: {type(task)} - {task}'
                        )
                        raise FunctionCallValidationError(
                            f'Unexpected task format in task_list: {type(task)}. Each task should be a dictionary.'
                        )
                    normalized_task_list.append(normalized_task)

                action = TaskTrackingAction(
                    command=arguments['command'],
                    task_list=normalized_task_list,
                )

            # ================================================
            # PytestCoverageTool
            # ================================================
            elif (
                tool_call.function.name
                == create_pytest_coverage_tool()['function']['name']
            ):
                if 'test_path' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "test_path" in tool call {tool_call.function.name}'
                    )

                # Build pytest command with coverage
                test_path = arguments['test_path']
                coverage_path = arguments.get('coverage_path', '')
                additional_args = arguments.get('additional_args', '')

                # Construct the pytest command
                cmd_parts = ['pytest']
                if coverage_path:
                    cmd_parts.append(f'--cov={coverage_path}')
                cmd_parts.append('--cov-report=term-missing')
                if additional_args:
                    cmd_parts.append(additional_args)
                cmd_parts.append(test_path)

                command = ' '.join(cmd_parts)
                action = CmdRunAction(command=command)

                # Set hard timeout if provided
                if 'timeout' in arguments:
                    try:
                        action.set_hard_timeout(float(arguments['timeout']))
                    except ValueError as e:
                        raise FunctionCallValidationError(
                            f"Invalid float passed to 'timeout' argument: {arguments['timeout']}"
                        ) from e
                set_security_risk(action, arguments)

            # ================================================
            # SearchCodebaseTool (ripgrep)
            # ================================================
            elif (
                tool_call.function.name
                == create_search_codebase_tool()['function']['name']
            ):
                if 'pattern' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "pattern" in tool call {tool_call.function.name}'
                    )

                # Build ripgrep command
                pattern = arguments['pattern']
                path = arguments.get('path', '.')
                file_pattern = arguments.get('file_pattern', '')
                case_sensitive = arguments.get('case_sensitive', False)
                regex = arguments.get('regex', False)
                max_results = arguments.get('max_results', 100)
                context_lines = arguments.get('context_lines', 0)

                # Construct the rg command
                cmd_parts = ['rg', '--line-number', '--color=never']

                # Add case sensitivity flag
                if not case_sensitive:
                    cmd_parts.append('--ignore-case')

                # Add regex/fixed-strings flag
                if not regex:
                    cmd_parts.append('--fixed-strings')

                # Add context lines
                if context_lines > 0:
                    cmd_parts.append(f'--context={context_lines}')

                # Add max count
                cmd_parts.append(f'--max-count={max_results}')

                # Add file pattern
                if file_pattern:
                    cmd_parts.append(f'--glob={file_pattern}')

                # Add pattern (quoted for safety)
                import shlex

                cmd_parts.append(shlex.quote(pattern))

                # Add path
                cmd_parts.append(path)

                command = ' '.join(cmd_parts)
                action = CmdRunAction(command=command)
                set_security_risk(action, arguments)

            # ================================================
            # GitCreateBranchTool
            # ================================================
            elif (
                tool_call.function.name == create_git_branch_tool()['function']['name']
            ):
                if 'branch_name' not in arguments:
                    raise FunctionCallValidationError(
                        f'Missing required argument "branch_name" in tool call {tool_call.function.name}'
                    )

                # Build git branch command
                branch_name = arguments['branch_name']
                checkout = arguments.get('checkout', True)
                start_point = arguments.get('start_point', '')
                force = arguments.get('force', False)
                path = arguments.get('path', '.')

                # Construct the git command
                cmd_parts = []

                # Change to path if specified
                if path != '.':
                    cmd_parts.append(f'cd {path} &&')

                # Build git checkout command
                if checkout:
                    cmd_parts.append('git checkout')
                    if force:
                        cmd_parts.append('-B')
                    else:
                        cmd_parts.append('-b')
                    cmd_parts.append(branch_name)
                    if start_point:
                        cmd_parts.append(start_point)
                else:
                    # Create branch without checking out
                    cmd_parts.append('git branch')
                    if force:
                        cmd_parts.append('-f')
                    cmd_parts.append(branch_name)
                    if start_point:
                        cmd_parts.append(start_point)

                command = ' '.join(cmd_parts)
                action = CmdRunAction(command=command)
                set_security_risk(action, arguments)

            # ================================================
            # WorkflowControl (Multi-agent orchestration)
            # ================================================
            elif tool_call.function.name == 'workflow_control':
                from openhands.events.action import WorkflowControlAction

                logger.info(
                    f'[CodeActAgent] WorkflowControl invoked: {arguments["action"]} - {arguments["message"]}'
                )

                # Create WorkflowControlAction - will be processed by controller
                action = WorkflowControlAction(
                    workflow_action=arguments['action'],
                    workflow_message=arguments['message'],
                    next_phase=arguments.get('next_phase'),
                    error_details=arguments.get('error_details'),
                )

            # ================================================
            # MCPAction (MCP)
            # ================================================
            elif mcp_tool_names and tool_call.function.name in mcp_tool_names:
                action = MCPAction(
                    name=tool_call.function.name,
                    arguments=arguments,
                )
            else:
                raise FunctionCallNotExistsError(
                    f'Tool {tool_call.function.name} is not registered. (arguments: {arguments}). Please check the tool name and retry with an existing tool.'
                )

            # We only add thought to the first action
            if i == 0:
                action = combine_thought(action, thought)
            # Add metadata for tool calling
            action.tool_call_metadata = ToolCallMetadata(
                tool_call_id=tool_call.id,
                function_name=tool_call.function.name,
                model_response=response,
                total_calls_in_response=len(assistant_msg.tool_calls),
            )
            actions.append(action)
    else:
        actions.append(
            MessageAction(
                content=str(assistant_msg.content) if assistant_msg.content else '',
                wait_for_response=True,
            )
        )

    # Add response id to actions
    # This will ensure we can match both actions without tool calls (e.g. MessageAction)
    # and actions with tool calls (e.g. CmdRunAction, IPythonRunCellAction, etc.)
    # with the token usage data
    for action in actions:
        action.response_id = response.id

    assert len(actions) >= 1
    return actions
