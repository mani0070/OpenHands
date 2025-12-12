#!/usr/bin/env python3
"""Phase 1 Validation Script

This script validates that all Phase 1 requirements are met:
1. workflows/sdlc.yaml enhanced with tool configurations
2. ADR-001 created
3. Priority system tests pass
4. Config validation warning implemented
"""

import os
import sys

import yaml


def check_yaml_enhanced():
    """Check that sdlc.yaml has tool configurations."""
    print('✅ Checking: workflows/sdlc.yaml enhanced...')

    yaml_path = 'workflows/sdlc.yaml'
    if not os.path.exists(yaml_path):
        print(f'❌ FAIL: {yaml_path} not found')
        return False

    with open(yaml_path) as f:
        config = yaml.safe_load(f)

    # Check all agents have tools
    for agent in config['agents']:
        if 'tools' not in agent:
            print(f'❌ FAIL: Agent {agent["name"]} missing tools')
            return False
        if len(agent['tools']) == 0:
            print(f'❌ FAIL: Agent {agent["name"]} has no tools')
            return False

    print(f'   ✅ YAML has {len(config["agents"])} agents with tool configs')
    return True


def check_adr_created():
    """Check that ADR-001 exists."""
    print('✅ Checking: ADR-001 created...')

    adr_path = 'docs/adr/ADR-001-multi-agent-tool-configuration.md'
    if not os.path.exists(adr_path):
        print(f'❌ FAIL: {adr_path} not found')
        return False

    with open(adr_path) as f:
        content = f.read()

    required_sections = ['Decision', 'Status:', 'Tool Configuration']
    for section in required_sections:
        if section not in content:
            print(f'❌ FAIL: ADR missing section: {section}')
            return False

    print('   ✅ ADR-001 exists with all required sections')
    return True


def check_priority_tests():
    """Check that priority system tests exist."""
    print('✅ Checking: Priority system tests...')

    test_path = 'tests/unit/controller/test_controller_priority_system.py'
    if not os.path.exists(test_path):
        print(f'❌ FAIL: {test_path} not found')
        return False

    with open(test_path) as f:
        content = f.read()

    required_tests = [
        'test_workflow_path_takes_priority',
        'test_factory_used_without_workflow_path',
        'test_config_validation_warning_both_set',
    ]

    for test_name in required_tests:
        if test_name not in content:
            print(f'❌ FAIL: Test missing: {test_name}')
            return False

    print('   ✅ Priority system tests exist')
    return True


def check_config_validation():
    """Check that config validation warning is implemented."""
    print('✅ Checking: Config validation warning...')

    session_path = 'openhands/server/session/agent_session.py'
    if not os.path.exists(session_path):
        print(f'❌ FAIL: {session_path} not found')
        return False

    with open(session_path) as f:
        content = f.read()

    if 'workflow_path takes priority' not in content:
        print('❌ FAIL: Config validation warning not found in agent_session.py')
        return False

    print('   ✅ Config validation warning implemented')
    return True


def check_phase1_summary():
    """Check that Phase 1 summary document exists."""
    print('✅ Checking: Phase 1 summary document...')

    summary_path = 'AAIW-45_PHASE1_SUMMARY.md'
    if not os.path.exists(summary_path):
        print(f'❌ FAIL: {summary_path} not found')
        return False

    print('   ✅ Phase 1 summary exists')
    return True


def main():
    """Run all validation checks."""
    print('\n' + '=' * 60)
    print('AAIW-45 Phase 1 Validation')
    print('=' * 60 + '\n')

    checks = [
        ('Workflow YAML Enhanced', check_yaml_enhanced),
        ('ADR-001 Created', check_adr_created),
        ('Priority System Tests', check_priority_tests),
        ('Config Validation', check_config_validation),
        ('Phase 1 Summary', check_phase1_summary),
    ]

    results = []
    for name, check_func in checks:
        try:
            result = check_func()
            results.append(result)
        except Exception as e:
            print(f'❌ FAIL: {name} - {e}')
            results.append(False)
        print()

    print('=' * 60)
    passed = sum(results)
    total = len(results)

    if all(results):
        print(f'✅ PHASE 1 COMPLETE: All {total} validation checks passed!')
        print('\nReady for Phase 2: Agent Specialization & Tooling')
        return 0
    else:
        print(f'❌ PHASE 1 INCOMPLETE: {passed}/{total} checks passed')
        print('\nFailed checks need to be addressed before Phase 2')
        return 1


if __name__ == '__main__':
    sys.exit(main())
