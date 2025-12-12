"""
Controller Performance Monitoring (AAIW-43 Phase 5)

This module provides utilities for monitoring and comparing performance
between AgentController and StateGraphController during A/B testing rollout.

Features:
- Performance metrics collection (latency, memory, errors)
- Comparison reports between controllers
- Monitoring dashboards
- Alert thresholds
"""

from __future__ import annotations

import json
import time
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from openhands.core.logger import openhands_logger as logger


@dataclass
class ControllerMetrics:
    """Metrics for a single controller execution."""

    controller_type: str  # 'AgentController' or 'StateGraphController'
    session_id: str
    start_time: float
    end_time: float | None = None
    total_iterations: int = 0
    total_actions: int = 0
    total_errors: int = 0
    total_reflections: int = 0
    total_stuck_detections: int = 0
    completion_reason: str | None = None
    final_state: str | None = None
    peak_memory_mb: float | None = None
    llm_call_count: int = 0
    llm_total_tokens: int = 0
    llm_total_cost: float = 0.0

    @property
    def duration_seconds(self) -> float | None:
        """Calculate total execution duration in seconds."""
        if self.end_time:
            return self.end_time - self.start_time
        return None

    @property
    def avg_iteration_time(self) -> float | None:
        """Calculate average time per iteration."""
        if self.total_iterations > 0 and self.duration_seconds:
            return self.duration_seconds / self.total_iterations
        return None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        data['duration_seconds'] = self.duration_seconds
        data['avg_iteration_time'] = self.avg_iteration_time
        return data


