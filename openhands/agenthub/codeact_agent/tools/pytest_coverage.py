"""pytest with coverage tool for running tests with coverage reporting."""
from litellm import ChatCompletionToolParam, ChatCompletionToolParamFunctionChunk

from openhands.agenthub.codeact_agent.tools.prompt import refine_prompt
from openhands.agenthub.codeact_agent.tools.security_utils import (
    RISK_LEVELS,
    SECURITY_RISK_DESC,
)
from openhands.llm.tool_names import PYTEST_COVERAGE_TOOL_NAME

_DETAILED_PYTEST_COVERAGE_DESCRIPTION = """Run pytest with coverage reporting.

This tool executes pytest tests with code coverage analysis, providing insights into which parts of the codebase are tested.

### Parameters
* test_path: Path to test file(s) or directory to test. Can be a specific file, directory, or use pytest's syntax like "tests/test_module.py::test_function"
* coverage_path: Path to the code to measure coverage for. If not specified, measures coverage for all code
* additional_args: Additional pytest arguments (e.g., "-v" for verbose, "-x" for stop on first failure, "-k" for keyword expression)
* timeout: Optional timeout in seconds for the test execution

### Output
Returns pytest results including:
* Test outcomes (passed, failed, skipped)
* Coverage percentage
* Coverage report showing which lines are covered/missed
* Any test failures with tracebacks

### Examples
* Run all tests with coverage: test_path="tests/", coverage_path="src/"
* Run specific test file: test_path="tests/test_user.py", coverage_path="src/user.py"
* Run with verbose output: test_path="tests/", additional_args="-v"
* Run specific test function: test_path="tests/test_api.py::test_login"

### Best Practices
* Use specific coverage_path to focus on relevant code
* Use "-v" for detailed output when debugging test failures
* Use "-x" to stop on first failure for faster feedback
* Set appropriate timeout for long-running test suites
"""

_SHORT_PYTEST_COVERAGE_DESCRIPTION = """Run pytest with coverage reporting.

Execute tests and generate coverage report showing which code is tested. Specify test_path (file/directory to test), optional coverage_path (code to measure coverage for), and additional_args for pytest flags."""


def create_pytest_coverage_tool(
    use_short_description: bool = False,
) -> ChatCompletionToolParam:
    """Create the pytest with coverage tool specification.
    
    Args:
        use_short_description: Whether to use a shorter tool description
        
    Returns:
        Tool specification for pytest with coverage
    """
    description = (
        _SHORT_PYTEST_COVERAGE_DESCRIPTION
        if use_short_description
        else _DETAILED_PYTEST_COVERAGE_DESCRIPTION
    )
    return ChatCompletionToolParam(
        type="function",
        function=ChatCompletionToolParamFunctionChunk(
            name=PYTEST_COVERAGE_TOOL_NAME,
            description=refine_prompt(description),
            parameters={
                "type": "object",
                "properties": {
                    "test_path": {
                        "type": "string",
                        "description": refine_prompt(
                            "Path to test file(s) or directory to test. Can be a specific file, directory, or use pytest's syntax like 'tests/test_module.py::test_function'"
                        ),
                    },
                    "coverage_path": {
                        "type": "string",
                        "description": refine_prompt(
                            "Optional path to the code to measure coverage for. If not specified, measures coverage for all code. Can be a file or directory."
                        ),
                    },
                    "additional_args": {
                        "type": "string",
                        "description": refine_prompt(
                            "Optional additional pytest arguments. Examples: '-v' (verbose), '-x' (stop on first failure), '-k expression' (run tests matching expression), '-m marker' (run tests with marker)"
                        ),
                    },
                    "timeout": {
                        "type": "number",
                        "description": "Optional timeout in seconds for the test execution. If not provided, uses default timeout behavior.",
                    },
                    "security_risk": {
                        "type": "string",
                        "description": SECURITY_RISK_DESC,
                        "enum": RISK_LEVELS,
                    },
                },
                "required": ["test_path", "security_risk"],
            },
        ),
    )
