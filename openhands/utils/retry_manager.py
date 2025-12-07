"""RetryManager for handling transient failures with exponential backoff and jitter.

This module provides a robust retry mechanism for handling transient failures such as
API rate limits and network issues. It implements exponential backoff with optional
jitter to prevent thundering herd problems.
"""

import asyncio
import random
import time
from functools import wraps
from typing import Any, Callable, TypeVar

from openhands.core.logger import openhands_logger as logger

T = TypeVar('T')


class RetryConfig:
    """Configuration for retry behavior.
    
    Attributes:
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay in seconds before first retry
        max_delay: Maximum delay in seconds between retries
        exponential_base: Base for exponential backoff calculation (default: 2)
        jitter: Whether to add random jitter to prevent thundering herd (default: True)
        jitter_factor: Maximum jitter factor (0.0 to 1.0, default: 0.1)
        retry_exceptions: Tuple of exception types to retry on
    """
    
    def __init__(
        self,
        max_retries: int = 3,
        initial_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0,
        jitter: bool = True,
        jitter_factor: float = 0.1,
        retry_exceptions: tuple[type[Exception], ...] = (Exception,),
    ):
        """Initialize retry configuration.
        
        Args:
            max_retries: Maximum number of retry attempts
            initial_delay: Initial delay in seconds before first retry
            max_delay: Maximum delay in seconds between retries
            exponential_base: Base for exponential backoff calculation
            jitter: Whether to add random jitter to prevent thundering herd
            jitter_factor: Maximum jitter factor (0.0 to 1.0)
            retry_exceptions: Tuple of exception types to retry on
        """
        if max_retries < 0:
            raise ValueError('max_retries must be non-negative')
        if initial_delay < 0:
            raise ValueError('initial_delay must be non-negative')
        if max_delay < initial_delay:
            raise ValueError('max_delay must be greater than or equal to initial_delay')
        if exponential_base <= 1.0:
            raise ValueError('exponential_base must be greater than 1.0')
        if not 0.0 <= jitter_factor <= 1.0:
            raise ValueError('jitter_factor must be between 0.0 and 1.0')
            
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.jitter = jitter
        self.jitter_factor = jitter_factor
        self.retry_exceptions = retry_exceptions


