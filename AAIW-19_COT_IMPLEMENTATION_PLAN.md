# AAIW-19: Chain-of-Thought Reasoning Implementation Plan

## 📋 Overview

**Jira Issue**: AAIW-19  
**Title**: Add Chain-of-Thought Reasoning  
**Status**: To Do  
**Assignee**: Mani C

### Description
Implement explicit Chain-of-Thought (CoT) prompting to improve the agent's reasoning capabilities for complex tasks. This enhancement will enable the agent to break down problems systematically and articulate intermediate reasoning steps.

### Acceptance Criteria
- ✅ CoT prompting template created
- ✅ Thought quality validation implemented
- ✅ Multi-step reasoning for complex tasks enabled
- ✅ Success rate improved by >= 10%

---

## 🎯 Strategic Goals

### 1. **Enhance Reasoning Transparency**
Enable the agent to explicitly articulate its thought process before taking actions, making debugging easier and improving reliability.

### 2. **Improve Complex Task Performance**
By breaking down problems into steps, the agent should handle multi-step tasks more effectively.

### 3. **Seamless Integration**
Build on existing infrastructure (PromptManager, template system, think tool) without disrupting current functionality.

### 4. **Measurable Impact**
Achieve >=10% improvement in task success rate through better reasoning.

---

## 🏗️ Architecture Overview

### Current State Analysis

**Existing Components**:
1. **PromptManager** (`openhands/utils/prompt.py`)
   - Template loading and rendering
   - Error templates, instance templates, demonstration templates
   - Context-aware prompting
   
2. **Think Tool** (`openhands/agenthub/codeact_agent/tools/think.py`)
   - Logs thoughts without executing code
   - Used for brainstorming and reasoning
   - Not structured for CoT

3. **FireAct Module** (`openhands/fireact/`)
   - Failure-driven exploration
   - Uses structured prompts for reflection
   - Good example of multi-step reasoning

4. **Template System** (`openhands/agenthub/codeact_agent/prompts/`)
   - Jinja2-based templates
   - Modular and extensible
   - Supports conditional rendering

### Proposed Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                   PromptManager (Enhanced)                       │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Existing Templates:                                      │  │
│  │  - system_prompt.j2                                       │  │
│  │  - instance_prompt.j2                                     │  │
│  │  - demonstration.j2                                       │  │
│  │  - next_step.j2                                          │  │
│  │  - error_*.j2                                            │  │
│  └──────────────────────────────────────────────────────────┘  │
│                            ↓                                     │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  NEW: CoT Templates (Phase 1)                            │  │
│  │  - cot_reasoning.j2 (main CoT prompt)                    │  │
│  │  - cot_structure.j2 (step-by-step format)                │  │
│  │  - cot_validation.j2 (thought quality check)             │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│               CoTReasoningModule (Phase 2)                       │
│  - should_use_cot(task_complexity) → bool                       │
│  - structure_reasoning(task, context) → CoTSteps                │
│  - validate_thought_quality(thought) → ValidationResult         │
│  - extract_conclusion(cot_chain) → Action                       │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│               Integration Points (Phase 3)                       │
│  - CodeActAgent: inject CoT before complex actions              │
│  - AgentController: CoT for stuck states & errors               │
│  - ReflectionModule: CoT for failure analysis                   │
│  - FireActModule: CoT for exploration strategy                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📝 Implementation Phases

### Phase 1: CoT Template System ⏳ 3-4 hours

#### Task 1.1: Create CoT Reasoning Template
**File**: `openhands/agenthub/codeact_agent/prompts/cot_reasoning.j2`

**Purpose**: Main template for prompting Chain-of-Thought reasoning

**Content Structure**:
```jinja2
<CHAIN_OF_THOUGHT_REASONING>

When approaching {{ task_type | default('complex tasks') }}, break down your reasoning into clear steps:

## Step 1: Understand the Problem
- What is the core objective?
- What are the constraints and requirements?
- What information do I have, and what do I need?

## Step 2: Plan Your Approach
- What are the key steps needed?
- What are potential challenges or edge cases?
- What tools/commands are available?

## Step 3: Reason Through Sub-Problems
- Break complex problems into smaller parts
- Consider dependencies between steps
- Identify potential failure points

## Step 4: Make a Decision
- What is the most reliable approach?
- What are alternative strategies if this fails?
- What will success look like?

{% if recent_failures %}
## Context: Recent Failures
You recently encountered:
{% for failure in recent_failures %}
- {{ failure.type }}: {{ failure.description }}
{% endfor %}

Apply lessons learned to avoid repeating mistakes.
{% endif %}

{% if complexity_indicators %}
## Complexity Indicators Detected:
{% for indicator in complexity_indicators %}
- {{ indicator }}
{% endfor %}

Use extra care and explicit reasoning for these challenges.
{% endif %}

**Format**: Use the `think` tool to log your reasoning explicitly:
```
<function=think>
<parameter=thought>
Step 1: Understanding the problem...
[Your reasoning here]

Step 2: Planning approach...
[Your reasoning here]

Step 3: Analyzing sub-problems...
[Your reasoning here]

Step 4: Decision...
[Your conclusion and next action]
</parameter>
</function>
```

</CHAIN_OF_THOUGHT_REASONING>
```

**Context Variables**:
- `task_type`: Type of task (e.g., "debugging", "file manipulation", "code generation")
- `recent_failures`: List of recent failures to learn from
- `complexity_indicators`: Detected signals of task complexity
- `step_number`: Current step in multi-step task
- `state`: Current agent state

---

#### Task 1.2: Create CoT Structure Template
**File**: `openhands/agenthub/codeact_agent/prompts/cot_structure.j2`

**Purpose**: Provide structure for multi-step reasoning chains

