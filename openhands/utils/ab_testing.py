"""A/B Testing Framework for Prompt Versions

This module provides tools for comparing different prompt versions through A/B testing.
It supports instance-based assignment, metrics collection, and comparative analysis.
"""

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from openhands.utils.prompt import PromptManager


@dataclass
class ABTestConfig:
    """Configuration for A/B testing between prompt versions."""

    name: str
    description: str
    control_version: str  # Path to control version config
    treatment_version: str  # Path to treatment version config
    allocation_percent: int = 50  # Percentage of instances for treatment (0-100)
    enabled: bool = True


@dataclass
class TestResult:
    """Results from a single test instance."""

    instance_id: str
    version: str
    success: bool
    completion_time: float = 0.0
    tool_calls: int = 0
    tokens_used: int = 0
    error_count: int = 0
    error_types: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class ABTestManager:
    """Manages A/B testing between different prompt versions."""

    def __init__(self, config: ABTestConfig):
        """Initialize A/B test manager.

        Args:
            config: A/B test configuration.
        """
        self.config = config
        self.control_manager: PromptManager | None = None
        self.treatment_manager: PromptManager | None = None
        self.results: list[TestResult] = []

        if config.enabled:
            self._load_prompt_managers()

    def _load_prompt_managers(self) -> None:
        """Load both control and treatment prompt managers."""
        try:
            self.control_manager = PromptManager.from_config(
                self.config.control_version
            )
        except Exception as e:
            raise ValueError(
                f'Failed to load control version {self.config.control_version}: {e}'
            )

        try:
            self.treatment_manager = PromptManager.from_config(
                self.config.treatment_version
            )
        except Exception as e:
            raise ValueError(
                f'Failed to load treatment version {self.config.treatment_version}: {e}'
            )

    def select_version(self, instance_id: str) -> tuple[str, PromptManager]:
        """Select prompt version for a given instance using consistent hashing.

        Args:
            instance_id: Unique identifier for the test instance.

        Returns:
            Tuple of (version_name, PromptManager) for the selected version.
        """
        if not self.config.enabled:
            if self.control_manager is None:
                self.control_manager = PromptManager.from_config(
                    self.config.control_version
                )
            return 'control', self.control_manager

        # Use consistent hashing for deterministic assignment
        hash_value = int(hashlib.md5(instance_id.encode()).hexdigest(), 16) % 100

        if hash_value < self.config.allocation_percent:
            return 'treatment', self.treatment_manager
        else:
            return 'control', self.control_manager

    def record_result(self, result: TestResult) -> None:
        """Record test result for analysis.

        Args:
            result: Test result to record.
        """
        self.results.append(result)

    def get_summary(self) -> dict[str, Any]:
        """Get summary statistics for the A/B test.

        Returns:
            Dictionary containing summary metrics for both versions.
        """
        control_results = [r for r in self.results if r.version == 'control']
        treatment_results = [r for r in self.results if r.version == 'treatment']

        def compute_stats(results: list[TestResult]) -> dict[str, Any]:
            if not results:
                return {
                    'count': 0,
                    'success_rate': 0.0,
                    'avg_completion_time': 0.0,
                    'avg_tool_calls': 0.0,
                    'avg_tokens': 0.0,
                    'avg_errors': 0.0,
                }

            count = len(results)
            successes = sum(1 for r in results if r.success)

            return {
                'count': count,
                'success_rate': successes / count if count > 0 else 0.0,
                'avg_completion_time': sum(r.completion_time for r in results) / count,
                'avg_tool_calls': sum(r.tool_calls for r in results) / count,
                'avg_tokens': sum(r.tokens_used for r in results) / count,
                'avg_errors': sum(r.error_count for r in results) / count,
            }

        control_stats = compute_stats(control_results)
        treatment_stats = compute_stats(treatment_results)

        # Calculate improvements
        improvements = {}
        if control_stats['count'] > 0 and treatment_stats['count'] > 0:
            improvements = {
                'success_rate': (
                    (treatment_stats['success_rate'] - control_stats['success_rate'])
                    / control_stats['success_rate']
                    * 100
                    if control_stats['success_rate'] > 0
                    else 0.0
                ),
                'completion_time': (
                    (
                        control_stats['avg_completion_time']
                        - treatment_stats['avg_completion_time']
                    )
                    / control_stats['avg_completion_time']
                    * 100
                    if control_stats['avg_completion_time'] > 0
                    else 0.0
                ),
                'tool_calls': (
                    (
                        control_stats['avg_tool_calls']
                        - treatment_stats['avg_tool_calls']
                    )
                    / control_stats['avg_tool_calls']
                    * 100
                    if control_stats['avg_tool_calls'] > 0
                    else 0.0
                ),
                'errors': (
                    (control_stats['avg_errors'] - treatment_stats['avg_errors'])
                    / control_stats['avg_errors']
                    * 100
                    if control_stats['avg_errors'] > 0
                    else 0.0
                ),
            }

        return {
            'test_name': self.config.name,
            'description': self.config.description,
            'control': control_stats,
            'treatment': treatment_stats,
            'improvements': improvements,
            'total_instances': len(self.results),
        }

    def save_results(self, output_path: str) -> None:
        """Save test results to a JSON file.

        Args:
            output_path: Path to save results.
        """
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        data = {
            'config': {
                'name': self.config.name,
                'description': self.config.description,
                'control_version': self.config.control_version,
                'treatment_version': self.config.treatment_version,
                'allocation_percent': self.config.allocation_percent,
            },
            'summary': self.get_summary(),
            'results': [asdict(r) for r in self.results],
        }

        with open(output_file, 'w') as f:
            json.dump(data, f, indent=2)

    def load_results(self, input_path: str) -> None:
        """Load test results from a JSON file.

        Args:
            input_path: Path to load results from.
        """
        with open(input_path, 'r') as f:
            data = json.load(f)

        self.results = [TestResult(**r) for r in data.get('results', [])]

    @classmethod
    def from_yaml(cls, config_path: str) -> 'ABTestManager':
        """Create ABTestManager from a YAML configuration file.

        Args:
            config_path: Path to the YAML configuration file.

        Returns:
            Initialized ABTestManager.
        """
        import yaml

        with open(config_path, 'r') as f:
            config_dict = yaml.safe_load(f)

        config = ABTestConfig(**config_dict)
        return cls(config)


def create_baseline_config(
    name: str,
    control_version: str,
    treatment_version: str,
    description: str = '',
    allocation_percent: int = 50,
) -> ABTestConfig:
    """Helper function to create a basic A/B test configuration.

    Args:
        name: Name of the A/B test.
        control_version: Path to control version config file.
        treatment_version: Path to treatment version config file.
        description: Optional description of the test.
        allocation_percent: Percentage allocation for treatment (default 50).

    Returns:
        ABTestConfig ready to use with ABTestManager.
    """
    return ABTestConfig(
        name=name,
        description=description or f'A/B test: {name}',
        control_version=control_version,
        treatment_version=treatment_version,
        allocation_percent=allocation_percent,
        enabled=True,
    )
