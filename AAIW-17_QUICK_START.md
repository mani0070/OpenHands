# AAIW-17: Quick Start Guide - SWE-agent Prompt Enhancements

This guide helps you quickly start using the new SWE-agent inspired prompt features in OpenHands.

---

## 🚀 Quick Start

### 1. Using Error Templates

**Automatic** - The PromptManager automatically loads error templates from the prompts directory.

```python
from openhands.utils.prompt import PromptManager

# Initialize with your prompts directory
manager = PromptManager('openhands/agenthub/codeact_agent/prompts')

# Use specialized error messages
error_msg = manager.get_error_message(
    'syntax_error',
    error_output='bash: line 1: unexpected EOF'
)
# Returns: Detailed syntax error guidance with examples
```

**Available Error Types**:
- `syntax_error` - Bash syntax issues
- `timeout_error` - Long-running commands
- `blocked_action` - Security/safety constraints
- `format_error` - Parsing/format issues
- Falls back to default for unknown types

### 2. Using Instance Templates

**For Task-Specific Context**:

```python
from openhands.utils.prompt import RepositoryInfo

# Render instance-specific context
instance_msg = manager.get_instance_message(
    task_description='Fix the bug in authentication module',
    repository_info=RepositoryInfo(
        repo_name='myorg/myrepo',
        repo_directory='/workspace/myrepo',
        branch_name='bugfix'
    ),
    workspace_dir='/workspace',
    hints='Check for null pointer exceptions'
)
```

### 3. Using Next-Step Templates

**For State-Aware Prompting**:

```python
# After each action, provide state context
next_step = manager.get_next_step_message(
    working_dir='/workspace/project',
    open_file='src/main.py',
    last_command='edit src/main.py',
    last_exit_code=0,
    modified_files=['src/main.py'],
    observation='Successfully edited file'
)
```

### 4. Using Versioned Prompts

**Load Specific Version**:

```python
# Load from version config
manager = PromptManager.from_config(
    'openhands/agenthub/codeact_agent/prompts/version_config_v1.0.yaml'
)

# Check version info
info = manager.get_version_info()
print(f"Using version: {info['version']}")
print(f"Features: {info['features']}")
```

### 5. Running A/B Tests

**Complete Example**:

```python
from openhands.utils.ab_testing import ABTestManager, create_baseline_config, TestResult
import time

# Create test configuration
config = create_baseline_config(
    name='prompt_comparison',
    control_version='prompts/baseline.yaml',
    treatment_version='prompts/enhanced.yaml',
    allocation_percent=50
)

# Initialize manager
ab_manager = ABTestManager(config)

# Run tests
test_instances = ['task1', 'task2', 'task3']
for instance_id in test_instances:
    # Select version (consistent per ID)
    version, pm = ab_manager.select_version(instance_id)
    
    # Run your agent test
    start = time.time()
    success, tools, tokens = run_your_test(instance_id, pm)
    duration = time.time() - start
    
    # Record result
    ab_manager.record_result(TestResult(
        instance_id=instance_id,
        version=version,
        success=success,
        completion_time=duration,
        tool_calls=tools,
        tokens_used=tokens,
        error_count=0
    ))

# Analyze results
summary = ab_manager.get_summary()
print(f"Control: {summary['control']['success_rate']:.1%} success")
print(f"Treatment: {summary['treatment']['success_rate']:.1%} success")
print(f"Improvement: {summary['improvements']['success_rate']:.1f}%")

# Save results
ab_manager.save_results('results.json')
```

---

## 📁 File Locations

**Templates**: `openhands/agenthub/codeact_agent/prompts/`
- `error_syntax.j2`
- `error_timeout.j2`
- `error_blocked.j2`
- `error_format.j2`
- `error_default.j2`
- `instance_prompt.j2`
- `demonstration.j2`
- `next_step.j2`
- `version_config_v1.0.yaml`

**Core Code**:
- `openhands/utils/prompt.py` - PromptManager
- `openhands/utils/ab_testing.py` - A/B testing framework