**Content Structure**:
```jinja2
<COT_STEP_STRUCTURE>

{% if step_number == 1 %}
## Initial Analysis
Before taking any action, think through:
1. What exactly needs to be done?
2. What information do I have?
3. What's my high-level strategy?
{% endif %}

{% if step_number > 1 %}
## Progress Check (Step {{ step_number }})
Reflect on:
1. What have I accomplished so far?
2. Did my last action succeed? Why or why not?
3. What's the next logical step?
4. Do I need to adjust my strategy?

{% if last_action_failed %}
**Previous Action Failed**: {{ failure_reason }}
- Why did it fail?
- What does this teach me about the problem?
- What alternative should I try?
{% endif %}
{% endif %}

{% if complexity_high %}
## Complexity Warning
This task has high complexity. Consider:
- Breaking it into smaller sub-tasks
- Validating intermediate results
- Having fallback strategies ready
{% endif %}

</COT_STEP_STRUCTURE>
```

**Context Variables**:
- `step_number`: Current step number
- `last_action_failed`: Boolean indicating failure
- `failure_reason`: Why the last action failed
- `complexity_high`: Boolean for high-complexity tasks
- `progress_summary`: What's been done so far

---

#### Task 1.3: Create CoT Validation Template
**File**: `openhands/agenthub/codeact_agent/prompts/cot_validation.j2`

**Purpose**: Guide the agent to validate its own reasoning quality

**Content Structure**:
```jinja2
<COT_VALIDATION>

Before executing your planned action, validate your reasoning:

## Quality Checks:
1. **Completeness**: Have I considered all relevant aspects?
   - Required: {% for req in required_considerations %}{{ req }}{% if not loop.last %}, {% endif %}{% endfor %}

2. **Logic**: Does my reasoning make sense?
   - Are my conclusions supported by evidence?
   - Have I made unsupported assumptions?

3. **Risk Assessment**: What could go wrong?
   - Potential failure points: ___
   - Mitigation strategies: ___

4. **Alternatives**: Have I considered other approaches?
   - Primary approach: {{ primary_approach }}
   - Backup approach if primary fails: ___

{% if validation_failed_before %}
**Warning**: Previous reasoning led to failures. Double-check:
{% for check in validation_checkpoints %}
- {{ check }}
{% endfor %}
{% endif %}

If any validation fails, revise your reasoning before proceeding.

</COT_VALIDATION>
```

**Context Variables**:
- `required_considerations`: List of things to check
- `primary_approach`: The main planned approach
- `validation_failed_before`: Boolean
- `validation_checkpoints`: Specific checks to perform

---

#### Task 1.4: Update PromptManager to Load CoT Templates
**File**: `openhands/utils/prompt.py`

**Changes**:
```python
class PromptManager:
    def __init__(self, ...):
        # Existing initialization...
        
        # Load CoT templates for chain-of-thought reasoning
        self.cot_reasoning_template: Template | None = None
        self.cot_structure_template: Template | None = None
        self.cot_validation_template: Template | None = None
        
        try:
            self.cot_reasoning_template = self._load_template('cot_reasoning.j2')
        except FileNotFoundError:
            # CoT reasoning template is optional
            pass
        
        try:
            self.cot_structure_template = self._load_template('cot_structure.j2')
        except FileNotFoundError:
            # CoT structure template is optional
            pass
        
        try:
            self.cot_validation_template = self._load_template('cot_validation.j2')
        except FileNotFoundError:
            # CoT validation template is optional
            pass
    
    def get_cot_reasoning_message(self, **context) -> str:
        """Render Chain-of-Thought reasoning prompt.
        
        Args:
            **context: Context variables including:
                - task_type: Type of task
                - recent_failures: Recent failures to learn from
                - complexity_indicators: Detected complexity signals
                - step_number: Current step in multi-step task
        
        Returns:
            Rendered CoT reasoning prompt or empty string.
        """
        if self.cot_reasoning_template is None:
            return ''
        return self.cot_reasoning_template.render(**context).strip()
    
    def get_cot_structure_message(self, **context) -> str:
        """Render CoT step structure prompt.
        
        Args:
            **context: Context variables including:
                - step_number: Current step number
                - last_action_failed: Boolean
                - failure_reason: Reason for failure
                - complexity_high: Boolean
        
        Returns:
            Rendered CoT structure prompt or empty string.
        """
        if self.cot_structure_template is None:
            return ''
        return self.cot_structure_template.render(**context).strip()
    
    def get_cot_validation_message(self, **context) -> str:
        """Render CoT validation prompt.
        
        Args:
            **context: Context variables including:
                - required_considerations: List of requirements
                - primary_approach: Main approach planned
                - validation_failed_before: Boolean
        
        Returns:
            Rendered CoT validation prompt or empty string.
        """
        if self.cot_validation_template is None:
            return ''
        return self.cot_validation_template.render(**context).strip()
    
    def has_cot_templates(self) -> bool:
        """Check if CoT templates are available.
        
        Returns:
            True if at least one CoT template is loaded.
        """
        return any([
            self.cot_reasoning_template is not None,
            self.cot_structure_template is not None,
            self.cot_validation_template is not None,
        ])
```

**Test Coverage**: Add unit tests in `tests/unit/utils/test_prompt_manager.py`

---

### Phase 2: CoT Reasoning Module ⏳ 4-5 hours

#### Task 2.1: Create CoT Reasoning Module
**File**: `openhands/cot/cot_reasoning.py`

**Purpose**: Core logic for determining when and how to use CoT

