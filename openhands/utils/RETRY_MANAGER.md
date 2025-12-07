# RetryManager Documentation

## Overview

The `RetryManager` is a robust retry mechanism designed to handle transient failures in the OpenHands system. It implements exponential backoff with optional jitter to prevent thundering herd problems, making it ideal for handling API rate limits, network issues, and temporary service unavailability.

## Features

- **Exponential Backoff**: Delays between retries increase exponentially to avoid overwhelming services
- **Jitter**: Random variation in delays prevents thundering herd problems
- **Configurable Parameters**: Customize retry behavior for different use cases
- **Sync and Async Support**: Works with both synchronous and asynchronous functions
- **Multiple Integration Patterns**: Use as decorator, context manager, or direct execution

## Basic Usage

### As a Decorator

```python
from openhands.utils.retry_manager import RetryConfig, RetryManager

# Create configuration
config = RetryConfig(
    max_retries=3,
    initial_delay=1.0,
    max_delay=60.0,
    exponential_base=2.0,
    jitter=True,
    jitter_factor=0.1,
    retry_exceptions=(ConnectionError, TimeoutError),
)

# Create manager
manager = RetryManager(config)

# Use as decorator for synchronous functions
@manager.retry
def fetch_data():
    # Function that might fail transiently
    return make_api_call()

# Use as decorator for asynchronous functions
@manager.retry
async def fetch_data_async():
    # Async function that might fail transiently
    return await make_async_api_call()
```

### Direct Execution

```python
# Execute a function with retry logic
result = manager.execute(my_function, arg1, arg2, kwarg1=value1)

# Execute an async function with retry logic
result = await manager.execute_async(my_async_function, arg1, arg2)
```

### With Retry Callback

```python
def on_retry(attempt, exception):
    print(f"Retry attempt {attempt}: {exception}")

@manager.retry(on_retry=on_retry)
def my_function():
    # Your code here
    pass
```

## Configuration

### RetryConfig Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `max_retries` | int | 3 | Maximum number of retry attempts |
| `initial_delay` | float | 1.0 | Initial delay in seconds before first retry |
| `max_delay` | float | 60.0 | Maximum delay in seconds between retries |
| `exponential_base` | float | 2.0 | Base for exponential backoff calculation |
| `jitter` | bool | True | Whether to add random jitter |
| `jitter_factor` | float | 0.1 | Maximum jitter factor (0.0 to 1.0) |
| `retry_exceptions` | tuple | (Exception,) | Exception types to retry on |

### Predefined Configurations

The module provides three predefined configurations for common use cases:

#### DEFAULT_RETRY_CONFIG
```python
from openhands.utils.retry_manager import DEFAULT_RETRY_CONFIG

# General-purpose retry configuration
# - max_retries: 3
# - initial_delay: 1.0s
# - max_delay: 60.0s
```

#### LLM_RETRY_CONFIG
```python
from openhands.utils.retry_manager import LLM_RETRY_CONFIG

# Configuration optimized for LLM API calls
# - max_retries: 5
# - initial_delay: 2.0s
# - max_delay: 120.0s
```

#### TOOL_RETRY_CONFIG
```python
from openhands.utils.retry_manager import TOOL_RETRY_CONFIG

# Configuration optimized for tool execution
# - max_retries: 3
# - initial_delay: 1.0s
# - max_delay: 30.0s
```

## Exponential Backoff

The retry delay for each attempt is calculated using exponential backoff:

```
delay = initial_delay * (exponential_base ^ attempt)
delay = min(delay, max_delay)
```

With jitter enabled, a random variation is added:

```
jitter_amount = delay * jitter_factor
actual_delay = delay + random(-jitter_amount, jitter_amount)
```

### Example Delays

With `initial_delay=1.0`, `exponential_base=2.0`, `max_delay=60.0`, and no jitter:

| Attempt | Delay |
|---------|-------|
| 1 | 1.0s |
| 2 | 2.0s |
| 3 | 4.0s |
| 4 | 8.0s |
| 5 | 16.0s |
| 6 | 32.0s |
| 7+ | 60.0s (capped) |

