# SWE-agent Prompt Integration Research Findings

**Issue**: AAIW-9 - AAIMANI-5: Integrate SWE-agent Base Prompt  
**Date**: December 7, 2025  
**Status**: Phase 1 Complete - Research & Analysis

---

## Executive Summary

This document presents comprehensive research findings comparing SWE-agent's proven prompt architecture with OpenHands' current system. The analysis identifies key integration opportunities and provides a phased implementation strategy to enhance agent reasoning and performance.

---

## 1. SWE-agent Prompt Architecture

### 1.1 Core Components

SWE-agent uses a **modular, hierarchical approach** with distinct template types:

#### System Template
- Defines agent's core role and behavior guidelines
- Sets expectations for tool usage and interaction patterns
- Establishes quality standards and constraints

#### Instance Template
- Problem-specific context (GitHub issue, task description)
- Includes repository information and relevant metadata
- Formats task details in a consistent, parseable structure

#### Next Step Template
- Provides contextual feedback after each agent action
- Includes observation data and state information
- Adapts based on previous action success/failure

#### Error Templates
- Specialized guidance for specific error types:
  - **Shell syntax errors**: Bash validation output
  - **Timeout errors**: Command cancellation with suggestions
  - **Blocked actions**: Security/safety constraint explanations
  - **Format errors**: Parsing and structure corrections

#### Demonstration Template
- Shows examples of correct behavior patterns
- Can be loaded from trajectory files
- Supports both inline and referenced demonstrations

### 1.2 State Management System

**Key Innovation**: Explicit state extraction after each action

```python
# Example from SWE-agent
def main():
    current_file = registry.get("CURRENT_FILE")
    open_file = "n/a" if not current_file else str(Path(current_file).resolve())
    state = {"open_file": open_file, "working_dir": os.getcwd()}
    print(json.dumps(state))
```

**Benefits**:
- Agent maintains awareness of context (current file, working directory)
- State variables available for template formatting
- Enables smarter next-step prompts based on current context

### 1.3 Tool Documentation

**Self-documenting tools from YAML configs**:

```yaml
tools:
  filemap:
    signature: "filemap <file_path>"
    docstring: "Print contents of file, skipping lengthy functions"
    arguments:
      - name: file_path
        type: string
        description: The path to the file to be read
        required: true
```

**Auto-generation**:
- Tool descriptions compiled from config files
- Injected into system prompt via `command_docs` variable
- Updates automatically when tools are added/modified

### 1.4 Prompt Versioning

**Configuration-based versioning system**:

```yaml
# config/default.yaml
agent:
  templates:
    system_template: "..."
    instance_template: "..."
    next_step_template: "..."
  model:
    name: "gpt-4o"
```

**Features**:
- Multiple config files can be layered (hierarchical merge)
- Easy A/B testing via `--config` flag
- Version control friendly (configs in git)
- Simple rollback to previous versions

### 1.5 Template Rendering

**Jinja2-based template system**:

```python
from jinja2 import Template

system_msg = Template(self.templates.system_template).render(**self._get_format_dict())
```

**Available variables**:
- `command_docs`: Auto-generated tool documentation
- `problem_statement`: Task description
- `repo`: Repository name
- `open_file`: Currently open file (from state)
- `working_dir`: Current directory (from state)
- Custom variables from problem statement

---

## 2. OpenHands Current Architecture

### 2.1 Template System

**Location**: `/openhands/agenthub/codeact_agent/prompts/`

**Core Templates**:
- `system_prompt.j2` - Base agent instructions
- `system_prompt_long_horizon.j2` - Complex multi-step tasks
- `system_prompt_interactive.j2` - User interaction scenarios
- `system_prompt_tech_philosophy.j2` - Coding standards
- `user_prompt.j2` - User message formatting
- `additional_info.j2` - Context information
- `microagent_info.j2` - Microagent documentation

**Template Inheritance**:
```jinja
{% include "system_prompt.j2" %}

<TASK_MANAGEMENT>
* Use task_tracker tool to organize work
* Update status immediately upon completion
</TASK_MANAGEMENT>
```

### 2.2 PromptManager Class

**Location**: `/openhands/utils/prompt.py`

**Key Methods**:
```python
class PromptManager:
    def __init__(self, prompt_dir: str, system_prompt_filename: str = 'system_prompt.j2')
    def get_system_message(self, **context) -> str
    def get_example_user_message(self) -> str
    def build_workspace_context(...) -> str
    def build_microagent_info(...) -> str
```

**Capabilities**:
- Loads templates from configurable directories
- Renders with context (repository_info, runtime_info, conversation_instructions)
- Supports multiple agent types
- Integrates microagent knowledge