**Components**:
```python
"""Chain-of-Thought reasoning module for OpenHands."""

from dataclasses import dataclass
from enum import Enum
from typing import Any

from openhands.core.logger import openhands_logger as logger


class TaskComplexity(Enum):
    """Task complexity levels."""
    LOW = "low"           # Simple, single-step tasks
    MEDIUM = "medium"     # Multi-step but straightforward
    HIGH = "high"         # Complex, requires careful reasoning
    VERY_HIGH = "very_high"  # Highly complex, needs extensive CoT


@dataclass
class ComplexityIndicators:
    """Signals that indicate task complexity."""
    multi_step_required: bool = False
    requires_file_search: bool = False
    recent_failures: int = 0
    nested_conditions: bool = False
    external_dependencies: bool = False
    unclear_requirements: bool = False
    
    def to_list(self) -> list[str]:
        """Convert to human-readable list."""
        indicators = []
        if self.multi_step_required:
            indicators.append("Multi-step task requiring coordination")
        if self.requires_file_search:
            indicators.append("Needs to search/analyze multiple files")
        if self.recent_failures > 0:
            indicators.append(f"Recent failures ({self.recent_failures}) suggest difficulty")
        if self.nested_conditions:
            indicators.append("Complex conditional logic required")
        if self.external_dependencies:
            indicators.append("Depends on external systems or unclear state")
        if self.unclear_requirements:
            indicators.append("Requirements are ambiguous or incomplete")
        return indicators


@dataclass
class CoTStep:
    """A single step in a chain of thought."""
    step_number: int
    reasoning: str
    conclusion: str
    confidence: float  # 0.0-1.0


@dataclass
class ValidationResult:
    """Result of thought quality validation."""
    is_valid: bool
    issues: list[str]
    suggestions: list[str]
    confidence_score: float


class CoTReasoningModule:
    """
    Module for Chain-of-Thought reasoning.
    Determines when to use CoT and helps structure reasoning.
    """
    
    def __init__(
        self,
        complexity_threshold: TaskComplexity = TaskComplexity.MEDIUM,
        require_validation: bool = True,
    ):
        """
        Initialize CoT reasoning module.
        
        Args:
            complexity_threshold: Minimum complexity to trigger CoT
            require_validation: Whether to validate thought quality
        """
        self.complexity_threshold = complexity_threshold
        self.require_validation = require_validation
    
    def assess_complexity(
        self,
        task_description: str,
        recent_failures: int = 0,
        state: Any = None,
    ) -> tuple[TaskComplexity, ComplexityIndicators]:
        """
        Assess task complexity to determine if CoT is needed.
        
        Args:
            task_description: Description of the task
            recent_failures: Number of recent failed attempts
            state: Current agent state
        
        Returns:
            Tuple of (complexity level, indicators)
        """
        indicators = ComplexityIndicators(recent_failures=recent_failures)
        
        # Analyze task description
        task_lower = task_description.lower()
        
        # Check for multi-step indicators
        multi_step_keywords = ['then', 'after', 'first', 'next', 'finally', 'multiple', 'several']
        if any(keyword in task_lower for keyword in multi_step_keywords):
            indicators.multi_step_required = True
        
        # Check for file search requirements
        search_keywords = ['find', 'search', 'locate', 'look for', 'identify']
        if any(keyword in task_lower for keyword in search_keywords):
            indicators.requires_file_search = True
        
        # Check for conditional logic
        conditional_keywords = ['if', 'depending', 'based on', 'when', 'unless']
        if any(keyword in task_lower for keyword in conditional_keywords):
            indicators.nested_conditions = True
        
        # Check for external dependencies
        external_keywords = ['api', 'server', 'database', 'network', 'remote']
        if any(keyword in task_lower for keyword in external_keywords):
            indicators.external_dependencies = True
        
        # Check for unclear requirements
        unclear_keywords = ['might', 'maybe', 'possibly', 'not sure', 'unclear']
        if any(keyword in task_lower for keyword in unclear_keywords):
            indicators.unclear_requirements = True
        
        # Calculate complexity level
        complexity_score = 0
        if indicators.multi_step_required:
            complexity_score += 1
        if indicators.requires_file_search:
            complexity_score += 1
        if indicators.recent_failures > 0:
            complexity_score += min(indicators.recent_failures, 2)
        if indicators.nested_conditions:
            complexity_score += 1
        if indicators.external_dependencies:
            complexity_score += 1
        if indicators.unclear_requirements:
            complexity_score += 2
        
        # Map score to complexity level
        if complexity_score <= 1:
            complexity = TaskComplexity.LOW
        elif complexity_score <= 3:
            complexity = TaskComplexity.MEDIUM
        elif complexity_score <= 5:
            complexity = TaskComplexity.HIGH
        else:
            complexity = TaskComplexity.VERY_HIGH
        
        logger.info(
            f"Task complexity assessed: {complexity.value} "
            f"(score: {complexity_score}, indicators: {len(indicators.to_list())})"
        )
        
        return complexity, indicators
    
    def should_use_cot(
        self,
        task_description: str,
        recent_failures: int = 0,
        state: Any = None,
        force: bool = False,
    ) -> tuple[bool, ComplexityIndicators]:
        """
        Determine if Chain-of-Thought reasoning should be used.
        
        Args:
            task_description: Task to evaluate
            recent_failures: Number of recent failures
            state: Current agent state
            force: Force CoT regardless of complexity
        
        Returns:
            Tuple of (should_use_cot, indicators)
        """
        if force:
            # Always use CoT when forced
            _, indicators = self.assess_complexity(task_description, recent_failures, state)
            return True, indicators
        
        complexity, indicators = self.assess_complexity(
            task_description, recent_failures, state
        )
        
        # Use CoT if complexity meets or exceeds threshold
        should_use = complexity.value >= self.complexity_threshold.value
        
        # Always use CoT after multiple failures
        if recent_failures >= 2:
            should_use = True
        
        return should_use, indicators
    
    def validate_thought_quality(
        self,
        thought: str,
        required_elements: list[str] | None = None,
    ) -> ValidationResult:
        """
        Validate the quality of a chain-of-thought reasoning.
        
        Args:
            thought: The thought text to validate
            required_elements: Elements that should be present
        
        Returns:
            ValidationResult with validation details
        """
        issues = []
        suggestions = []
        
        # Check minimum length
        if len(thought.strip()) < 50:
            issues.append("Thought is too brief for meaningful reasoning")
            suggestions.append("Provide more detailed reasoning (at least 50 characters)")
        
        # Check for structure
        if not any(marker in thought.lower() for marker in ['step', 'first', 'then', 'next', 'because']):
            issues.append("Thought lacks clear structure or logical flow")
            suggestions.append("Break down reasoning into clear steps")
        
        # Check for required elements
        if required_elements:
            for element in required_elements:
                if element.lower() not in thought.lower():
                    issues.append(f"Missing required consideration: {element}")
                    suggestions.append(f"Address: {element}")
        
        # Check for decision/conclusion
        if not any(word in thought.lower() for word in ['therefore', 'conclusion', 'decision', 'will', 'should']):
            issues.append("No clear conclusion or decision stated")
            suggestions.append("End with a clear decision or next action")
        
        # Calculate confidence score
        confidence_score = 1.0
        confidence_score -= len(issues) * 0.2
        confidence_score = max(0.0, min(1.0, confidence_score))
        
        is_valid = len(issues) == 0 or confidence_score >= 0.6
        
        return ValidationResult(
            is_valid=is_valid,
            issues=issues,
            suggestions=suggestions,
            confidence_score=confidence_score,
        )
    
    def extract_reasoning_steps(self, thought: str) -> list[CoTStep]:
        """
        Extract structured steps from a chain-of-thought.
        
        Args:
            thought: The thought text
        
        Returns:
            List of CoTStep objects
        """
        # Simple extraction - can be enhanced with LLM parsing
        steps = []
        lines = thought.split('\n')
        
        current_step = 1
        current_reasoning = []
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Detect step markers
            if any(marker in line.lower() for marker in ['step', 'first', 'second', 'third', 'next', 'then', 'finally']):
                if current_reasoning:
                    # Save previous step
                    steps.append(CoTStep(
                        step_number=current_step,
                        reasoning=' '.join(current_reasoning),
                        conclusion='',
                        confidence=0.8,
                    ))
                    current_step += 1
                    current_reasoning = []
                
                current_reasoning.append(line)
            else:
                current_reasoning.append(line)
        
        # Add final step
        if current_reasoning:
            steps.append(CoTStep(
                step_number=current_step,
                reasoning=' '.join(current_reasoning),
                conclusion='',
                confidence=0.8,
            ))
        
        return steps if steps else [CoTStep(
            step_number=1,
            reasoning=thought,
            conclusion='',
            confidence=0.7,
        )]
```