class ControllerMonitor:
    """Monitor and compare controller performance."""

    def __init__(self, metrics_dir: str = './logs/controller_metrics'):
        """Initialize controller monitor.

        Args:
            metrics_dir: Directory to store metrics files
        """
        self.metrics_dir = Path(metrics_dir)
        self.metrics_dir.mkdir(parents=True, exist_ok=True)

        self.active_sessions: dict[str, ControllerMetrics] = {}
        self.completed_sessions: list[ControllerMetrics] = []

        # Aggregated stats
        self.stats_by_controller: dict[str, dict[str, Any]] = defaultdict(
            lambda: {
                'total_sessions': 0,
                'total_duration': 0.0,
                'total_iterations': 0,
                'total_errors': 0,
                'success_count': 0,
                'error_count': 0,
                'avg_duration': 0.0,
                'avg_iterations': 0.0,
                'error_rate': 0.0,
            }
        )

    def start_session(self, session_id: str, controller_type: str) -> ControllerMetrics:
        """Start tracking a new controller session.

        Args:
            session_id: Session identifier
            controller_type: 'AgentController' or 'StateGraphController'

        Returns:
            ControllerMetrics instance for this session
        """
        metrics = ControllerMetrics(
            controller_type=controller_type,
            session_id=session_id,
            start_time=time.time(),
        )

        self.active_sessions[session_id] = metrics

        logger.info(
            f'[Monitor] Started tracking {controller_type} session {session_id}'
        )

        return metrics

    def end_session(self, session_id: str) -> ControllerMetrics | None:
        """End tracking for a controller session.

        Args:
            session_id: Session identifier

        Returns:
            Final ControllerMetrics, or None if session not found
        """
        if session_id not in self.active_sessions:
            logger.warning(f'[Monitor] Unknown session {session_id}')
            return None

        metrics = self.active_sessions.pop(session_id)
        metrics.end_time = time.time()

        self.completed_sessions.append(metrics)
        self._update_stats(metrics)
        self._save_metrics(metrics)

        logger.info(
            f'[Monitor] Ended tracking {metrics.controller_type} session {session_id} '
            f'(duration: {metrics.duration_seconds:.2f}s, iterations: {metrics.total_iterations})'
        )

        return metrics

    def update_session(
        self, session_id: str, **updates: Any
    ) -> ControllerMetrics | None:
        """Update metrics for an active session.

        Args:
            session_id: Session identifier
            **updates: Metric fields to update

        Returns:
            Updated ControllerMetrics, or None if session not found
        """
        if session_id not in self.active_sessions:
            return None

        metrics = self.active_sessions[session_id]

        for key, value in updates.items():
            if hasattr(metrics, key):
                setattr(metrics, key, value)

        return metrics

    def _update_stats(self, metrics: ControllerMetrics):
        """Update aggregated statistics."""
        controller_type = metrics.controller_type
        stats = self.stats_by_controller[controller_type]

        stats['total_sessions'] += 1

        if metrics.duration_seconds:
            stats['total_duration'] += metrics.duration_seconds

        stats['total_iterations'] += metrics.total_iterations
        stats['total_errors'] += metrics.total_errors

        if metrics.final_state in ['FINISHED', 'STOPPED']:
            stats['success_count'] += 1
        elif metrics.final_state == 'ERROR':
            stats['error_count'] += 1

        # Recalculate averages
        total = stats['total_sessions']
        if total > 0:
            stats['avg_duration'] = stats['total_duration'] / total
            stats['avg_iterations'] = stats['total_iterations'] / total
            stats['error_rate'] = stats['error_count'] / total if total > 0 else 0.0

    def _save_metrics(self, metrics: ControllerMetrics):
        """Save metrics to file."""
        filename = (
            self.metrics_dir
            / f'{metrics.controller_type}_{metrics.session_id}_{int(metrics.start_time)}.json'
        )

        try:
            with open(filename, 'w') as f:
                json.dump(metrics.to_dict(), f, indent=2)
        except Exception as e:
            logger.error(f'[Monitor] Failed to save metrics: {e}')

    def get_comparison_report(self) -> dict[str, Any]:
        """Generate comparison report between controllers.

        Returns:
            Dictionary with comparative statistics
        """
        report = {
            'timestamp': time.time(),
            'total_sessions': len(self.completed_sessions),
            'active_sessions': len(self.active_sessions),
            'controllers': {},
        }

        for controller_type, stats in self.stats_by_controller.items():
            report['controllers'][controller_type] = dict(stats)

        # Calculate relative performance
        if (
            'AgentController' in report['controllers']
            and 'StateGraphController' in report['controllers']
        ):
            agent_stats = report['controllers']['AgentController']
            state_stats = report['controllers']['StateGraphController']

            if agent_stats['avg_duration'] > 0:
                speedup = agent_stats['avg_duration'] / state_stats['avg_duration']
                report['relative_speedup'] = speedup
            else:
                report['relative_speedup'] = None

            report['error_rate_diff'] = (
                state_stats['error_rate'] - agent_stats['error_rate']
            )

        return report

    def print_comparison_report(self):
        """Print comparison report to console."""
        report = self.get_comparison_report()

        print('\n' + '=' * 80)
        print('CONTROLLER PERFORMANCE COMPARISON REPORT')
        print('=' * 80)
        print(
            f'Total Sessions: {report["total_sessions"]} | Active: {report["active_sessions"]}'
        )
        print()

        for controller_type, stats in report['controllers'].items():
            print(f'{controller_type}:')
            print(f'  Sessions: {stats["total_sessions"]}')
            print(f'  Avg Duration: {stats["avg_duration"]:.2f}s')
            print(f'  Avg Iterations: {stats["avg_iterations"]:.1f}')
            print(f'  Error Rate: {stats["error_rate"]:.1%}')
            print(
                f'  Success: {stats["success_count"]} | Errors: {stats["error_count"]}'
            )
            print()

        if 'relative_speedup' in report and report['relative_speedup']:
            speedup = report['relative_speedup']
            if speedup > 1:
                print(f'StateGraphController is {speedup:.2f}x FASTER ⚡')
            elif speedup < 1:
                print(f'StateGraphController is {1 / speedup:.2f}x SLOWER 🐌')
            else:
                print('StateGraphController performance is EQUAL')

            error_diff = report.get('error_rate_diff', 0)
            if error_diff > 0:
                print(f'StateGraphController has {error_diff:.1%} MORE errors ⚠️')
            elif error_diff < 0:
                print(f'StateGraphController has {abs(error_diff):.1%} FEWER errors ✅')

        print('=' * 80 + '\n')

    def save_comparison_report(self, filename: str | None = None):
        """Save comparison report to file.

        Args:
            filename: Output filename (default: comparison_report_<timestamp>.json)
        """
        if not filename:
            filename = f'comparison_report_{int(time.time())}.json'

        filepath = self.metrics_dir / filename

        report = self.get_comparison_report()

        try:
            with open(filepath, 'w') as f:
                json.dump(report, f, indent=2)

            logger.info(f'[Monitor] Saved comparison report to {filepath}')
        except Exception as e:
            logger.error(f'[Monitor] Failed to save comparison report: {e}')


# Global monitor instance
_global_monitor: ControllerMonitor | None = None


def get_controller_monitor() -> ControllerMonitor:
    """Get the global controller monitor instance."""
    global _global_monitor
    if _global_monitor is None:
        _global_monitor = ControllerMonitor()
    return _global_monitor
