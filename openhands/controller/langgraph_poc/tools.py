"""
Tool Adapters for LangGraph POC

Converts OpenHands actions (CmdRunAction, FileWriteAction, BrowseURLAction)
into LangGraph-compatible tools that can be called by the agent.
"""

from typing import TYPE_CHECKING

from langchain_core.tools import tool
from openhands.core.logger import openhands_logger as logger
from openhands.events.action import (
    BrowseURLAction,
    CmdRunAction,
    FileWriteAction,
)
from openhands.events.observation import (
    CmdOutputObservation,
    ErrorObservation,
    FileReadObservation,
)

if TYPE_CHECKING:
    from openhands.runtime.base import Runtime


class OpenHandsToolAdapter:
    """Adapter class that provides LangGraph tools backed by OpenHands runtime."""

    def __init__(self, runtime: 'Runtime'):
        """Initialize the tool adapter.
        
        Args:
            runtime: OpenHands runtime instance for executing actions.
        """
        self.runtime = runtime
        logger.info('OpenHandsToolAdapter initialized with runtime')

    def get_tools(self) -> list:
        """Get all available LangGraph tools.
        
        Returns:
            List of LangGraph tool functions.
        """
        # Create closures that capture self.runtime
        @tool
        def bash_execute(command: str) -> str:
            """Execute a bash command in the runtime environment.
            
            Use this tool to:
            - Run shell commands
            - Execute scripts
            - Check file system
            - Verify file contents
            
            Args:
                command: The bash command to execute.
                
            Returns:
                The command output or error message.
            """
            logger.info(f'[bash_execute] Executing command: {command}')
            try:
                action = CmdRunAction(command=command)
                obs = self.runtime.run_action(action)
                
                if isinstance(obs, CmdOutputObservation):
                    result = f"Exit Code: {obs.exit_code}\nOutput:\n{obs.content}"
                    logger.info(f'[bash_execute] Success: exit_code={obs.exit_code}')
                    return result
                elif isinstance(obs, ErrorObservation):
                    logger.error(f'[bash_execute] Error: {obs.content}')
                    return f"Error: {obs.content}"
                else:
                    logger.warning(f'[bash_execute] Unexpected observation type: {type(obs)}')
                    return f"Unexpected result: {obs}"
            except Exception as e:
                error_msg = f"Failed to execute command: {str(e)}"
                logger.error(f'[bash_execute] Exception: {error_msg}')
                return error_msg

        @tool
        def file_write(path: str, content: str) -> str:
            """Create or overwrite a file with the given content.
            
            Use this tool to:
            - Create new files
            - Write code or text to files
            - Update file contents
            
            Args:
                path: The file path (relative or absolute).
                content: The content to write to the file.
                
            Returns:
                Success message or error message.
            """
            logger.info(f'[file_write] Writing to file: {path}')
            try:
                action = FileWriteAction(path=path, content=content)
                obs = self.runtime.run_action(action)
                
                if isinstance(obs, FileReadObservation):
                    logger.info(f'[file_write] Success: {path}')
                    return f"Successfully wrote to {path}"
                elif isinstance(obs, ErrorObservation):
                    logger.error(f'[file_write] Error: {obs.content}')
                    return f"Error: {obs.content}"
                else:
                    logger.info(f'[file_write] File written: {path}')
                    return f"File written: {path}"
            except Exception as e:
                error_msg = f"Failed to write file: {str(e)}"
                logger.error(f'[file_write] Exception: {error_msg}')
                return error_msg

        @tool
        def browse_url(url: str) -> str:
            """Browse a URL and retrieve its content.
            
            Use this tool to:
            - Fetch web page content
            - Read documentation
            - Access online resources
            
            Args:
                url: The URL to browse.
                
            Returns:
                The page content or error message.
            """
            logger.info(f'[browse_url] Browsing URL: {url}')
            try:
                action = BrowseURLAction(url=url)
                obs = self.runtime.run_action(action)
                
                if isinstance(obs, ErrorObservation):
                    logger.error(f'[browse_url] Error: {obs.content}')
                    return f"Error: {obs.content}"
                else:
                    # Return truncated content to avoid overwhelming the agent
                    content = str(obs.content)[:2000]
                    logger.info(f'[browse_url] Success: retrieved {len(content)} chars')
                    return f"Page content (truncated):\n{content}"
            except Exception as e:
                error_msg = f"Failed to browse URL: {str(e)}"
                logger.error(f'[browse_url] Exception: {error_msg}')
                return error_msg

        return [bash_execute, file_write, browse_url]