**Test File**: `tests/unit/cot/test_cot_reasoning.py`

---

#### Task 2.2: Create CoT Tests
**File**: `tests/unit/cot/test_cot_reasoning.py`

**Test Coverage**:
```python
"""Tests for Chain-of-Thought reasoning module."""

import pytest

from openhands.cot.cot_reasoning import (
    CoTReasoningModule,
    ComplexityIndicators,
    TaskComplexity,
    ValidationResult,
)


def test_assess_complexity_simple_task():
    """Test complexity assessment for simple tasks."""
    cot = CoTReasoningModule()
    
    task = "Print hello world"
    complexity, indicators = cot.assess_complexity(task)
    
    assert complexity == TaskComplexity.LOW
    assert len(indicators.to_list()) == 0


def test_assess_complexity_multi_step():
    """Test complexity assessment for multi-step tasks."""
    cot = CoTReasoningModule()
    
    task = "First search for the file, then edit it, and finally run tests"
    complexity, indicators = cot.assess_complexity(task)
    
    assert complexity in [TaskComplexity.MEDIUM, TaskComplexity.HIGH]
    assert indicators.multi_step_required
    assert indicators.requires_file_search


def test_assess_complexity_with_failures():
    """Test complexity increases with failures."""
    cot = CoTReasoningModule()
    
    task = "Edit the config file"
    
    complexity1, _ = cot.assess_complexity(task, recent_failures=0)
    complexity2, _ = cot.assess_complexity(task, recent_failures=3)
    
    assert complexity2.value > complexity1.value


def test_should_use_cot_low_complexity():
    """Test CoT not triggered for low complexity."""
    cot = CoTReasoningModule(complexity_threshold=TaskComplexity.MEDIUM)
    
    should_use, _ = cot.should_use_cot("Print hello")
    
    assert not should_use


def test_should_use_cot_high_complexity():
    """Test CoT triggered for high complexity."""
    cot = CoTReasoningModule(complexity_threshold=TaskComplexity.MEDIUM)
    
    should_use, _ = cot.should_use_cot(
        "First find all Python files, then analyze imports, identify circular dependencies, and suggest fixes"
    )
    
    assert should_use


def test_should_use_cot_after_failures():
    """Test CoT forced after multiple failures."""
    cot = CoTReasoningModule(complexity_threshold=TaskComplexity.HIGH)
    
    # Low complexity task but multiple failures
    should_use, _ = cot.should_use_cot("Edit file.txt", recent_failures=3)
    
    assert should_use


def test_should_use_cot_forced():
    """Test CoT when forced."""
    cot = CoTReasoningModule(complexity_threshold=TaskComplexity.VERY_HIGH)
    
    should_use, _ = cot.should_use_cot("Simple task", force=True)
    
    assert should_use


def test_validate_thought_quality_good():
    """Test validation of good quality thought."""
    cot = CoTReasoningModule()
    
    thought = """
    Step 1: First, I need to understand what files exist in the directory.
    I'll use ls to list files.
    
    Step 2: Then I'll search for the specific configuration file.
    
    Step 3: Once found, I'll edit it with the required changes.
    
    Therefore, I should execute: ls -la
    """
    
    result = cot.validate_thought_quality(thought)
    
    assert result.is_valid
    assert result.confidence_score >= 0.8
    assert len(result.issues) == 0


def test_validate_thought_quality_poor():
    """Test validation of poor quality thought."""
    cot = CoTReasoningModule()
    
    thought = "I'll do it"
    
    result = cot.validate_thought_quality(thought)
    
    assert not result.is_valid
    assert result.confidence_score < 0.6
    assert len(result.issues) > 0


def test_validate_thought_missing_required_elements():
    """Test validation with missing required elements."""
    cot = CoTReasoningModule()
    
    thought = "I'll search for files and edit them"
    required = ["backup strategy", "validation plan"]
    
    result = cot.validate_thought_quality(thought, required_elements=required)
    
    assert not result.is_valid
    assert len(result.issues) >= 2  # Missing both required elements


def test_extract_reasoning_steps():
    """Test extraction of reasoning steps from thought."""
    cot = CoTReasoningModule()
    
    thought = """
    Step 1: Analyze the problem - need to fix syntax error
    Step 2: Locate the file causing the error
    Step 3: Fix the error by adding missing quote
    """
    
    steps = cot.extract_reasoning_steps(thought)
    
    assert len(steps) >= 3
    assert all(step.step_number > 0 for step in steps)


def test_complexity_indicators_to_list():
    """Test conversion of complexity indicators to list."""
    indicators = ComplexityIndicators(
        multi_step_required=True,
        recent_failures=2,
        unclear_requirements=True,
    )
    
    indicator_list = indicators.to_list()
    
    assert len(indicator_list) == 3
    assert any('multi-step' in ind.lower() for ind in indicator_list)
```

