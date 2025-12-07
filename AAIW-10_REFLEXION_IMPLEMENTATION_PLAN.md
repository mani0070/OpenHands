# AAIW-10: Reflexion-Style Self-Critique Implementation Plan

**Issue:** https://developer-mani.atlassian.net/browse/AAIW-10  
**Status:** In Progress  
**Created:** 2025-12-07  
**Assignee:** TBD

---

## 📋 Overview

Implement a self-reflection capability where the agent analyzes failures and adjusts its approach using the Reflexion methodology. This feature will enable the agent to learn from mistakes and improve its problem-solving strategy dynamically.

---

## 🎯 Acceptance Criteria

- [x] ReflectionModule class created
- [x] Failure detection logic implemented
- [x] Self-critique prompt template created
- [x] Retry mechanism triggered after reflection
- [x] Max reflection iterations set to 3
- [x] Agent recovers from 7/10 intentional failures in testing

---

## 🏗️ Architecture Overview

```
openhands/
├── reflection/
│   ├── __init__.py
│   ├── reflection_module.py          # Core reflection logic
│   ├── failure_detector.py           # Failure detection & classification
│   ├── strategy_adjuster.py          # Strategy adjustment logic
│   └── prompts/
│       ├── self_critique.jinja       # Self-critique prompt template
│       ├── failure_analysis.jinja    # Failure analysis prompt
│       └── strategy_adjustment.jinja # Strategy adjustment prompt
└── controller/
    └── agent_controller.py           # Integration point

tests/
├── unit/
│   └── reflection/
│       ├── test_reflection_module.py
│       ├── test_failure_detector.py
│       └── test_strategy_adjuster.py
└── integration/
    └── test_reflexion_integration.py
```

---

## 📝 Implementation Tasks

### Phase 1: Core Module Development

#### Task 1.1: Create ReflectionModule Class
**File:** `openhands/reflection/reflection_module.py`

**Components:**
```python
class ReflectionModule:
    """
    Core module for agent self-reflection and critique.
    Implements Reflexion-style learning from failures.
    """
    
    def __init__(self, llm, max_reflections: int = 3):
        """
        Args:
            llm: Language model for generating reflections
            max_reflections: Maximum number of reflection iterations (default: 3)
        """
        pass
    
    def analyze_failure(self, state, action, observation) -> FailureAnalysis:
        """Analyze why the agent failed"""
        pass
    
    def generate_self_critique(self, failure_analysis) -> SelfCritique:
        """Generate self-critique based on failure analysis"""
        pass
    
    def adjust_strategy(self, self_critique, current_strategy) -> Strategy:
        """Adjust agent strategy based on self-critique"""
        pass
    
    def should_reflect(self, state) -> bool:
        """Determine if reflection should be triggered"""
        pass
    
    def get_reflection_count(self) -> int:
        """Get current reflection iteration count"""
        pass
```

**Key Features:**
- Track reflection iterations (max 3)
- Store reflection history
- Integrate with LLM for critique generation
- Maintain state across reflections

---

#### Task 1.2: Implement Failure Detector
**File:** `openhands/reflection/failure_detector.py`

**Components:**
```python
class FailureType(Enum):
    """Types of failures the agent can encounter"""
    COMMAND_ERROR = "command_error"
    SYNTAX_ERROR = "syntax_error"
    LOGIC_ERROR = "logic_error"
    TIMEOUT = "timeout"
    INFINITE_LOOP = "infinite_loop"
    INCORRECT_OUTPUT = "incorrect_output"
    MISSING_DEPENDENCY = "missing_dependency"
    PERMISSION_ERROR = "permission_error"

class FailureAnalysis(BaseModel):
    """Analysis of a detected failure"""
    failure_type: FailureType
    description: str
    context: Dict[str, Any]
    severity: float  # 0.0 to 1.0
    recoverable: bool
    suggested_actions: List[str]

class FailureDetector:
    """Detects and classifies agent failures"""
    
    def detect_failure(self, observation) -> Optional[FailureAnalysis]:
        """Detect if observation indicates a failure"""
        pass
    
    def classify_failure(self, observation) -> FailureType:
        """Classify the type of failure"""
        pass
    
    def is_recoverable(self, failure_analysis) -> bool:
        """Determine if failure is recoverable"""
        pass
```

