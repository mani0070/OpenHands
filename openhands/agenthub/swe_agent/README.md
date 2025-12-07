# SWEAgent

An OpenHands agent inspired by [SWE-agent](https://arxiv.org/abs/2405.15793) architecture and prompt engineering techniques.

## Overview

SWEAgent extends the CodeAct paradigm with specialized features from SWE-agent research:

- **Specialized Error Templates**: Context-aware error messages with actionable guidance for different error types (syntax, timeout, blocked, format)
- **Explicit State Tracking**: Maintains awareness of working directory, open files, recent modifications, and command history
- **Structured Demonstrations**: Clear examples showing effective problem-solving patterns
- **Modular Prompt System**: Separate templates for system prompts, instance context, next steps, and error handling

## Key Differences from CodeActAgent

| Feature | CodeActAgent | SWEAgent |
|---------|--------------|----------|
| Error Handling | Generic error messages | Specialized templates per error type |
| State Tracking | Implicit (from history) | Explicit tracking in prompts |
| Prompt Structure | Single system prompt | Modular (system + instance + next-step + error) |
| Demonstrations | Embedded in system prompt | Separate template structure |

## Usage

### Basic Usage

```python
from openhands.core.config import AgentConfig
from openhands.llm.llm_registry import LLMRegistry
from openhands.agenthub.swe_agent import SWEAgent

# Create configuration
config = AgentConfig(
    agent_name='SWEAgent',
    # ... other config options
)

# Create LLM registry
llm_registry = LLMRegistry()

# Instantiate agent
agent = SWEAgent(config, llm_registry)
```

### Configuration

SWEAgent uses the same configuration options as CodeActAgent:

```python
config = AgentConfig(
    agent_name='SWEAgent',
    enable_cmd=True,           # Enable bash commands
    enable_jupyter=True,       # Enable IPython/Jupyter
    enable_editor=True,        # Enable file editing tools
    enable_browsing=True,      # Enable browser interaction
    enable_think=True,         # Enable thinking/reasoning
    enable_finish=True,        # Enable finish action
    # ... additional options
)
```

### Selecting in UI

In the OpenHands UI, SWEAgent will appear in the agent selection dropdown alongside other agents. Select "SWEAgent" to use this agent for your tasks.

## Architecture

```
openhands/agenthub/swe_agent/
├── __init__.py              # Agent registration
├── swe_agent.py             # Main agent implementation (with state tracking)
├── prompts/                 # Prompt templates
│   ├── system_prompt.j2     # ✅ Base system instructions with state variables (Task 1 & 3)
│   ├── error_syntax.j2      # ✅ Bash syntax errors (Task 2)
│   ├── error_timeout.j2     # ✅ Command timeouts (Task 2)
│   ├── error_blocked.j2     # ✅ Blocked/unsafe actions (Task 2)
│   ├── error_format.j2      # ✅ Parsing/format errors (Task 2)
│   ├── error_default.j2     # ✅ Generic error fallback (Task 2)
│   ├── next_step.j2         # ✅ State-aware next step guidance (Task 3)
│   ├── instance_prompt.j2   # ⏳ Problem-specific context (future)
│   └── demonstration.j2     # ⏳ Example demonstrations (future)
└── README.md                # This file
```

## Current Status (Phase 2A - Tasks 1-3 Complete)

✅ **Completed:**
- **Task 1**: Base agent structure created and registered
- **Task 2**: Error template system implemented
  - 5 error templates created (syntax, timeout, blocked, format, default)
  - PromptManager extended with error template support
  - State tracking mechanism implemented (AgentStateTracker)
  - Error detection and enhancement integrated
  - Comprehensive test suite (19 tests)
- **Task 3**: State tracking fully integrated
  - State extraction from runtime observations
  - State variables injected into prompt templates
  - next_step.j2 template created with state awareness
  - Debug logging for state changes
  - State reset mechanism in reset() method
  - State persistence tested across multiple steps (5 new tests)
  - Total test suite: 33 tests passing

- **Task 4**: System and instance prompt refinement complete
  - Enhanced system_prompt.j2 with structured guidance (147 lines)
  - Created instance_prompt.j2 for task-specific context (52 lines)
  - Created demonstration.j2 with examples and anti-patterns (174 lines)
  - Added CORE_PRINCIPLES, detailed PROBLEM_SOLVING_WORKFLOW
  - Enhanced ERROR_HANDLING with 5-step strategy
  - Added TOOL_USAGE_BEST_PRACTICES section
  - 3 new template rendering tests passing
  - Total test suite: 36 tests passing

⏳ **In Progress (Next Tasks):**
- Enhanced PromptManager integration (Task 5)
- Side-by-side test infrastructure (Task 6)
- Full testing and validation (Task 7)

## Prompt Templates

### System Prompt Structure

The system prompt will establish the agent's role and capabilities:

```
You are SWEAgent, an AI assistant specialized in software engineering tasks.

<ROLE>
You solve coding problems by:
1. Exploring the codebase systematically
2. Understanding the problem context thoroughly
3. Making targeted, precise changes
4. Verifying changes with tests
</ROLE>

<AVAILABLE_TOOLS>
[Tool documentation]
</AVAILABLE_TOOLS>

<STATE_AWARENESS>
You maintain awareness of:
- Current working directory: {{ working_dir }}
- Currently open file: {{ open_file }}
- Recent modifications: {{ modified_files }}
</STATE_AWARENESS>
```

### Error Template Example

Error templates provide specific guidance based on error type:

```
<ERROR_TYPE>Bash Syntax Error</ERROR_TYPE>

Your bash command contained syntax errors and was NOT executed.

<SYNTAX_ERROR_OUTPUT>
{{ bash_error_output }}
</SYNTAX_ERROR_OUTPUT>

<COMMON_CAUSES>
1. Unclosed quotes or brackets
2. Malformed pipes or redirects
3. Unescaped special characters
</COMMON_CAUSES>

<CORRECTIVE_ACTION>
Please review the error output, identify the syntax issue, and submit a corrected command.
</CORRECTIVE_ACTION>
```

## Testing

### Unit Tests

```bash
# Run SWEAgent specific tests
pytest tests/unit/test_swe_agent.py

# Run all agent tests
pytest tests/unit/agenthub/
```

### Integration Tests

```bash
# Run side-by-side comparison with CodeActAgent
python scripts/run_comparison.py --tasks tests/fixtures/swe_agent_test_tasks.json
```

### Test Cases

The agent is validated against these test scenarios:
1. **Simple Syntax Error** (AAIW-8) - Fix Python syntax error
2. **Function Implementation** - Implement stub function
3. **Bug Fix with Tests** - Debug failing test
4. **Refactoring** - Extract duplicate code
5. **Multi-file Update** - Consistent changes across files

## Side-by-Side Comparison

SWEAgent is designed for comparative evaluation against CodeActAgent:

```python
from tests.integration.test_swe_agent_comparison import AgentComparison

comparison = AgentComparison()
results = comparison.run_comparison_suite()
report = comparison.generate_report(results)
```

Metrics collected:
- Success rate
- Steps taken
- Tool calls made
- Tokens used
- Time elapsed
- Error recovery rate
- Error types encountered

## Development Roadmap

### Phase 2A (Current) - Core Features
- ✅ Task 1: Base structure (complete)
- ⏳ Task 2: Error template system
- ⏳ Task 3: State tracking
- ⏳ Task 4: System and instance prompts
- ⏳ Task 5: PromptManager integration
- ⏳ Task 6: Test infrastructure
- ⏳ Task 7: Testing and validation

### Phase 2B - Versioning
- Prompt template versioning system
- Version-specific optimizations
- Backward compatibility

### Phase 2C - Advanced Features
- Enhanced tool documentation
- Custom tool definitions for SWE tasks
- Performance optimizations

### Phase 3 - Rollout
- Production deployment
- User feedback collection
- Iterative improvements

## Contributing

When contributing to SWEAgent:

1. **Maintain CodeActAgent compatibility**: Don't break existing functionality
2. **Add tests**: All new features need test coverage
3. **Document changes**: Update this README and inline documentation
4. **Follow prompt guidelines**: Use SWE-agent inspired patterns
5. **Measure impact**: Add metrics to track improvements

## References

- [SWE-agent Paper](https://arxiv.org/abs/2405.15793)
- [SWE-agent GitHub](https://github.com/princeton-nlp/SWE-agent)
- [CodeAct Paper](https://arxiv.org/abs/2402.01030)
- [OpenHands Documentation](https://github.com/OpenHands/OpenHands)

## License

Same license as OpenHands project.

## Contact

For questions or issues related to SWEAgent:
- Create an issue in the OpenHands repository
- Tag with `swe-agent` label
- Reference Jira ticket AAIW-36 for context
