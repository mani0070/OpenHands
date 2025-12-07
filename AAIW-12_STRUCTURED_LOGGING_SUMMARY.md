# AAIW-12: Structured Logging System Implementation Summary

## Overview
Successfully implemented a comprehensive structured logging system for OpenHands using Python's structlog library, with JSON formatting, automatic sensitive data redaction, and specialized loggers for tool calls and LLM interactions.

## Implementation Details

### 1. Core Structured Logger Module
**File**: `openhands/core/structured_logger.py`

#### Features Implemented:
- **JSON Formatting**: All logs are output in structured JSON format using structlog
- **Automatic Sensitive Data Redaction**: Detects and redacts various types of sensitive information:
  - API keys (OpenAI, Anthropic, Azure, GitHub, etc.)
  - Tokens (Bearer, Auth, GitHub Personal Access Tokens)
  - Passwords
  - AWS access keys and secret keys
  - Secrets in JSON format
  
- **Pattern-Based Redaction**: Uses regex patterns to detect sensitive data in:
  - Log messages
  - Environment variables
  - Configuration values
  - Nested dictionaries and lists
  
- **Key-Name Based Redaction**: Automatically redacts values for keys with sensitive names:
  - `api_key`, `secret`, `password`, `token`, `private_key`, etc.

#### Specialized Logging Functions:

##### Tool Call Logging (`log_tool_call`)
```python
log_tool_call(
    tool_name: str,
    tool_input: dict,
    tool_output: Any = None,
    error: str | None = None,
    duration_ms: float | None = None,
)
```
- Logs every tool execution with input and output
- Tracks execution duration
- Separates successful calls (INFO) from failures (ERROR)
- Automatically redacts sensitive data in inputs and outputs

##### LLM Call Logging (`log_llm_call`)
```python
log_llm_call(
    model: str,
    prompt: str | list[dict],
    response: str | dict | None = None,
    error: str | None = None,
    cost: float | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    total_tokens: int | None = None,
    duration_ms: float | None = None,
)
```
- Logs all LLM API calls with comprehensive metrics
- Tracks cost, token usage, and latency
- Truncates long prompts/responses (1000 chars max) to prevent log bloat
- Handles both string prompts and message lists
- Logs errors separately for failed API calls

### 2. Integration Points

#### Runtime Integration
**File**: `openhands/runtime/base.py`

Added structured logging to `run_action` method:
- Logs every action execution with timing
- Captures action input parameters
- Logs observation output
- Handles exceptions with error logging
- Tracks execution duration in milliseconds

```python
# Example log output
{
  "event": "tool_call",
  "tool_name": "CmdRunAction",
  "tool_input": {"command": "ls -la"},
  "tool_output": {"exit_code": 0, "output": "..."},
  "duration_ms": 150.5,
  "timestamp": "2025-12-07T12:30:45.123Z"
}
```

#### LLM Integration
**File**: `openhands/llm/llm.py`

Added structured logging to LLM completion wrapper:
- Logs successful completions with full metrics
- Logs failed API calls with error details
- Captures token usage and costs
- Measures API latency
- Redacts sensitive data in prompts and responses

```python
# Example log output for successful LLM call
{
  "event": "llm_call",
  "model": "gpt-4",
  "prompt_messages_count": 3,
  "response": "The answer is...",
  "cost_usd": 0.0001,
  "prompt_tokens": 150,
  "completion_tokens": 75,
  "total_tokens": 225,
  "duration_ms": 1250.0,
  "timestamp": "2025-12-07T12:30:45.123Z"
}

# Example log output for failed LLM call
{
  "event": "llm_call",
  "model": "gpt-4",
  "prompt_messages_count": 3,
  "error": "Rate limit exceeded",
  "duration_ms": 100.0,
  "timestamp": "2025-12-07T12:30:45.123Z"
}
```

### 3. Dependencies Added
**File**: `pyproject.toml`

Added `structlog = "^25.2.0"` to dependencies.

### 4. Test Coverage
**File**: `tests/unit/core/test_structured_logger.py`

Comprehensive test suite with 17 tests covering:

#### Test Classes:
1. **TestSensitiveDataRedaction** (8 tests)
   - API key redaction
   - Password redaction
   - Token redaction
   - GitHub token redaction
   - AWS keys redaction
   - Nested dictionary redaction
   - JSON format redaction
   - No false positives

2. **TestToolCallLogging** (2 tests)
   - Successful tool call logging
   - Failed tool call logging

3. **TestLLMCallLogging** (4 tests)
   - Successful LLM call logging
   - Failed LLM call logging
   - Long content truncation
   - Message list handling

4. **TestIntegration** (3 tests)
   - Configuration setup
   - Sensitive data in tool calls
   - Sensitive data in LLM calls

**Test Result**: All 17 tests passed ✅

## Security Features

### Sensitive Data Patterns Detected:
1. **API Keys**:
   - `api_key=...`, `apikey=...`
   - `OPENAI_API_KEY=...`, `ANTHROPIC_API_KEY=...`
   - Keys starting with `sk-`

