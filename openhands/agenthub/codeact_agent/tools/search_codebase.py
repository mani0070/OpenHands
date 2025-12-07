"""Ripgrep-based code search tool for fast searching across the codebase."""
from litellm import ChatCompletionToolParam, ChatCompletionToolParamFunctionChunk

from openhands.agenthub.codeact_agent.tools.prompt import refine_prompt
from openhands.agenthub.codeact_agent.tools.security_utils import (
    RISK_LEVELS,
    SECURITY_RISK_DESC,
)
from openhands.llm.tool_names import SEARCH_CODEBASE_TOOL_NAME

_DETAILED_SEARCH_DESCRIPTION = """Search the codebase using ripgrep (rg) for fast, efficient searching.

This tool uses ripgrep, a fast line-oriented search tool that respects .gitignore by default and supports advanced search patterns.

### Parameters
* pattern: Search pattern (string or regex). Use regex for advanced patterns
* path: Optional path to search in. If not specified, searches entire workspace
* file_pattern: Optional file pattern to search in (e.g., "*.py", "*.js", "*.{py,js}")
* case_sensitive: Whether search should be case-sensitive (default: false)
* regex: Whether pattern should be treated as regex (default: false for literal string search)
* max_results: Maximum number of results to return (default: 100)
* context_lines: Number of context lines to show before and after match (default: 0)

### Features
* Fast search across large codebases
* Automatically respects .gitignore
* Supports regex patterns
* Can filter by file type
* Shows line numbers and context

### Examples
* Search for function: pattern="def calculate_total", file_pattern="*.py"
* Case-sensitive search: pattern="MyClass", case_sensitive=true
* Regex search: pattern=r"function \\w+\\(", regex=true, file_pattern="*.js"
* Search in specific directory: pattern="TODO", path="src/components"
* Search with context: pattern="error", context_lines=2

### Best Practices
* Use file_pattern to limit search scope and improve performance
* Use regex for complex patterns
* Increase context_lines to understand search results better
* Limit max_results for large codebases to avoid overwhelming output
"""

_SHORT_SEARCH_DESCRIPTION = """Search the codebase using ripgrep.

Fast search tool that respects .gitignore. Specify pattern to search for, optional path to search in, and file_pattern to filter files. Supports regex patterns and case-sensitive search."""


def create_search_codebase_tool(
    use_short_description: bool = False,
) -> ChatCompletionToolParam:
    """Create the search codebase tool specification.
    
    Args:
        use_short_description: Whether to use a shorter tool description
        
    Returns:
        Tool specification for codebase search
    """
    description = (
        _SHORT_SEARCH_DESCRIPTION
        if use_short_description
        else _DETAILED_SEARCH_DESCRIPTION
    )
    return ChatCompletionToolParam(
        type="function",
        function=ChatCompletionToolParamFunctionChunk(
            name=SEARCH_CODEBASE_TOOL_NAME,
            description=refine_prompt(description),
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": refine_prompt(
                            "Search pattern. Can be a literal string or regex pattern. Special regex characters: . * + ? ^ $ ( ) [ ] { } | \\"
                        ),
                    },
                    "path": {
                        "type": "string",
                        "description": refine_prompt(
                            "Optional path to search in (file or directory). If not specified, searches entire workspace. Examples: 'src/', 'src/utils/helper.py'"
                        ),
                    },
                    "file_pattern": {
                        "type": "string",
                        "description": refine_prompt(
                            "Optional glob pattern to filter files. Examples: '*.py' (Python files), '*.{js,ts}' (JavaScript/TypeScript), 'test_*.py' (test files)"
                        ),
                    },
                    "case_sensitive": {
                        "type": "boolean",
                        "description": "Whether the search should be case-sensitive. Default is false (case-insensitive).",
                    },
                    "regex": {
                        "type": "boolean",
                        "description": "Whether the pattern should be treated as a regex. Default is false (literal string search).",
                    },
                    "max_results": {
                        "type": "number",
                        "description": "Maximum number of search results to return. Default is 100. Increase for comprehensive searches, decrease for quick overview.",
                    },
                    "context_lines": {
                        "type": "number",
                        "description": "Number of context lines to show before and after each match. Default is 0. Useful for understanding the context of matches.",
                    },
                    "security_risk": {
                        "type": "string",
                        "description": SECURITY_RISK_DESC,
                        "enum": RISK_LEVELS,
                    },
                },
                "required": ["pattern", "security_risk"],
            },
        ),
    )