**Run Tests**: `pytest tests/unit/cot/test_cot_reasoning.py -v`

---

### Phase 3: Agent Integration ⏳ 5-6 hours

#### Task 3.1: Integrate CoT with CodeActAgent
**File**: `openhands/agenthub/codeact_agent/codeact_agent.py`

**Integration Points**:
1. **On Task Start**: Assess complexity and inject CoT prompt if needed
2. **After Failures**: Force CoT for retry attempts
3. **Before Complex Actions**: Prompt for explicit reasoning

**Changes**:
```python
from openhands.cot.cot_reasoning import CoTReasoningModule, TaskComplexity

class CodeActAgent:
    def __init__(self, ...):
        # Existing initialization...
        
        # Initialize CoT reasoning module
        self.cot_module = CoTReasoningModule(
            complexity_threshold=TaskComplexity.MEDIUM,
            require_validation=True,
        )
    
    def step(self, state: State) -> Action:
        """Execute one step with optional CoT reasoning."""
        
        # Check if we should use CoT
        task_desc = self._extract_task_description(state)
        recent_failures = self._count_recent_failures(state)
        
        should_use_cot, indicators = self.cot_module.should_use_cot(
            task_description=task_desc,
            recent_failures=recent_failures,
            state=state,
        )
        
        # Inject CoT prompt if needed
        if should_use_cot and self.prompt_manager.has_cot_templates():
            cot_message = self._build_cot_message(
                task_desc, indicators, recent_failures, state
            )
            # Add to message history before next action
            messages.append(Message(role='system', content=[TextContent(text=cot_message)]))
        
        # Continue with normal step execution...
        return super().step(state)
    
    def _build_cot_message(
        self,
        task_desc: str,
        indicators: ComplexityIndicators,
        recent_failures: int,
        state: State,
    ) -> str:
        """Build comprehensive CoT message."""
        
        # Get CoT reasoning template
        cot_reasoning = self.prompt_manager.get_cot_reasoning_message(
            task_type=self._determine_task_type(task_desc),
            recent_failures=self._get_failure_details(state),
            complexity_indicators=indicators.to_list(),
        )
        
        # Get CoT structure template
        step_number = len([h for h in state.history if h.source == 'agent'])
        last_failed = self._last_action_failed(state)
        
        cot_structure = self.prompt_manager.get_cot_structure_message(
            step_number=step_number,
            last_action_failed=last_failed,
            failure_reason=self._get_last_failure_reason(state) if last_failed else None,
            complexity_high=(len(indicators.to_list()) > 3),
        )
        
        # Combine messages
        return f"{cot_reasoning}\n\n{cot_structure}"
```

---

#### Task 3.2: Integrate CoT with AgentController
**File**: `openhands/controller/agent_controller.py`

**Integration Points**:
1. **Stuck State Handling**: Use CoT to reason through being stuck
2. **Exception Handling**: CoT for analyzing unexpected errors
3. **State Transitions**: CoT when transitioning to recovery mode

**Changes**:
```python
from openhands.cot.cot_reasoning import CoTReasoningModule, TaskComplexity

class AgentController:
    def __init__(self, ...):
        # Existing initialization...
        
        # Initialize CoT module
        self.cot_module = CoTReasoningModule(
            complexity_threshold=TaskComplexity.MEDIUM
        )
    
    async def _handle_stuck_state(self, state: State) -> None:
        """Handle stuck state with CoT reasoning."""
        
        # Force CoT reasoning for stuck states
        task_desc = state.get_current_task_description()
        
        # Build CoT message for stuck state
        cot_message = self.agent.prompt_manager.get_cot_reasoning_message(
            task_type="stuck_state_recovery",
            recent_failures=self._get_recent_failures(state),
            complexity_indicators=["Agent is stuck", "Multiple failed attempts"],
        )
        
        # Add validation prompt
        cot_validation = self.agent.prompt_manager.get_cot_validation_message(
            required_considerations=[
                "Why are we stuck?",
                "What have we tried?",
                "What alternatives exist?",
                "Should we ask for help?",
            ],
            primary_approach="Current approach",
            validation_failed_before=True,
        )
        
        # Inject into next iteration
        state.extra_data['cot_stuck_reasoning'] = f"{cot_message}\n\n{cot_validation}"
```

---

#### Task 3.3: Integrate CoT with FireActModule
**File**: `openhands/fireact/fireact_module.py`

**Purpose**: Use CoT for exploration strategy reasoning

**Changes**:
```python
from openhands.cot.cot_reasoning import CoTReasoningModule

class FireActModule:
    def __init__(self, ...):
        # Existing initialization...
        
        self.cot_module = CoTReasoningModule(
            complexity_threshold=TaskComplexity.HIGH
        )
    
    async def handle_failure(self, ...) -> dict[str, Any]:
        """Handle failure with CoT-enhanced exploration."""
        
        # Use CoT to reason about exploration strategy
        should_use_cot, indicators = self.cot_module.should_use_cot(
            task_description=task_description,
            recent_failures=len(self.exploration_memory.current_path),
            force=True,  # Always use CoT in exploration
        )
        
        if should_use_cot:
            # Build CoT message for exploration
            cot_message = self._build_exploration_cot(
                failure, task_description, indicators
            )
            # Use in LLM call for generating exploration candidates
            ...
```

---

### Phase 4: Prompt Template Updates ⏳ 2-3 hours

#### Task 4.1: Update System Prompt to Include CoT
**File**: `openhands/agenthub/codeact_agent/prompts/system_prompt.j2`

**Add CoT Section**:
```jinja2
{% include "system_prompt.j2" %}

<CHAIN_OF_THOUGHT_REASONING>
For complex tasks or after failures, use explicit chain-of-thought reasoning:

1. **Use the think tool** to articulate your reasoning before acting
2. **Break down problems** into clear, logical steps
3. **Consider alternatives** and potential failure points
4. **Validate your reasoning** before executing

Example:
```
<function=think>
<parameter=thought>
Step 1: Understanding the problem
I need to fix a syntax error in main.py. The error message indicates an unclosed string.