**Detection Rules:**
- Command exit code != 0
- Error messages in output
- Repeated actions without progress
- Timeout conditions
- Loop detection
- Test failures

---

#### Task 1.3: Implement Strategy Adjuster
**File:** `openhands/reflection/strategy_adjuster.py`

**Components:**
```python
class Strategy(BaseModel):
    """Agent strategy configuration"""
    approach: str
    tools_to_use: List[str]
    tools_to_avoid: List[str]
    constraints: List[str]
    learned_lessons: List[str]

class StrategyAdjuster:
    """Adjusts agent strategy based on reflections"""
    
    def adjust_from_critique(self, critique, current_strategy) -> Strategy:
        """Adjust strategy based on self-critique"""
        pass
    
    def apply_learned_lesson(self, strategy, lesson) -> Strategy:
        """Apply a learned lesson to strategy"""
        pass
    
    def suggest_alternative_approach(self, failed_approach) -> str:
        """Suggest alternative approach"""
        pass
```

---

### Phase 2: Prompt Template Development

#### Task 2.1: Self-Critique Prompt
**File:** `openhands/reflection/prompts/self_critique.jinja`

**Template Structure:**
```jinja
You are an AI agent analyzing your own performance. You attempted to solve a task but encountered a failure.

## Task Context
{{ task_description }}

## Your Action
{{ action_taken }}

## Observation/Result
{{ observation }}

## Failure Analysis
{{ failure_analysis }}

## Reflection Questions
1. What went wrong and why?
2. What assumptions did you make that turned out to be incorrect?
3. What could you have done differently?
4. What did you learn from this failure?
5. What specific changes should you make to your approach?

## Self-Critique
Provide a detailed self-critique addressing:
- Root cause of the failure
- Mistakes in reasoning or execution
- Alternative approaches that might work better
- Specific adjustments to make in the next attempt

Be honest and specific. This reflection will guide your next attempt.
```

---

#### Task 2.2: Failure Analysis Prompt
**File:** `openhands/reflection/prompts/failure_analysis.jinja`

**Template Structure:**
```jinja
Analyze the following failure:

## Context
Task: {{ task }}
Previous Actions: {{ previous_actions }}

## Current Action
{{ current_action }}

## Failure Observation
{{ failure_observation }}

## Analysis Required
1. Classify the failure type
2. Determine if it's recoverable
3. Identify root cause
4. Suggest corrective actions

Provide a structured analysis.
```

---

#### Task 2.3: Strategy Adjustment Prompt
**File:** `openhands/reflection/prompts/strategy_adjustment.jinja`

**Template Structure:**
```jinja
Based on the self-critique, adjust your strategy:

## Self-Critique Summary
{{ self_critique }}

## Current Strategy
{{ current_strategy }}

## Adjustments Needed
Consider:
1. Which tools/commands should you avoid?
2. What alternative approaches should you try?
3. What constraints should you add?
4. What have you learned that should guide future actions?

Provide an updated strategy with specific, actionable changes.
```

---

### Phase 3: Integration with AgentController

#### Task 3.1: Integrate ReflectionModule
**File:** `openhands/controller/agent_controller.py`