### 2.3 Current Context System

**Repository Info**:
```python
@dataclass
class RepositoryInfo:
    repo_name: str
    base_commit: str
    head_commit: str | None
```

**Runtime Info**:
```python
@dataclass
class RuntimeInfo:
    project_name: str
    image_tag: str
```

**Conversation Instructions**:
```python
@dataclass
class ConversationInstructions:
    title: str | None
    content: str
```

### 2.4 Agent Types

**Multiple specialized agents**:
- **CodeActAgent**: Primary coding agent
- **BrowsingAgent**: Web navigation and interaction
- **ReadOnlyAgent**: Code analysis without modifications
- **VisualBrowsingAgent**: Vision-capable web browsing

Each agent has its own prompt structure optimized for its task domain.

---

## 3. Gap Analysis

### 3.1 Feature Comparison Matrix

| Feature | SWE-agent | OpenHands | Gap Severity | Priority |
|---------|-----------|-----------|--------------|----------|
| **Modular prompts** | ✅ Separate system/instance/next-step | ✅ Template inheritance | 🟡 Medium | Medium |
| **State tracking** | ✅ JSON state after each action | ⚠️ Implicit in observations | 🔴 High | High |
| **Tool documentation** | ✅ Auto-generated from YAML | ✅ From action space | 🟢 Low | Low |
| **Error templates** | ✅ Specialized per error type | ⚠️ Generic error handling | 🔴 High | High |
| **Demonstrations** | ✅ Dedicated template | ⚠️ Mixed into history | 🟡 Medium | Medium |
| **Prompt versioning** | ✅ Config-based versioning | ❌ No versioning system | 🔴 High | High |
| **File context** | ✅ Line numbers + context | ✅ Via tools | 🟢 Low | Low |
| **Next-step awareness** | ✅ Context-aware prompts | ⚠️ Generic observation | 🟡 Medium | High |

### 3.2 Critical Missing Features

#### 1. Explicit State Tracking (HIGH PRIORITY)
**Problem**: Agent doesn't maintain explicit awareness of:
- Current open file
- Working directory
- Last successful operation
- Environmental state

**Impact**: Reduced context awareness leads to:
- Redundant file operations
- Directory confusion
- Lost context between steps

**Solution**: Implement state extraction mechanism similar to SWE-agent's `_state` command

#### 2. Specialized Error Templates (HIGH PRIORITY)
**Problem**: Generic error handling doesn't provide specific guidance for:
- Bash syntax errors
- Command timeouts
- Blocked/unsafe actions
- Format/parsing errors

**Impact**: 
- Agent may repeat same errors
- No specific recovery guidance
- Increased retry attempts

**Solution**: Create error-specific template system

#### 3. Prompt Versioning (HIGH PRIORITY)
**Problem**: No systematic way to:
- Version prompt changes
- A/B test prompt improvements
- Rollback to previous versions
- Compare prompt effectiveness

**Impact**:
- Difficult to measure prompt improvements
- Risky to deploy prompt changes
- No empirical basis for optimization

**Solution**: Implement config-based versioning system

---

## 4. Integration Strategy

### Phase 2A: Enhance Existing Templates (LOW RISK, HIGH VALUE)

**Duration**: 1-2 weeks  
**Risk Level**: Low  
**Expected Impact**: High

#### Objectives:
1. Add specialized error templates to PromptManager
2. Implement explicit state tracking mechanism
3. Create structured demonstration template

#### Implementation Steps:

**Step 1: Error Template System**
```python
# Add to PromptManager
class PromptManager:
    def __init__(self, ...):
        # Existing code...
        self.error_templates = {
            'syntax_error': self._load_template('error_syntax.j2'),
            'timeout_error': self._load_template('error_timeout.j2'),
            'blocked_action': self._load_template('error_blocked.j2'),
            'format_error': self._load_template('error_format.j2'),
        }
    
    def get_error_message(self, error_type: str, **context) -> str:
        template = self.error_templates.get(error_type)
        if template:
            return template.render(**context).strip()
        return self.default_error_template.render(**context).strip()
```

**Step 2: State Tracking**
```python
# Add state extraction to runtime
class Runtime:
    def get_agent_state(self) -> dict[str, str]:
        """Extract current agent state for prompt context"""
        return {
            'working_dir': self.get_working_directory(),
            'open_file': self.get_current_file(),
            'last_command': self.get_last_command(),
            'last_exit_code': self.get_last_exit_code(),
        }
```

**Step 3: Demonstration Structure**
```jinja
{# demonstration_template.j2 #}
<DEMONSTRATION>
Here is an example of how to solve a similar task:

{{ demonstration_content }}

</DEMONSTRATION>
```