Step 2: Planning approach
I'll:
- Open the file to see the context
- Locate line 42 where the error occurred
- Identify the unclosed quote
- Fix it by adding the closing quote

Step 3: Risk assessment
Potential issues:
- File might have multiple syntax errors
- Quote might be part of multiline string
Mitigation: Test after fix to verify

Step 4: Decision
I'll execute: open main.py to examine the code first
</parameter>
</function>
```

This explicit reasoning improves accuracy and makes debugging easier.
</CHAIN_OF_THOUGHT_REASONING>
```

---

#### Task 4.2: Update Next-Step Template with CoT Prompts
**File**: `openhands/agenthub/codeact_agent/prompts/next_step.j2`

**Add Conditional CoT Prompting**:
```jinja2
{% if cot_required %}
⚠️ **Chain-of-Thought Reasoning Required**

This step requires careful reasoning. Before taking action, use the `think` tool to:
- Analyze what you've learned so far
- Consider why previous approaches failed (if applicable)
- Plan your next action with clear justification
- Identify potential risks

{% endif %}

{% if last_action_failed and not thought_provided %}
⚠️ **Previous Action Failed**

Before retrying, use explicit reasoning:
1. Why did the last action fail?
2. What does this tell us about the problem?
3. What alternative should we try?
4. How is this different from what we tried before?

Use the `think` tool to work through these questions.
{% endif %}
```

---

### Phase 5: Validation and Metrics ⏳ 3-4 hours

#### Task 5.1: Create CoT Validation Tests
**File**: `tests/integration/cot/test_cot_integration.py`

**Integration Tests**:
```python
"""Integration tests for Chain-of-Thought reasoning."""

import pytest

from openhands.controller.agent_controller import AgentController
from openhands.core.config import LLMConfig


@pytest.mark.asyncio
async def test_cot_triggers_on_complex_task():
    """Test that CoT is triggered for complex tasks."""
    # Setup
    config = LLMConfig(model="gpt-4")
    controller = AgentController(...)
    
    task = "Find all Python files with import errors, analyze each one, and create a comprehensive fix plan"
    
    # Execute
    result = await controller.start_task(task)
    
    # Verify CoT was used
    thoughts = [msg for msg in result.messages if 'think' in str(msg)]
    assert len(thoughts) > 0, "CoT should be triggered for complex tasks"


@pytest.mark.asyncio
async def test_cot_forced_after_failures():
    """Test that CoT is forced after multiple failures."""
    # Simulate failures
    # ...
    
    # Verify CoT is now forced
    # ...


@pytest.mark.asyncio
async def test_cot_improves_success_rate():
    """Test that CoT improves success rate by >=10%."""
    # Run same tasks with and without CoT
    # ...
    
    # Measure success rates
    baseline_success = run_tasks_without_cot()
    cot_success = run_tasks_with_cot()
    
    improvement = (cot_success - baseline_success) / baseline_success
    assert improvement >= 0.10, f"CoT should improve success by >=10%, got {improvement:.1%}"
```

---

#### Task 5.2: Create Metrics Collection
**File**: `openhands/cot/metrics.py`

**Purpose**: Track CoT usage and effectiveness

```python
"""Metrics collection for Chain-of-Thought reasoning."""

from dataclasses import dataclass, field
from typing import List


@dataclass
class CoTMetrics:
    """Metrics for Chain-of-Thought reasoning usage."""
    
    total_tasks: int = 0
    cot_triggered: int = 0
    cot_forced_by_failures: int = 0
    
    tasks_succeeded_with_cot: int = 0
    tasks_failed_with_cot: int = 0
    
    tasks_succeeded_without_cot: int = 0
    tasks_failed_without_cot: int = 0
    
    avg_thought_length: float = 0.0
    validation_failures: int = 0
    
    complexity_distribution: dict[str, int] = field(default_factory=dict)
    
    def cot_success_rate(self) -> float:
        """Calculate success rate with CoT."""
        total = self.tasks_succeeded_with_cot + self.tasks_failed_with_cot
        if total == 0:
            return 0.0
        return self.tasks_succeeded_with_cot / total
    
    def baseline_success_rate(self) -> float:
        """Calculate success rate without CoT."""
        total = self.tasks_succeeded_without_cot + self.tasks_failed_without_cot
        if total == 0:
            return 0.0
        return self.tasks_succeeded_without_cot / total
    
    def improvement_percentage(self) -> float:
        """Calculate improvement percentage."""
        baseline = self.baseline_success_rate()
        if baseline == 0:
            return 0.0
        
        cot_rate = self.cot_success_rate()
        return ((cot_rate - baseline) / baseline) * 100
    
    def to_dict(self) -> dict:
        """Export metrics as dictionary."""
        return {
            'total_tasks': self.total_tasks,
            'cot_triggered': self.cot_triggered,
            'cot_forced_by_failures': self.cot_forced_by_failures,
            'cot_success_rate': f"{self.cot_success_rate():.1%}",
            'baseline_success_rate': f"{self.baseline_success_rate():.1%}",
            'improvement': f"{self.improvement_percentage():.1f}%",
            'validation_failures': self.validation_failures,
            'avg_thought_length': f"{self.avg_thought_length:.0f} chars",
        }


class CoTMetricsCollector:
    """Collects and aggregates CoT metrics."""
    
    def __init__(self):
        self.metrics = CoTMetrics()
        self.thought_lengths: List[int] = []
    
    def record_task(
        self,
        used_cot: bool,
        succeeded: bool,
        complexity: str,
        thought_length: int = 0,
        forced_by_failures: bool = False,
    ):
        """Record a task execution."""
        self.metrics.total_tasks += 1
        
        if used_cot:
            self.metrics.cot_triggered += 1
            if forced_by_failures:
                self.metrics.cot_forced_by_failures += 1
            
            if succeeded:
                self.metrics.tasks_succeeded_with_cot += 1
            else:
                self.metrics.tasks_failed_with_cot += 1
            
            if thought_length > 0:
                self.thought_lengths.append(thought_length)
                self.metrics.avg_thought_length = sum(self.thought_lengths) / len(self.thought_lengths)
        else:
            if succeeded:
                self.metrics.tasks_succeeded_without_cot += 1
            else:
                self.metrics.tasks_failed_without_cot += 1
        
        # Track complexity distribution
        self.metrics.complexity_distribution[complexity] = \
            self.metrics.complexity_distribution.get(complexity, 0) + 1
    
    def record_validation_failure(self):
        """Record a thought validation failure."""
        self.metrics.validation_failures += 1
    
    def get_metrics(self) -> CoTMetrics:
        """Get current metrics."""
        return self.metrics
    
    def print_summary(self):
        """Print metrics summary."""
        print("\n" + "="*60)
        print("Chain-of-Thought Reasoning Metrics")
        print("="*60)
        for key, value in self.metrics.to_dict().items():
            print(f"{key:30}: {value}")
        print("="*60 + "\n")
```