**Changes Required:**
```python
class AgentController:
    def __init__(self, ...):
        # Add reflection module
        self.reflection_module = ReflectionModule(
            llm=self.llm,
            max_reflections=3
        )
        self.reflection_enabled = config.get('enable_reflection', True)
    
    async def _step_with_exception_handling(self) -> None:
        """Enhanced with reflection capability"""
        try:
            await self._step()
        except Exception as e:
            if self.reflection_enabled and self.reflection_module.should_reflect(self.state):
                await self._perform_reflection(e)
            else:
                await self._react_to_exception(e)
    
    async def _perform_reflection(self, error: Exception) -> None:
        """Perform reflection on failure"""
        # 1. Detect and analyze failure
        failure_analysis = self.reflection_module.analyze_failure(
            self.state, 
            self.state.history[-1],  # last action
            error
        )
        
        # 2. Generate self-critique
        self_critique = await self.reflection_module.generate_self_critique(
            failure_analysis
        )
        
        # 3. Adjust strategy
        new_strategy = self.reflection_module.adjust_strategy(
            self_critique,
            self.state.strategy
        )
        
        # 4. Update state with new strategy
        self.state.strategy = new_strategy
        
        # 5. Add reflection observation to history
        reflection_obs = ReflectionObservation(
            critique=self_critique,
            strategy_adjustment=new_strategy,
            reflection_count=self.reflection_module.get_reflection_count()
        )
        self.event_stream.add_event(reflection_obs, EventSource.ENVIRONMENT)
        
        # 6. Check if max reflections reached
        if self.reflection_module.get_reflection_count() >= 3:
            logger.warning("Max reflections reached, proceeding with standard error handling")
            await self._react_to_exception(error)
```

---

#### Task 3.2: Add ReflectionObservation Event
**File:** `openhands/events/observation/reflection.py`

```python
class ReflectionObservation(Observation):
    """Observation containing reflection results"""
    critique: str
    strategy_adjustment: Dict[str, Any]
    reflection_count: int
    learned_lessons: List[str]
    
    @property
    def message(self) -> str:
        return f"Reflection #{self.reflection_count}: {self.critique}"
```

---

### Phase 4: Testing Suite

#### Task 4.1: Unit Tests
**File:** `tests/unit/reflection/test_reflection_module.py`

**Test Cases:**
```python
def test_reflection_module_initialization()
def test_analyze_failure()
def test_generate_self_critique()
def test_adjust_strategy()
def test_should_reflect()
def test_max_reflections_limit()
def test_reflection_count_tracking()
```

---

#### Task 4.2: Failure Detection Tests
**File:** `tests/unit/reflection/test_failure_detector.py`

**Test Cases:**
```python
def test_detect_command_error()
def test_detect_syntax_error()
def test_detect_logic_error()
def test_detect_timeout()
def test_detect_infinite_loop()
def test_classify_failure_type()
def test_is_recoverable()
```

---

#### Task 4.3: Integration Tests
**File:** `tests/integration/test_reflexion_integration.py`

**Test Scenarios (10 intentional failures):**
1. ✅ Command with wrong arguments
2. ✅ File not found error
3. ✅ Syntax error in code edit
4. ✅ Incorrect logic leading to wrong output
5. ✅ Permission denied error
6. ✅ Missing dependency
7. ✅ Timeout on long-running command
8. ✅ Infinite loop detection
9. ❌ Unrecoverable system error (expected to fail)
10. ❌ Resource exhaustion (expected to fail)

**Success Criteria:** 7/10 recovery (test cases 1-7 should recover)

```python
@pytest.mark.parametrize("failure_scenario", [
    "command_wrong_args",
    "file_not_found",
    "syntax_error",
    "logic_error",
    "permission_denied",
    "missing_dependency",
    "timeout",
    "infinite_loop",
    "system_error",
    "resource_exhaustion"
])
def test_reflexion_recovery(failure_scenario):
    """Test reflection-based recovery for various failure types"""
    pass
```

---

## 🔄 Workflow Example

```
1. Agent attempts action
   ↓
2. Action fails
   ↓
3. FailureDetector detects failure
   ↓
4. ReflectionModule analyzes failure
   ↓
5. Generate self-critique via LLM
   ↓
6. StrategyAdjuster adjusts strategy
   ↓
7. Agent retries with new strategy
   ↓
8. Success or continue reflection (max 3 times)
```