**Testing**: Use AAIW-8 (simple syntax error task) as validation

### Phase 2B: Implement Versioning (MEDIUM RISK)

**Duration**: 1 week  
**Risk Level**: Medium  
**Expected Impact**: Medium-High

#### Objectives:
1. Add version tags to prompt templates
2. Create config system for version selection
3. Enable A/B testing infrastructure
4. Implement metrics collection

#### Implementation Steps:

**Step 1: Version Tags**
```yaml
# config/prompts/v1.0.yaml
version: "1.0.0"
description: "SWE-agent inspired prompts - initial release"
agent:
  templates:
    system_template_file: "system_prompt_v1.j2"
    error_templates_enabled: true
    state_tracking_enabled: true
```

**Step 2: Version Selection**
```python
class PromptManager:
    @classmethod
    def from_config(cls, config_path: str) -> 'PromptManager':
        config = load_yaml(config_path)
        version = config.get('version', 'latest')
        return cls(
            prompt_dir=get_prompt_dir_for_version(version),
            config=config
        )
```

**Step 3: A/B Testing Framework**
```python
class ABTestManager:
    def select_prompt_version(self, instance_id: str) -> str:
        """Select prompt version based on A/B test configuration"""
        hash_value = hash(instance_id) % 100
        if hash_value < 50:
            return "v1.0"  # Control
        return "v1.1"  # Treatment
```

**Testing**: Run comparative tests on SWE-bench lite instances

### Phase 2C: Refactor for Modularity (HIGHER RISK)

**Duration**: 2-3 weeks  
**Risk Level**: High  
**Expected Impact**: High (long-term)

#### Objectives:
1. Separate instance template from system template
2. Create next-step template variations
3. Implement context-aware prompt rendering
4. Optimize token usage

#### Implementation Steps:

**Step 1: Template Separation**
```python
class PromptManager:
    def get_system_message(self) -> str:
        """Get system message (sent once at start)"""
        return self.system_template.render(**self.system_context)
    
    def get_instance_message(self, problem_statement: str) -> str:
        """Get instance-specific message"""
        return self.instance_template.render(
            problem_statement=problem_statement,
            **self.instance_context
        )
    
    def get_next_step_message(self, observation: str, state: dict) -> str:
        """Get context-aware next step message"""
        return self.next_step_template.render(
            observation=observation,
            **state,
            **self.step_context
        )
```

**Step 2: Context-Aware Rendering**
```python
def select_next_step_template(self, state: dict, last_action: str) -> Template:
    """Select appropriate next-step template based on context"""
    if last_action.startswith('edit'):
        return self.next_step_after_edit_template
    elif last_action.startswith('test'):
        return self.next_step_after_test_template
    else:
        return self.next_step_default_template
```

**Testing**: Comprehensive evaluation on full SWE-bench dataset

---

## 5. Testing & Validation Plan

### 5.1 Test Tasks (5 Required by Acceptance Criteria)

**Task 1: Simple Bug Fix**
- File: Python file with syntax error
- Expected: Agent identifies and fixes syntax error
- Success Metric: Passes syntax check

**Task 2: Feature Addition**
- File: Add new function to existing module
- Expected: Agent implements function with tests
- Success Metric: Tests pass, no regressions

**Task 3: Refactoring**
- File: Rename function and update references
- Expected: Agent refactors systematically
- Success Metric: All references updated, tests pass

**Task 4: Documentation**
- File: Add docstrings to undocumented code
- Expected: Agent adds comprehensive docstrings
- Success Metric: Documentation complete, format correct

**Task 5: Multi-file Change**
- Files: Update API contract across multiple files
- Expected: Agent makes consistent changes
- Success Metric: All files updated, integration tests pass

### 5.2 Success Metrics

**Quantitative**:
- Task completion rate ≥ current baseline
- Average tool calls per task ≤ current baseline
- Token usage per task ≤ current baseline + 10%
- Error retry rate ≤ current baseline

**Qualitative**:
- Improved reasoning transparency
- Better error recovery
- More systematic problem-solving
- Clearer user communication

### 5.3 Comparison Framework

**Control**: Current OpenHands prompts  
**Treatment**: SWE-agent inspired prompts

**Test Setup**:
```python
def run_comparative_test(task: Task, prompt_version: str):
    results = {
        'task_id': task.id,
        'prompt_version': prompt_version,
        'completion_time': 0,
        'tool_calls': 0,
        'tokens_used': 0,
        'success': False,
        'error_count': 0,
    }
    # Run test and collect metrics
    return results
```

---

## 6. Risk Assessment & Mitigation

