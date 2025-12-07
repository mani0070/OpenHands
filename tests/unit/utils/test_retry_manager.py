"""Unit tests for the RetryManager class."""

import asyncio
import time
from unittest.mock import MagicMock

import pytest

from openhands.utils.retry_manager import (
    DEFAULT_RETRY_CONFIG,
    LLM_RETRY_CONFIG,
    TOOL_RETRY_CONFIG,
    RetryConfig,
    RetryManager,
)


class TestRetryConfig:
    """Tests for RetryConfig class."""

    def test_default_config(self):
        """Test default configuration values."""
        config = RetryConfig()
        assert config.max_retries == 3
        assert config.initial_delay == 1.0
        assert config.max_delay == 60.0
        assert config.exponential_base == 2.0
        assert config.jitter is True
        assert config.jitter_factor == 0.1
        assert config.retry_exceptions == (Exception,)

    def test_custom_config(self):
        """Test custom configuration values."""
        config = RetryConfig(
            max_retries=5,
            initial_delay=2.0,
            max_delay=120.0,
            exponential_base=3.0,
            jitter=False,
            jitter_factor=0.2,
            retry_exceptions=(ValueError, TypeError),
        )
        assert config.max_retries == 5
        assert config.initial_delay == 2.0
        assert config.max_delay == 120.0
        assert config.exponential_base == 3.0
        assert config.jitter is False
        assert config.jitter_factor == 0.2
        assert config.retry_exceptions == (ValueError, TypeError)

    def test_invalid_max_retries(self):
        """Test that negative max_retries raises ValueError."""
        with pytest.raises(ValueError, match='max_retries must be non-negative'):
            RetryConfig(max_retries=-1)

    def test_invalid_initial_delay(self):
        """Test that negative initial_delay raises ValueError."""
        with pytest.raises(ValueError, match='initial_delay must be non-negative'):
            RetryConfig(initial_delay=-1.0)

    def test_invalid_max_delay(self):
        """Test that max_delay less than initial_delay raises ValueError."""
        with pytest.raises(
            ValueError,
            match='max_delay must be greater than or equal to initial_delay',
        ):
            RetryConfig(initial_delay=10.0, max_delay=5.0)

    def test_invalid_exponential_base(self):
        """Test that exponential_base <= 1.0 raises ValueError."""
        with pytest.raises(ValueError, match='exponential_base must be greater than'):
            RetryConfig(exponential_base=1.0)

    def test_invalid_jitter_factor(self):
        """Test that jitter_factor outside [0.0, 1.0] raises ValueError."""
        with pytest.raises(ValueError, match='jitter_factor must be between'):
            RetryConfig(jitter_factor=1.5)
        with pytest.raises(ValueError, match='jitter_factor must be between'):
            RetryConfig(jitter_factor=-0.1)