**Tests**:
- `tests/unit/utils/test_prompt_manager.py`

---

## 🧪 Running Tests

```bash
# Activate virtual environment
source /path/to/.venv/bin/activate

# Run all new tests
pytest tests/unit/utils/test_prompt_manager.py::test_error_template_loading -v
pytest tests/unit/utils/test_prompt_manager.py::test_get_error_message_syntax -v
pytest tests/unit/utils/test_prompt_manager.py::test_prompt_manager_from_config -v
pytest tests/unit/utils/test_prompt_manager.py::test_ab_testing_framework -v

# Or run all at once
pytest tests/unit/utils/test_prompt_manager.py -k "error_template or ab_testing or from_config" -v
```

---

## 🔧 Creating Custom Templates

### 1. Create a New Error Template

```jinja
{# error_custom.j2 #}
⚠️ CUSTOM ERROR

{{ error_message }}

<GUIDANCE>
Your custom guidance here...
</GUIDANCE>

<EXAMPLE>
# Bad:
...

# Good:
...
</EXAMPLE>
```

### 2. Create a Version Config

```yaml
# my_version.yaml
version: "1.1.0"
description: "My custom enhancements"
created_date: "2025-12-07"

features:
  error_templates: true
  custom_feature: true

templates:
  system_template_file: "system_prompt.j2"
  error_templates:
    custom_error: "error_custom.j2"

metadata:
  author: "Your Name"
```

### 3. Use Your Custom Version

```python
manager = PromptManager.from_config('prompts/my_version.yaml')
error = manager.get_error_message('custom_error', error_message='...')
```

---

## 💡 Best Practices

### Error Templates
1. **Be Specific**: Provide actionable guidance, not generic advice
2. **Include Examples**: Show bad vs. good patterns
3. **Add Debugging Tips**: Help agent learn to self-diagnose

### Versioning
1. **Document Changes**: Clear description in version config
2. **Track Features**: Use feature flags to indicate capabilities
3. **Maintain Metadata**: Author, date, related tickets

### A/B Testing
1. **Consistent IDs**: Use stable instance identifiers for reproducibility
2. **Sufficient Sample**: Test on enough instances for statistical significance
3. **Track Metrics**: Record all relevant performance indicators
4. **Save Results**: Persist results for later analysis

---

## 🆘 Troubleshooting

### Template Not Found
**Problem**: `FileNotFoundError` when loading template

**Solution**:
```python
# Check if optional templates exist
if manager.has_instance_template():
    msg = manager.get_instance_message(...)
else:
    # Fallback behavior
    msg = ''
```

### Config Loading Fails
**Problem**: YAML config not loading

**Solution**:
```python
# Verify path and YAML syntax
import yaml
with open('config.yaml') as f:
    config = yaml.safe_load(f)  # Test parsing
    print(config)  # Verify structure
```

### A/B Test Assignment Inconsistent
**Problem**: Same instance getting different versions

**Solution**:
```python
# Ensure instance IDs are strings, not changing between runs
instance_id = str(instance_id)
version, pm = ab_manager.select_version(instance_id)
```

---

## 📚 Additional Resources

- **Full Documentation**: [AAIW-17_PHASE2AB_IMPLEMENTATION_SUMMARY.md](./AAIW-17_PHASE2AB_IMPLEMENTATION_SUMMARY.md)
- **Research Background**: [SWE-agent-Prompt-Research-Findings.md](./SWE-agent-Prompt-Research-Findings.md)
- **Test Examples**: `tests/unit/utils/test_prompt_manager.py`

---

## 🤝 Contributing

Want to add new error templates or improve existing ones?

1. Create your template in `openhands/agenthub/codeact_agent/prompts/`
2. Follow the existing format (guidance, examples, tips)
3. Add tests in `tests/unit/utils/test_prompt_manager.py`
4. Update version config if needed
5. Document in summary file

---

**Last Updated**: December 7, 2025  
**Version**: 1.0
