"""Reflection module for agent self-critique and learning from failures."""

from openhands.reflection.failure_detector import (
    FailureAnalysis,
    FailureDetector,
    FailureType,
)
from openhands.reflection.reflection_module import ReflectionModule
from openhands.reflection.strategy_adjuster import Strategy, StrategyAdjuster

__all__ = [
    'ReflectionModule',
    'FailureDetector',
    'FailureType',
    'FailureAnalysis',
    'StrategyAdjuster',
    'Strategy',
]
