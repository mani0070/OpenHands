#!/usr/bin/env python3
"""Phase 2 Validation Script

Validates that Phase 2 implementation is complete and working correctly.
Run this script to verify Phase 2 success criteria.
"""

import sys
import tempfile
from unittest.mock import MagicMock

import yaml


def check_criterion(number: int, description: str, check_func) -> bool:
    """Run a validation check and print results."""
    try:
        result = check_func()
        status = '✅' if result else '❌'
        print(f'{status} Criterion {number}: {description}')
        return result
    except Exception as e:
        print(f'❌ Criterion {number}: {description}')
        print(f'   Error: {e}')
        return False


def criterion_1_workflow_control_tool():
    """Verify WorkflowControl tool exists and can be imported."""
    from openhands.agenthub.codeact_agent.tools.workflow_control import (
        WORKFLOW_CONTROL_SPEC,
        mark_phase_complete,
    )

    # Verify tool spec
    assert WORKFLOW_CONTROL_SPEC['name'] == 'workflow_control'
    assert (
        'complete'
        in WORKFLOW_CONTROL_SPEC['parameters']['properties']['action']['enum']
    )

    # Test basic functionality
    result = mark_phase_complete('Test')
    assert result.action == 'complete'

    return True


def criterion_2_tool_filtering():
    """Verify tool filtering methods exist in LangGraphController."""
    from openhands.controller.langgraph_controller import LangGraphController

    # Check methods exist
    assert hasattr(LangGraphController, '_get_tools_for_phase')
    assert hasattr(LangGraphController, '_get_system_message_for_phase')
    assert hasattr(LangGraphController, '_format_tools_for_prompt')
    assert hasattr(LangGraphController, '_on_phase_transition')

    return True


def criterion_3_system_message_updates():
    """Verify system message generation works."""
    from openhands.controller.langgraph_controller import LangGraphController

    # Load workflow
    with open('workflows/sdlc.yaml') as f:
        workflow = yaml.safe_load(f)

    # Create controller with mocks
    event_stream = MagicMock()
    event_stream.get_latest_event_id = MagicMock(return_value=0)
    event_stream.add_event = MagicMock()
    conversation_stats = MagicMock()

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump(workflow, f)
        workflow_file = f.name

    controller = LangGraphController(
        workflow_path=workflow_file,
        agent=MagicMock(),
        sid='test',
        event_stream=event_stream,
        conversation_stats=conversation_stats,
    )

    controller.agent.prompt_manager = MagicMock()
    controller.agent.prompt_manager.get_system_message = MagicMock(return_value='Base')

    # Test system message generation
    msg = controller._get_system_message_for_phase('planning')
    assert 'PLANNING' in msg or 'planning' in msg
    assert 'workflow_control' in msg

    return True


def criterion_4_unit_tests():
    """Verify Phase 2 unit tests pass."""
    import subprocess

    result = subprocess.run(
        [
            'poetry',
            'run',
            'pytest',
            'tests/unit/tools/test_workflow_control.py',
            'tests/unit/controller/test_langgraph_tool_filtering.py',
            '-v',
            '--tb=no',
        ],
        capture_output=True,
        text=True,
    )

    # Check for passing tests
    return '17 passed' in result.stdout and result.returncode == 0


def criterion_5_no_regressions():
    """Verify Phase 1 tests still pass."""
    import subprocess

    result = subprocess.run(
        [
            'poetry',
            'run',
            'pytest',
            'tests/unit/controller/test_controller_priority_system.py',
            '-v',
            '--tb=no',
        ],
        capture_output=True,
        text=True,
    )

    return '11 passed' in result.stdout and result.returncode == 0


def main():
    """Run all Phase 2 validation checks."""
    print('=' * 70)
    print('AAIW-45 Phase 2 Validation')
    print('=' * 70)
    print()

    checks = [
        (
            1,
            'WorkflowControl tool implemented and working',
            criterion_1_workflow_control_tool,
        ),
        (2, 'Tool filtering methods exist', criterion_2_tool_filtering),
        (3, 'System message generation works', criterion_3_system_message_updates),
        (4, 'Phase 2 unit tests pass (17/17)', criterion_4_unit_tests),
        (5, 'No regressions - Phase 1 tests pass (11/11)', criterion_5_no_regressions),
    ]

    results = []
    for num, desc, check_func in checks:
        result = check_criterion(num, desc, check_func)
        results.append(result)
        print()

    print('=' * 70)
    passed = sum(results)
    total = len(results)

    if passed == total:
        print(f'✅ Phase 2 Validation: ALL CHECKS PASSED ({passed}/{total})')
        print()
        print('Phase 2 is COMPLETE and ready for Phase 3!')
        return 0
    else:
        print(f'❌ Phase 2 Validation: SOME CHECKS FAILED ({passed}/{total})')
        print()
        print('Please fix failing checks before proceeding to Phase 3.')
        return 1


if __name__ == '__main__':
    sys.exit(main())