## Integration Examples

### LLM API Calls

The RetryManager is already integrated with LLM operations through the existing `RetryMixin` class. The LLM configuration in `llm_config.py` provides retry parameters that work seamlessly with the exponential backoff mechanism.

### Tool Execution (MCP)

Tool execution in the MCP (Model Context Protocol) system includes automatic retry logic:

```python
from openhands.utils.retry_manager import RetryConfig, RetryManager

# Configure retry for tool execution
retry_config = RetryConfig(
    max_retries=3,
    initial_delay=1.0,
    max_delay=30.0,
    retry_exceptions=(McpError, OSError, ConnectionError),
)
retry_manager = RetryManager(retry_config)

# Execute tool with retry
result = await retry_manager.execute_async(
    tool_client.call_tool,
    tool_name,
    arguments
)
```

### Custom Integration

```python
from openhands.utils.retry_manager import RetryConfig, RetryManager

# Create custom configuration for your use case
config = RetryConfig(
    max_retries=5,
    initial_delay=0.5,
    max_delay=30.0,
    retry_exceptions=(YourCustomError, AnotherError),
)
manager = RetryManager(config)

# Apply to your functions
@manager.retry
def your_function():
    # Your code that might fail transiently
    pass
```

## Best Practices

1. **Choose Appropriate Exceptions**: Only retry on transient failures (network errors, rate limits). Don't retry on permanent failures (invalid input, authentication errors).

2. **Set Reasonable Timeouts**: Don't retry timeout errors indefinitely. Consider whether the operation is worth retrying.

3. **Use Jitter**: Always enable jitter in production to prevent thundering herd problems when multiple instances retry simultaneously.

4. **Monitor Retry Metrics**: Track retry attempts to identify problematic services or operations that frequently fail.

5. **Configure Per Use Case**: Use different retry configurations for different operations:
   - Quick operations: Lower initial delay, fewer retries
   - LLM calls: Higher delays, more retries
   - Critical operations: More aggressive retry strategy

6. **Callback for Logging**: Use the `on_retry` callback to log retry attempts for debugging and monitoring.

## Error Handling

The RetryManager will:
1. Catch specified exceptions during execution
2. Apply exponential backoff with jitter
3. Retry up to `max_retries` times
4. Re-raise the last exception if all retries are exhausted

Example:
```python
try:
    result = manager.execute(risky_function)
except ConnectionError as e:
    # All retries exhausted, handle the permanent failure
    logger.error(f"Operation failed after retries: {e}")
```

## Testing

The module includes comprehensive unit tests in `tests/unit/utils/test_retry_manager.py` covering:
- Configuration validation
- Exponential backoff calculation
- Jitter behavior
- Sync and async function support
- Retry callback functionality
- Error handling

Run tests with:
```bash
pytest tests/unit/utils/test_retry_manager.py -xvs
```

## Migration Guide

### From Custom Retry Logic

If you have custom retry logic in your code:

```python
# Before
for attempt in range(max_retries):
    try:
        return make_api_call()
    except Exception as e:
        if attempt < max_retries - 1:
            time.sleep(2 ** attempt)
        else:
            raise

# After
from openhands.utils.retry_manager import RetryConfig, RetryManager

config = RetryConfig(max_retries=3, initial_delay=1.0)
manager = RetryManager(config)

@manager.retry
def make_api_call_wrapper():
    return make_api_call()

result = make_api_call_wrapper()
```

### From Tenacity

The RetryManager provides similar functionality to Tenacity with a simpler, more focused API:

```python
# Before (Tenacity)
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=60))
def my_function():
    pass

# After (RetryManager)
from openhands.utils.retry_manager import RetryConfig, RetryManager

config = RetryConfig(max_retries=3, initial_delay=1.0, max_delay=60.0)
manager = RetryManager(config)

@manager.retry
def my_function():
    pass
```

## See Also

- `openhands/llm/retry_mixin.py` - LLM-specific retry logic
- `openhands/mcp/utils.py` - MCP tool execution with retries
- `openhands/core/config/llm_config.py` - LLM configuration including retry parameters