### 6.1 Technical Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Breaking existing agents | Medium | High | Phased rollout, backward compatibility |
| Increased token usage | Medium | Medium | Token optimization, template compression |
| State extraction overhead | Low | Low | Efficient implementation, caching |
| Version management complexity | Medium | Medium | Clear documentation, simple configs |

### 6.2 Mitigation Strategies

**Backward Compatibility**:
- Maintain existing prompt system in parallel
- Use feature flags for new prompt features
- Gradual migration agent by agent

**Token Optimization**:
- Compress verbose instructions
- Use dynamic template selection
- Implement observation truncation

**Testing Safety**:
- Extensive unit tests for PromptManager
- Integration tests for each agent type
- Canary deployment on subset of tasks

---

## 7. Implementation Timeline

### Week 1-2: Phase 2A - Templates Enhancement
- [ ] Design error template system
- [ ] Implement state tracking mechanism
- [ ] Create demonstration template structure
- [ ] Test with AAIW-8 simple syntax error task

### Week 3: Phase 2B - Versioning
- [ ] Design version config schema
- [ ] Implement version selection logic
- [ ] Create A/B testing framework
- [ ] Run comparative tests

### Week 4-6: Phase 2C - Modular Refactoring
- [ ] Separate system/instance templates
- [ ] Implement next-step template variations
- [ ] Add context-aware rendering
- [ ] Full SWE-bench evaluation

### Week 7: Validation & Documentation
- [ ] Run 5 required test tasks
- [ ] Collect performance metrics
- [ ] Document changes and usage
- [ ] Create migration guide

---

## 8. Recommendations

### Immediate Actions (This Sprint)
1. ✅ **Complete Phase 1 research** - DONE
2. 🔄 **Begin Phase 2A implementation** - Start with error templates
3. 🔄 **Set up test infrastructure** - Prepare AAIW-8 validation

### Short-term (Next Sprint)
1. Complete Phase 2A implementation
2. Validate with simple syntax error task
3. Measure baseline metrics for comparison
4. Begin Phase 2B design

### Medium-term (2-3 Sprints)
1. Roll out versioning system
2. Conduct A/B testing on diverse tasks
3. Begin Phase 2C refactoring
4. Collect user feedback

### Long-term (Future)
1. Optimize based on empirical data
2. Explore additional SWE-agent features
3. Contribute improvements back to community
4. Develop agent-specific optimizations

---

## 9. Open Questions

1. **Scope**: Should we implement all SWE-agent features, or focus on highest-impact improvements first?
   - **Recommendation**: Start with Phase 2A (high impact, low risk)

2. **Compatibility**: Do we maintain backward compatibility with existing agents, or create a new agent type?
   - **Recommendation**: Maintain compatibility, use feature flags

3. **Testing**: Should we create side-by-side comparison tests before full rollout?
   - **Recommendation**: Yes, use AAIW-8 as initial test, then expand

4. **Timeline**: Full implementation vs. incremental rollout?
   - **Recommendation**: Incremental rollout (2A → 2B → 2C)

---

## 10. References

### SWE-agent Resources
- Repository: https://github.com/SWE-agent/SWE-agent
- Documentation: https://swe-agent.com/
- Paper: "SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering" (arXiv 2405.15793)

### OpenHands Resources
- Prompt System: `/openhands/utils/prompt.py`
- CodeActAgent Prompts: `/openhands/agenthub/codeact_agent/prompts/`
- Agent Implementation: `/openhands/agenthub/`

---

## Appendix A: Example Templates

### A.1 SWE-agent Error Template Example

```jinja
{# error_syntax.j2 #}
Your bash command contained syntax errors and was NOT executed.

<SYNTAX_ERROR>
{{ bash_error_output }}
</SYNTAX_ERROR>

<GUIDANCE>
This error commonly occurs when:
1. Quotes are not properly closed
2. Pipes or redirects are malformed
3. Variables are not properly escaped

Please fix the syntax errors and try again. You can use `bash -n` to check syntax without executing.
</GUIDANCE>

<EXAMPLE>
# Incorrect:
echo "Hello World

# Correct:
echo "Hello World"
</EXAMPLE>
```

### A.2 State Tracking Example

```python
# After each action, extract state:
{
    "working_dir": "/workspace/project",
    "open_file": "/workspace/project/src/main.py",
    "last_command": "edit 10:20 < new_code.txt",
    "last_exit_code": 0,
    "modified_files": ["src/main.py"],
    "test_status": "passing"
}

# Use in next-step template:
Your last action was successful. You edited {{ open_file }}.
Current working directory: {{ working_dir }}

What would you like to do next?
```

---

**Document Version**: 1.0  
**Last Updated**: December 7, 2025  
**Author**: AI Development Team  
**Status**: Phase 1 Complete, Ready for Phase 2A