---

### Phase 6: Documentation and Examples ⏳ 2 hours

#### Task 6.1: Create Quick Start Guide
**File**: `AAIW-19_COT_QUICK_START.md`

**Content**:
```markdown
# AAIW-19: Chain-of-Thought Reasoning - Quick Start Guide

## Overview

Chain-of-Thought (CoT) reasoning enables OpenHands to explicitly articulate its reasoning process before taking actions, especially for complex tasks.

## When is CoT Triggered?

CoT is automatically triggered when:
1. **Task complexity** is assessed as MEDIUM or higher
2. **Multiple failures** (>=2) occur on a task
3. **Manually forced** via configuration

## Using CoT

### Automatic Triggering

CoT is transparent - it activates automatically:

```python
from openhands.controller.agent_controller import AgentController

controller = AgentController(...)

# Complex task automatically triggers CoT
task = "Find all circular imports in the codebase and suggest fixes"
result = await controller.start_task(task)
```

### Manual Forcing

Force CoT for specific tasks:

```python
from openhands.cot.cot_reasoning import CoTReasoningModule, TaskComplexity

cot_module = CoTReasoningModule(
    complexity_threshold=TaskComplexity.LOW,  # Trigger more often
    require_validation=True,
)

should_use, indicators = cot_module.should_use_cot(
    task_description="Your task",
    force=True,  # Always use CoT
)
```

## Example: CoT in Action

### Without CoT:
```
> Task: Fix the syntax error in main.py
[Agent tries to edit file immediately, makes mistake]
[Error occurs]
[Agent retries same approach]
```

### With CoT:
```
> Task: Fix the syntax error in main.py

[Agent uses think tool]
Step 1: Understanding the error
- Error message says "unclosed string" on line 42
- This means missing quote mark

Step 2: Planning approach
- First, open main.py to see context
- Locate line 42
- Check if it's a simple quote or multiline string
- Add appropriate closing quote

Step 3: Risk assessment
- Might be multiple errors
- Need to test after fix

Step 4: Decision
Will execute: open main.py

[Agent opens file, examines context, makes correct fix]
[Success]
```

## Configuration

### Complexity Threshold

```python
from openhands.cot.cot_reasoning import TaskComplexity

# Only for very complex tasks
cot = CoTReasoningModule(complexity_threshold=TaskComplexity.HIGH)

# For most tasks
cot = CoTReasoningModule(complexity_threshold=TaskComplexity.MEDIUM)

# For all tasks
cot = CoTReasoningModule(complexity_threshold=TaskComplexity.LOW)
```

### Validation

```python
# Require thought quality validation
cot = CoTReasoningModule(require_validation=True)

# Skip validation (faster but less reliable)
cot = CoTReasoningModule(require_validation=False)
```

## Metrics

Check CoT effectiveness:

```python
from openhands.cot.metrics import CoTMetricsCollector

collector = CoTMetricsCollector()

# ... run tasks ...

collector.print_summary()
```

Output:
```
============================================================
Chain-of-Thought Reasoning Metrics
============================================================
total_tasks                   : 50
cot_triggered                 : 30
cot_forced_by_failures        : 5
cot_success_rate              : 86.7%
baseline_success_rate         : 75.0%
improvement                   : 15.6%
validation_failures           : 2
avg_thought_length            : 342 chars
============================================================
```

## Best Practices

1. **Let CoT trigger automatically** - don't force unless needed
2. **Monitor metrics** - ensure improvement >= 10%
3. **Review failed thoughts** - improve validation if needed
4. **Tune complexity threshold** - based on your use case

## Troubleshooting

### CoT Not Triggering

Check:
- Complexity threshold setting
- Task description clarity
- Recent failure count

### Poor Quality Thoughts

Check:
- Enable `require_validation=True`
- Review validation results
- Adjust required_elements

### No Performance Improvement

Check:
- Baseline success rate
- Task complexity distribution
- Thought validation failures
```

---

#### Task 6.2: Update Main README
**File**: `README.md`

Add section:
```markdown
## Chain-of-Thought Reasoning (AAIW-19)

OpenHands now includes explicit Chain-of-Thought reasoning for complex tasks. The agent automatically:

- Assesses task complexity
- Breaks down problems into steps
- Validates reasoning quality
- Improves success rate by 10%+

See [AAIW-19_COT_QUICK_START.md](AAIW-19_COT_QUICK_START.md) for details.
```

---

## 📊 Testing Strategy

### Unit Tests (15+ tests)

**Files**:
- `tests/unit/cot/test_cot_reasoning.py` (10 tests)
- `tests/unit/utils/test_prompt_manager.py` (5 new CoT tests)

**Coverage**:
- Complexity assessment (all levels)
- CoT triggering logic
- Thought validation
- Step extraction
- Template loading

### Integration Tests (5+ tests)

**File**: `tests/integration/cot/test_cot_integration.py`

**Coverage**:
- End-to-end CoT flow
- Agent integration
- Metrics collection
- Success rate improvement

### Validation Tests (3+ tests)

**Purpose**: Verify acceptance criteria

**Tests**:
1. CoT templates exist and render correctly
2. Thought quality validation works
3. Success rate improves by >=10%

---