class RetryManager:
    """Manager for retry logic with exponential backoff and jitter.
    
    This class provides methods to wrap functions with retry logic, supporting
    both synchronous and asynchronous functions. It implements exponential backoff
    with optional jitter to prevent thundering herd problems.
    
    Example:
        >>> config = RetryConfig(max_retries=3, initial_delay=1.0)
        >>> manager = RetryManager(config)
        >>> 
        >>> @manager.retry
        >>> def my_function():
        >>>     # Function that might fail transiently
        >>>     pass
    """
    
    def __init__(self, config: RetryConfig):
        """Initialize RetryManager with configuration.
        
        Args:
            config: RetryConfig instance with retry parameters
        """
        self.config = config
    
    def calculate_delay(self, attempt: int) -> float:
        """Calculate delay for a given attempt with exponential backoff and jitter.
        
        Args:
            attempt: Current attempt number (0-indexed)
        
        Returns:
            Delay in seconds before next retry
        """
        # Calculate base exponential delay
        delay = self.config.initial_delay * (self.config.exponential_base ** attempt)
        
        # Cap at max_delay
        delay = min(delay, self.config.max_delay)
        
        # Add jitter if enabled
        if self.config.jitter:
            jitter_amount = delay * self.config.jitter_factor
            jitter = random.uniform(-jitter_amount, jitter_amount)
            delay = max(0, delay + jitter)
        
        return delay
    
    def retry(
        self,
        func: Callable[..., T] | None = None,
        *,
        on_retry: Callable[[int, Exception], None] | None = None,
    ) -> Callable[..., T]:
        """Decorator to add retry logic to a function.
        
        Args:
            func: Function to wrap with retry logic
            on_retry: Optional callback called on each retry with (attempt, exception)
        
        Returns:
            Wrapped function with retry logic
            
        Example:
            >>> @retry_manager.retry
            >>> def my_function():
            >>>     pass
            >>>     
            >>> @retry_manager.retry(on_retry=lambda a, e: print(f"Retry {a}"))
            >>> def my_function():
            >>>     pass
        """
        def decorator(f: Callable[..., T]) -> Callable[..., T]:
            if asyncio.iscoroutinefunction(f):
                return self._wrap_async(f, on_retry)
            else:
                return self._wrap_sync(f, on_retry)
        
        # Support both @retry and @retry() syntax
        if func is not None:
            return decorator(func)
        return decorator
    
    def _wrap_sync(
        self,
        func: Callable[..., T],
        on_retry: Callable[[int, Exception], None] | None = None,
    ) -> Callable[..., T]:
        """Wrap synchronous function with retry logic.
        
        Args:
            func: Synchronous function to wrap
            on_retry: Optional callback called on each retry
        
        Returns:
            Wrapped function
        """
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            last_exception = None
            
            for attempt in range(self.config.max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except self.config.retry_exceptions as e:
                    last_exception = e
                    
                    if attempt < self.config.max_retries:
                        delay = self.calculate_delay(attempt)
                        logger.warning(
                            f'Attempt {attempt + 1}/{self.config.max_retries + 1} failed '
                            f'for {func.__name__}: {e}. Retrying in {delay:.2f}s...'
                        )
                        
                        if on_retry:
                            on_retry(attempt + 1, e)
                        
                        time.sleep(delay)
                    else:
                        logger.error(
                            f'All {self.config.max_retries + 1} attempts failed '
                            f'for {func.__name__}: {e}'
                        )
            
            # This should never be None due to loop structure, but satisfies type checker
            if last_exception is not None:
                raise last_exception
            raise RuntimeError('Unexpected retry loop completion')
        
        return wrapper
    
    def _wrap_async(
        self,
        func: Callable[..., T],
        on_retry: Callable[[int, Exception], None] | None = None,
    ) -> Callable[..., T]:
        """Wrap asynchronous function with retry logic.
        
        Args:
            func: Asynchronous function to wrap
            on_retry: Optional callback called on each retry
        
        Returns:
            Wrapped async function
        """
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> T:
            last_exception = None
            
            for attempt in range(self.config.max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except self.config.retry_exceptions as e:
                    last_exception = e
                    
                    if attempt < self.config.max_retries:
                        delay = self.calculate_delay(attempt)
                        logger.warning(
                            f'Attempt {attempt + 1}/{self.config.max_retries + 1} failed '
                            f'for {func.__name__}: {e}. Retrying in {delay:.2f}s...'
                        )
                        
                        if on_retry:
                            on_retry(attempt + 1, e)
                        
                        await asyncio.sleep(delay)
                    else:
                        logger.error(
                            f'All {self.config.max_retries + 1} attempts failed '
                            f'for {func.__name__}: {e}'
                        )
            
            # This should never be None due to loop structure, but satisfies type checker
            if last_exception is not None:
                raise last_exception
            raise RuntimeError('Unexpected retry loop completion')
        
        return wrapper
    
    def execute(
        self,
        func: Callable[..., T],
        *args: Any,
        on_retry: Callable[[int, Exception], None] | None = None,
        **kwargs: Any,
    ) -> T:
        """Execute a function with retry logic without using a decorator.
        
        Args:
            func: Function to execute
            *args: Positional arguments for func
            on_retry: Optional callback called on each retry
            **kwargs: Keyword arguments for func
        
        Returns:
            Result from func
            
        Example:
            >>> manager = RetryManager(RetryConfig())
            >>> result = manager.execute(my_function, arg1, arg2, kwarg1=value1)
        """
        wrapped = self.retry(func, on_retry=on_retry)
        return wrapped(*args, **kwargs)
    
    async def execute_async(
        self,
        func: Callable[..., T],
        *args: Any,
        on_retry: Callable[[int, Exception], None] | None = None,
        **kwargs: Any,
    ) -> T:
        """Execute an async function with retry logic without using a decorator.
        
        Args:
            func: Async function to execute
            *args: Positional arguments for func
            on_retry: Optional callback called on each retry
            **kwargs: Keyword arguments for func
        
        Returns:
            Result from func
            
        Example:
            >>> manager = RetryManager(RetryConfig())
            >>> result = await manager.execute_async(my_async_function, arg1, arg2)
        """
        wrapped = self.retry(func, on_retry=on_retry)
        return await wrapped(*args, **kwargs)


# Default retry configurations for common use cases
DEFAULT_RETRY_CONFIG = RetryConfig(
    max_retries=3,
    initial_delay=1.0,
    max_delay=60.0,
    exponential_base=2.0,
    jitter=True,
    jitter_factor=0.1,
)

LLM_RETRY_CONFIG = RetryConfig(
    max_retries=5,
    initial_delay=2.0,
    max_delay=120.0,
    exponential_base=2.0,
    jitter=True,
    jitter_factor=0.1,
)

TOOL_RETRY_CONFIG = RetryConfig(
    max_retries=3,
    initial_delay=1.0,
    max_delay=30.0,
    exponential_base=2.0,
    jitter=True,
    jitter_factor=0.1,
)