2. **Tokens**:
   - `token=...`, `bearer=...`, `auth=...`
   - GitHub tokens (`ghp_...`, `ghs_...`)

3. **Passwords**:
   - `password=...`, `passwd=...`, `pwd=...`

4. **AWS Credentials**:
   - `aws_access_key_id=...`
   - `aws_secret_access_key=...`

5. **JSON Secrets**:
   - `"secret": "..."`, `"key": "..."`, `"token": "..."`

### Redaction Examples:
```
Before: api_key=sk-1234567890abcdefghij
After:  api_key=***REDACTED***

Before: OPENAI_API_KEY=sk-abcdefghij1234567890
After:  OPENAI_API_KEY=***REDACTED***

Before: password=mySecretPass123
After:  password=***REDACTED***

Before: ghp_1234567890abcdefghij1234567890abcdef
After:  ***REDACTED_GITHUB_TOKEN***
```

## Usage Examples

### Tool Call Logging
```python
from openhands.core.structured_logger import log_tool_call

# Successful tool call
log_tool_call(
    tool_name='execute_command',
    tool_input={'command': 'ls -la'},
    tool_output={'exit_code': 0, 'output': 'file1.txt\nfile2.txt'},
    duration_ms=150.5
)

# Failed tool call
log_tool_call(
    tool_name='execute_command',
    tool_input={'command': 'invalid_cmd'},
    error='Command not found',
    duration_ms=50.0
)
```

### LLM Call Logging
```python
from openhands.core.structured_logger import log_llm_call

# Successful LLM call
log_llm_call(
    model='gpt-4',
    prompt='What is 2+2?',
    response='The answer is 4.',
    cost=0.0001,
    prompt_tokens=10,
    completion_tokens=8,
    total_tokens=18,
    duration_ms=250.0
)

# Failed LLM call
log_llm_call(
    model='gpt-4',
    prompt='What is 2+2?',
    error='Rate limit exceeded',
    duration_ms=100.0
)
```

## Benefits

1. **Enhanced Observability**: 
   - Structured JSON logs are easily parseable by log aggregation tools
   - Can be ingested into ELK, Splunk, CloudWatch, etc.
   - Enables powerful querying and analysis

2. **Security**:
   - Automatic redaction prevents accidental exposure of sensitive data
   - Multiple layers of protection (pattern-based + key-based)
   - Works recursively through nested data structures

3. **Performance Tracking**:
   - Duration metrics for every operation
   - Token usage and cost tracking for LLM calls
   - Helps identify performance bottlenecks

4. **Debugging**:
   - Complete input/output capture for tool calls
   - Full prompt/response logging for LLM interactions
   - Error tracking with context

5. **Cost Management**:
   - Tracks LLM API costs per request
   - Token usage visibility
   - Helps optimize prompts for cost efficiency

## Acceptance Criteria Status

✅ **Python structlog library integrated**
- Added structlog dependency to pyproject.toml
- Configured with JSON formatter and multiple processors

✅ **JSON log format configured**
- All logs output in structured JSON format
- ISO 8601 timestamps with UTC
- Includes log level, logger name, and event type

✅ **All tool calls logged with input/output**
- Integrated into Runtime.run_action() method
- Logs action type, input parameters, and observations
- Includes execution duration

✅ **All LLM calls logged with prompt/response/cost**
- Integrated into LLM completion wrapper
- Logs model, prompts, responses, token usage, and costs
- Tracks API latency

✅ **Sensitive data automatically redacted**
- Comprehensive pattern-based redaction
- Key-name based redaction for dict values
- Recursive redaction through nested structures
- 17 passing tests validating redaction functionality

## Files Modified

1. `pyproject.toml` - Added structlog dependency
2. `openhands/core/structured_logger.py` - New module (created)
3. `openhands/runtime/base.py` - Added tool call logging
4. `openhands/llm/llm.py` - Added LLM call logging
5. `tests/unit/core/test_structured_logger.py` - Comprehensive tests (created)

## Next Steps (Optional Enhancements)

1. **Configuration Options**:
   - Add environment variables to enable/disable structured logging
   - Allow customization of log destinations
   - Configure log retention policies

2. **Additional Loggers**:
   - Agent action logging
   - State transition logging
   - Event stream logging

3. **Log Aggregation**:
   - Set up log shipping to centralized logging service
   - Create dashboards for monitoring
   - Set up alerts for error conditions

4. **Performance Optimization**:
   - Implement async logging to avoid blocking
   - Add log sampling for high-frequency events
   - Configure log rotation

## Conclusion

The structured logging system has been successfully implemented with all acceptance criteria met. The system provides comprehensive observability for OpenHands agent activities, with automatic sensitive data redaction ensuring security. The JSON format enables integration with modern log aggregation and analysis tools, while the specialized loggers for tool calls and LLM interactions provide detailed insights into agent behavior and performance.