class TestRetryManager:
    """Tests for RetryManager class."""

    def test_calculate_delay_no_jitter(self):
        """Test delay calculation without jitter."""
        config = RetryConfig(
            initial_delay=1.0,
            max_delay=60.0,
            exponential_base=2.0,
            jitter=False,
        )
        manager = RetryManager(config)

        # Test exponential backoff
        assert manager.calculate_delay(0) == 1.0
        assert manager.calculate_delay(1) == 2.0
        assert manager.calculate_delay(2) == 4.0
        assert manager.calculate_delay(3) == 8.0

        # Test max_delay cap
        assert manager.calculate_delay(10) == 60.0

    def test_calculate_delay_with_jitter(self):
        """Test delay calculation with jitter."""
        config = RetryConfig(
            initial_delay=1.0,
            max_delay=60.0,
            exponential_base=2.0,
            jitter=True,
            jitter_factor=0.1,
        )
        manager = RetryManager(config)

        # Test that jitter produces values in expected range
        for attempt in range(5):
            delay = manager.calculate_delay(attempt)
            base_delay = min(1.0 * (2.0**attempt), 60.0)
            jitter_amount = base_delay * 0.1

            # Delay should be within jitter range
            assert base_delay - jitter_amount <= delay <= base_delay + jitter_amount

    def test_sync_success_on_first_attempt(self):
        """Test successful execution on first attempt (sync)."""
        config = RetryConfig(max_retries=3)
        manager = RetryManager(config)

        call_count = 0

        @manager.retry
        def successful_func():
            nonlocal call_count
            call_count += 1
            return 'success'

        result = successful_func()
        assert result == 'success'
        assert call_count == 1

    def test_sync_success_after_retries(self):
        """Test successful execution after retries (sync)."""
        config = RetryConfig(max_retries=3, initial_delay=0.1)
        manager = RetryManager(config)

        call_count = 0

        @manager.retry
        def eventually_successful_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError('Temporary failure')
            return 'success'

        result = eventually_successful_func()
        assert result == 'success'
        assert call_count == 3

    def test_sync_failure_after_max_retries(self):
        """Test failure after max retries (sync)."""
        config = RetryConfig(max_retries=2, initial_delay=0.1)
        manager = RetryManager(config)

        call_count = 0

        @manager.retry
        def always_fails():
            nonlocal call_count
            call_count += 1
            raise ValueError('Permanent failure')

        with pytest.raises(ValueError, match='Permanent failure'):
            always_fails()

        # Should be called max_retries + 1 times (initial + retries)
        assert call_count == 3

    def test_sync_non_retryable_exception(self):
        """Test that non-retryable exceptions are not retried (sync)."""
        config = RetryConfig(max_retries=3, retry_exceptions=(ValueError,))
        manager = RetryManager(config)

        call_count = 0

        @manager.retry
        def raises_type_error():
            nonlocal call_count
            call_count += 1
            raise TypeError('Not retryable')

        with pytest.raises(TypeError, match='Not retryable'):
            raises_type_error()

        # Should only be called once
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_async_success_on_first_attempt(self):
        """Test successful execution on first attempt (async)."""
        config = RetryConfig(max_retries=3)
        manager = RetryManager(config)

        call_count = 0

        @manager.retry
        async def successful_async_func():
            nonlocal call_count
            call_count += 1
            return 'success'

        result = await successful_async_func()
        assert result == 'success'
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_async_success_after_retries(self):
        """Test successful execution after retries (async)."""
        config = RetryConfig(max_retries=3, initial_delay=0.1)
        manager = RetryManager(config)

        call_count = 0

        @manager.retry
        async def eventually_successful_async_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError('Temporary failure')
            return 'success'

        result = await eventually_successful_async_func()
        assert result == 'success'
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_async_failure_after_max_retries(self):
        """Test failure after max retries (async)."""
        config = RetryConfig(max_retries=2, initial_delay=0.1)
        manager = RetryManager(config)

        call_count = 0

        @manager.retry
        async def always_fails_async():
            nonlocal call_count
            call_count += 1
            raise ValueError('Permanent failure')

        with pytest.raises(ValueError, match='Permanent failure'):
            await always_fails_async()

        # Should be called max_retries + 1 times
        assert call_count == 3

    def test_on_retry_callback(self):
        """Test that on_retry callback is called correctly."""
        config = RetryConfig(max_retries=3, initial_delay=0.1)
        manager = RetryManager(config)

        retry_attempts = []

        def on_retry(attempt, exception):
            retry_attempts.append((attempt, str(exception)))

        call_count = 0

        @manager.retry(on_retry=on_retry)
        def eventually_successful_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError(f'Failure {call_count}')
            return 'success'

        result = eventually_successful_func()
        assert result == 'success'
        assert len(retry_attempts) == 2
        assert retry_attempts[0] == (1, 'Failure 1')
        assert retry_attempts[1] == (2, 'Failure 2')

    def test_execute_method_sync(self):
        """Test execute method for sync functions."""
        config = RetryConfig(max_retries=3, initial_delay=0.1)
        manager = RetryManager(config)

        call_count = 0

        def my_func(arg1, arg2, kwarg1=None):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError('Temporary failure')
            return f'{arg1}-{arg2}-{kwarg1}'

        result = manager.execute(my_func, 'a', 'b', kwarg1='c')
        assert result == 'a-b-c'
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_execute_async_method(self):
        """Test execute_async method for async functions."""
        config = RetryConfig(max_retries=3, initial_delay=0.1)
        manager = RetryManager(config)

        call_count = 0

        async def my_async_func(arg1, arg2, kwarg1=None):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError('Temporary failure')
            return f'{arg1}-{arg2}-{kwarg1}'

        result = await manager.execute_async(my_async_func, 'a', 'b', kwarg1='c')
        assert result == 'a-b-c'
        assert call_count == 2

    def test_delay_timing(self):
        """Test that delays are actually applied."""
        config = RetryConfig(
            max_retries=2, initial_delay=0.1, exponential_base=2.0, jitter=False
        )
        manager = RetryManager(config)

        call_times = []

        @manager.retry
        def failing_func():
            call_times.append(time.time())
            raise ValueError('Always fails')

        start_time = time.time()
        try:
            failing_func()
        except ValueError:
            pass
        total_time = time.time() - start_time

        # Should have 3 calls (initial + 2 retries)
        assert len(call_times) == 3

        # Check approximate delays between calls
        # First retry delay: 0.1s, Second retry delay: 0.2s
        # Total should be approximately 0.3s + execution time
        assert total_time >= 0.3


class TestDefaultConfigs:
    """Tests for predefined retry configurations."""

    def test_default_retry_config(self):
        """Test DEFAULT_RETRY_CONFIG values."""
        assert DEFAULT_RETRY_CONFIG.max_retries == 3
        assert DEFAULT_RETRY_CONFIG.initial_delay == 1.0
        assert DEFAULT_RETRY_CONFIG.max_delay == 60.0

    def test_llm_retry_config(self):
        """Test LLM_RETRY_CONFIG values."""
        assert LLM_RETRY_CONFIG.max_retries == 5
        assert LLM_RETRY_CONFIG.initial_delay == 2.0
        assert LLM_RETRY_CONFIG.max_delay == 120.0

    def test_tool_retry_config(self):
        """Test TOOL_RETRY_CONFIG values."""
        assert TOOL_RETRY_CONFIG.max_retries == 3
        assert TOOL_RETRY_CONFIG.initial_delay == 1.0
        assert TOOL_RETRY_CONFIG.max_delay == 30.0

    def test_default_configs_have_jitter(self):
        """Test that all default configs have jitter enabled."""
        assert DEFAULT_RETRY_CONFIG.jitter is True
        assert LLM_RETRY_CONFIG.jitter is True
        assert TOOL_RETRY_CONFIG.jitter is True
