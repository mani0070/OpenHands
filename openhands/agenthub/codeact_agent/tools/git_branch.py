"""Git branch creation tool for managing branches."""
from litellm import ChatCompletionToolParam, ChatCompletionToolParamFunctionChunk

from openhands.agenthub.codeact_agent.tools.prompt import refine_prompt
from openhands.agenthub.codeact_agent.tools.security_utils import (
    RISK_LEVELS,
    SECURITY_RISK_DESC,
)
from openhands.llm.tool_names import GIT_CREATE_BRANCH_TOOL_NAME

_DETAILED_GIT_BRANCH_DESCRIPTION = """Create a new git branch and optionally check it out.

This tool creates a new branch in the git repository, with options to check out the branch immediately and specify a starting point.

### Parameters
* branch_name: Name of the branch to create. Use descriptive names like "feature/add-login", "bugfix/fix-memory-leak", "refactor/update-api"
* checkout: Whether to checkout the new branch after creating it (default: true)
* start_point: Optional commit/branch to base the new branch on. If not specified, uses current HEAD
* force: Whether to reset the branch if it already exists (default: false)
* path: Optional path to git repository. If not specified, uses current working directory

### Branch Naming Conventions
* feature/description - for new features
* bugfix/description - for bug fixes
* hotfix/description - for urgent fixes
* refactor/description - for code refactoring
* test/description - for test additions
* docs/description - for documentation updates

### Examples
* Create and checkout feature branch: branch_name="feature/user-authentication", checkout=true
* Create branch from specific commit: branch_name="bugfix/issue-123", start_point="abc1234"
* Create branch without checking out: branch_name="release/v2.0", checkout=false
* Force create (reset) existing branch: branch_name="hotfix/critical", force=true

### Best Practices
* Use descriptive branch names that indicate the purpose
* Follow team's branch naming convention
* Create branches from appropriate starting points (main, develop, etc.)
* Check current branch before creating new ones to ensure correct base
"""

_SHORT_GIT_BRANCH_DESCRIPTION = """Create a new git branch.

Create a new branch with specified name, optionally check it out, and specify starting point. Supports force creation if branch exists."""


def create_git_branch_tool(
    use_short_description: bool = False,
) -> ChatCompletionToolParam:
    """Create the git branch creation tool specification.
    
    Args:
        use_short_description: Whether to use a shorter tool description
        
    Returns:
        Tool specification for git branch creation
    """
    description = (
        _SHORT_GIT_BRANCH_DESCRIPTION
        if use_short_description
        else _DETAILED_GIT_BRANCH_DESCRIPTION
    )
    return ChatCompletionToolParam(
        type="function",
        function=ChatCompletionToolParamFunctionChunk(
            name=GIT_CREATE_BRANCH_TOOL_NAME,
            description=refine_prompt(description),
            parameters={
                "type": "object",
                "properties": {
                    "branch_name": {
                        "type": "string",
                        "description": refine_prompt(
                            "Name of the branch to create. Use descriptive names following conventions like 'feature/', 'bugfix/', 'hotfix/', etc."
                        ),
                    },
                    "checkout": {
                        "type": "boolean",
                        "description": "Whether to checkout the new branch after creating it. Default is true.",
                    },
                    "start_point": {
                        "type": "string",
                        "description": refine_prompt(
                            "Optional commit hash or branch name to base the new branch on. If not specified, uses current HEAD. Examples: 'main', 'develop', 'abc1234'"
                        ),
                    },
                    "force": {
                        "type": "boolean",
                        "description": "Whether to reset the branch if it already exists. Default is false. Use with caution as this will overwrite existing branch.",
                    },
                    "path": {
                        "type": "string",
                        "description": refine_prompt(
                            "Optional path to the git repository. If not specified, uses current working directory."
                        ),
                    },
                    "security_risk": {
                        "type": "string",
                        "description": SECURITY_RISK_DESC,
                        "enum": RISK_LEVELS,
                    },
                },
                "required": ["branch_name", "security_risk"],
            },
        ),
    )