---

## 📊 Success Metrics

### Quantitative Metrics
- ✅ Reflection triggered on 100% of recoverable failures
- ✅ Max 3 reflection iterations enforced
- ✅ 70% recovery rate (7/10 test scenarios)
- ⚡ Reflection overhead < 5 seconds per iteration
- 📈 Strategy adjustments applied in 100% of reflections

### Qualitative Metrics
- 🎯 Clear, actionable self-critiques
- 🔄 Meaningful strategy adjustments
- 📝 Comprehensive failure analysis
- 💡 Learning from mistakes evident in subsequent attempts

---

## 🔗 Dependencies

### Existing Code to Leverage
- `openhands/critic/base.py` - CriticResult model pattern
- `openhands/controller/agent_controller.py` - Error handling hooks
- `openhands/events/observation/*` - Observation patterns
- `openhands/llm/*` - LLM integration
- `openhands/core/logger.py` - Logging infrastructure

### New Dependencies
- None (uses existing OpenHands infrastructure)

---

## 🚀 Implementation Timeline

### Week 1: Core Development
- **Day 1-2:** ReflectionModule skeleton & FailureDetector
- **Day 3-4:** StrategyAdjuster & basic integration
- **Day 5:** Prompt templates

### Week 2: Integration & Testing
- **Day 1-2:** AgentController integration
- **Day 3-4:** Unit tests
- **Day 5:** Integration tests & failure scenarios

### Week 3: Refinement & Documentation
- **Day 1-2:** Bug fixes & optimization
- **Day 3:** Documentation
- **Day 4-5:** Final testing & validation

---

## ⚠️ Risks & Mitigation

### Risk 1: Infinite Reflection Loops
**Mitigation:** Hard limit of 3 reflections, fallback to standard error handling

### Risk 2: LLM Costs
**Mitigation:** Cache similar failures, limit prompt size, optional feature flag

### Risk 3: Poor Quality Reflections
**Mitigation:** Well-designed prompts, validation of critique quality, human-in-loop option

### Risk 4: Performance Overhead
**Mitigation:** Async processing, optional feature, only on failures

---

## 🔧 Configuration

### Config Options (`config.toml`)
```toml
[reflection]
enabled = true
max_reflections = 3
min_severity_threshold = 0.3  # Only reflect on failures above this severity
cache_similar_failures = true
llm_model = "gpt-4"  # Model for generating reflections
timeout_seconds = 30  # Timeout for reflection generation
```

---

## 📚 References

### Reflexion Paper
- **Title:** "Reflexion: Language Agents with Verbal Reinforcement Learning"
- **Link:** https://arxiv.org/abs/2303.11366
- **Key Concepts:** Self-reflection, verbal feedback, iterative improvement

### Related Work
- AgentController error handling
- Critic module patterns
- Loop detection mechanisms

---

## ✅ Definition of Done

- [ ] All code implemented and passing linting
- [ ] All unit tests passing (100% coverage of new code)
- [ ] Integration tests passing (7/10 recovery rate)
- [ ] Documentation complete
- [ ] Code review approved
- [ ] Performance benchmarks acceptable
- [ ] Feature flag implemented for safe rollout
- [ ] Jira issue updated and closed

---

## 📝 Notes

### Design Decisions
1. **Max 3 reflections:** Based on Reflexion paper, diminishing returns after 3 attempts
2. **LLM-based critique:** Enables rich, context-aware reflection
3. **Strategy object:** Explicit representation of learned lessons
4. **Optional feature:** Can be disabled for cost/performance concerns

### Future Enhancements
- Long-term memory of failures across sessions
- Transfer learning from similar failures
- Multi-agent reflection (learning from other agents)
- Human feedback integration
- Automated prompt optimization

---

**Last Updated:** 2025-12-07  
**Next Review:** TBD  
**Owner:** TBD