## 📈 Success Metrics

### Primary Metrics

1. **Success Rate Improvement**: >=10% ✅
   - Baseline: ~75%
   - With CoT: ~82.5%+ (target: >=85%)

2. **CoT Template Coverage**: 100% ✅
   - Main reasoning template ✅
   - Structure template ✅
   - Validation template ✅

3. **Test Coverage**: >80% ✅
   - Unit tests: 15+ tests
   - Integration tests: 5+ tests
   - Validation tests: 3+ tests

### Secondary Metrics

4. **Thought Quality**: >90% valid
5. **CoT Overhead**: <10% token increase
6. **Integration**: Zero breaking changes

---

## 🚀 Implementation Timeline

### Week 1: Core Implementation (Days 1-3)
- **Day 1**: Phase 1 - Templates (3-4 hours)
- **Day 2**: Phase 2 - CoT Module (4-5 hours)
- **Day 3**: Phase 2 - Tests (2-3 hours)

### Week 1: Integration (Days 4-5)
- **Day 4**: Phase 3 - Agent Integration (5-6 hours)
- **Day 5**: Phase 4 - Prompt Updates (2-3 hours)

### Week 2: Validation (Days 6-7)
- **Day 6**: Phase 5 - Validation & Metrics (3-4 hours)
- **Day 7**: Phase 6 - Documentation (2 hours)

**Total Estimated Time**: 21-28 hours (3-4 days full-time)

---

## 🎯 Acceptance Criteria Checklist

- [ ] **CoT prompting template created**
  - [ ] `cot_reasoning.j2` template
  - [ ] `cot_structure.j2` template
  - [ ] `cot_validation.j2` template
  - [ ] PromptManager methods added
  - [ ] Unit tests for templates

- [ ] **Thought quality validation implemented**
  - [ ] `CoTReasoningModule.validate_thought_quality()` method
  - [ ] Validation checks (completeness, logic, conclusion)
  - [ ] Confidence scoring
  - [ ] Unit tests for validation

- [ ] **Multi-step reasoning for complex tasks enabled**
  - [ ] Complexity assessment logic
  - [ ] Automatic CoT triggering
  - [ ] Step extraction
  - [ ] Integration with CodeActAgent
  - [ ] Integration with AgentController

- [ ] **Success rate improved by >= 10%**
  - [ ] Metrics collection system
  - [ ] Baseline measurement
  - [ ] CoT measurement
  - [ ] Validation tests confirming >=10% improvement

---

## 🔄 Integration with Existing Features

### Reflexion (AAIW-10)
CoT **complements** Reflexion:
- Reflexion: Post-failure self-critique and learning
- CoT: Pre-action explicit reasoning
- **Together**: Better reasoning before action + learning from failures

### FireAct (AAIW-18)
CoT **enhances** FireAct:
- FireAct: Exploration strategy when stuck
- CoT: Reason about exploration choices
- **Together**: Systematic exploration with explicit reasoning

### SWE-Agent Prompts (AAIW-17)
CoT **builds on** enhanced prompts:
- SWE-Agent: Context-aware prompting
- CoT: Structured reasoning within context
- **Together**: Right context + clear reasoning = better results

---

## 🔧 Configuration Options

```python
# In agent configuration
agent_config = {
    'cot_enabled': True,
    'cot_complexity_threshold': 'medium',  # low, medium, high, very_high
    'cot_require_validation': True,
    'cot_force_after_failures': 2,  # Number of failures before forcing CoT
}
```

---

## 📝 Risk Assessment

### Low Risk
- ✅ Templates are optional (backward compatible)
- ✅ CoT module is independent
- ✅ No breaking changes to existing agents

### Medium Risk
- ⚠️ Token usage increase (~10%)
  - **Mitigation**: Only trigger for complex tasks
  - **Monitoring**: Track token usage in metrics

- ⚠️ Latency increase (think tool calls)
  - **Mitigation**: Validate that thoughts add value
  - **Monitoring**: Track time per step

### Mitigation Strategies
1. **Gradual Rollout**: Start with high complexity threshold
2. **A/B Testing**: Compare with/without CoT
3. **Metrics Monitoring**: Track success rate, tokens, latency
4. **Tuning**: Adjust complexity threshold based on results

---

## 🎓 Learning from Similar Systems

### GPT-4 Extended Thinking
- Uses extended reasoning for complex tasks
- Shows significant improvement on hard problems
- OpenHands CoT similar but integrated into agent loop

### Anthropic Claude Thinking
- Explicit thinking blocks before responses
- Improves reliability on multi-step tasks
- Our approach: Similar but with validation

### SWE-Bench Success Patterns
- Top performers use explicit planning
- Break down problems systematically
- CoT enables this for OpenHands

---

## 📚 References

1. **Chain-of-Thought Prompting Paper**: Wei et al., 2022
2. **Existing OpenHands Features**: 
   - Reflexion (AAIW-10)
   - FireAct (AAIW-18)
   - SWE-Agent Prompts (AAIW-17)
3. **Think Tool**: `openhands/agenthub/codeact_agent/tools/think.py`

---

## ✅ Next Steps

1. **Review and Approve Plan** ← YOU ARE HERE
2. **Phase 1: Create Templates** (3-4 hours)
3. **Phase 2: Build CoT Module** (6-8 hours)
4. **Phase 3: Integrate with Agents** (5-6 hours)
5. **Phase 4: Update Prompts** (2-3 hours)
6. **Phase 5: Validation & Metrics** (3-4 hours)
7. **Phase 6: Documentation** (2 hours)
8. **Final Validation** (2 hours)
9. **Mark AAIW-19 as Complete** ✅

---

## 📞 Questions for Review

1. **Complexity Threshold**: Default to MEDIUM or HIGH?
2. **Validation**: Always require or make optional?
3. **Integration Priority**: CodeActAgent first, or AgentController?
4. **Metrics**: Any additional metrics to track?
5. **Timeline**: 3-4 days acceptable or need faster?

---

**Status**: Ready for Implementation ✅  
**Estimated Effort**: 21-28 hours (3-4 days)  
**Risk Level**: Low-Medium  
**Expected Impact**: High (>=10% success rate improvement)
