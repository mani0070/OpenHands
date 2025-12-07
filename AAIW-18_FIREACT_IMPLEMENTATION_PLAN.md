# AAIW-18: FireAct Failure-Driven Exploration - Implementation Plan

## 📋 Overview

Implement FireAct methodology where the agent uses failures as signals to systematically explore alternative approaches. This builds upon the existing Reflexion self-critique system (AAIW-10) by adding structured exploration strategies based on failure categorization.

**Key Difference from Reflexion**: 
- **Reflexion**: Learns from failures through self-critique and adjusts strategy
- **FireAct**: Uses failures to drive systematic exploration of alternative approaches with structured search space

---

## 🎯 Acceptance Criteria

- [ ] Failure detection enhanced with fine-grained categorization
- [ ] Exploration strategy module implemented for each failure type
- [ ] Stuck loop detection integrated with exploration memory
- [ ] Exploration memory tracks tried approaches and outcomes
- [ ] >60% recovery rate from initial failures achieved
- [ ] Integration with existing ReflectionModule completed
- [ ] Comprehensive test suite with >80% coverage

---

## 🏗️ Architecture

### High-Level Components

```
┌─────────────────────────────────────────────────────────────────┐
│                      AgentController                             │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │          Existing Reflexion (AAIW-10)                    │  │
│  │  - FailureDetector (basic categorization)                │  │
│  │  - ReflectionModule (LLM-based self-critique)            │  │
│  │  - StrategyAdjuster (learned lessons)                    │  │
│  └──────────────────────────────────────────────────────────┘  │
│                            ↓↑                                    │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │          NEW: FireAct Exploration (AAIW-18)              │  │
│  │  - EnhancedFailureDetector (fine-grained categories)     │  │
│  │  - ExplorationStrategy (failure-specific exploration)    │  │
│  │  - ExplorationMemory (tracks attempts & outcomes)        │  │
│  │  - EnhancedStuckDetector (exploration-aware loops)       │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### Workflow

```
1. Agent attempts action → Fails
                    ↓
2. EnhancedFailureDetector categorizes (fine-grained)
                    ↓
3. Check ExplorationMemory: Have we tried this before?
                    ↓
4. ExplorationStrategy: Generate alternative approaches
   - COMMAND_ERROR → Parameter exploration
   - FILE_NOT_FOUND → Path exploration  
   - PERMISSION_ERROR → Alternative tool exploration
   - etc.
                    ↓
5. ReflectionModule: Self-critique (if appropriate)
                    ↓
6. Select next exploration path (not yet tried)
                    ↓
7. Update ExplorationMemory with outcome
                    ↓
8. EnhancedStuckDetector: Are we repeating failures?
                    ↓
9. Retry with new approach OR escalate if stuck
```

---

## 📝 Implementation Tasks

### Phase 1: Enhanced Failure Categorization

#### Task 1.1: Extend FailureDetector with Fine-Grained Categories
**File**: `openhands/fireact/enhanced_failure_detector.py`

**Components**:
```python
class EnhancedFailureType(Enum):
    """Fine-grained failure types for exploration."""
    # Command errors (subdivided)
    COMMAND_NOT_FOUND = "command_not_found"
    COMMAND_INVALID_ARGS = "command_invalid_args"
    COMMAND_TIMEOUT = "command_timeout"
    
    # File errors (subdivided)
    FILE_NOT_FOUND_WRONG_PATH = "file_not_found_wrong_path"
    FILE_NOT_FOUND_NOT_EXISTS = "file_not_found_not_exists"
    FILE_PERMISSION_DENIED = "file_permission_denied"
    FILE_ALREADY_EXISTS = "file_already_exists"
    
    # Syntax errors (subdivided)
    SYNTAX_ERROR_MISSING_QUOTE = "syntax_error_missing_quote"
    SYNTAX_ERROR_INDENTATION = "syntax_error_indentation"
    SYNTAX_ERROR_INVALID_CHAR = "syntax_error_invalid_char"
    
    # Logic errors
    LOGIC_ERROR_WRONG_ALGORITHM = "logic_error_wrong_algorithm"
    LOGIC_ERROR_INFINITE_LOOP = "logic_error_infinite_loop"
    LOGIC_ERROR_OFF_BY_ONE = "logic_error_off_by_one"
    
    # Dependency errors
    DEPENDENCY_NOT_INSTALLED = "dependency_not_installed"
    DEPENDENCY_VERSION_CONFLICT = "dependency_version_conflict"
    DEPENDENCY_IMPORT_ERROR = "dependency_import_error"
    
    # Network errors
    NETWORK_CONNECTION_REFUSED = "network_connection_refused"
    NETWORK_TIMEOUT = "network_timeout"
    NETWORK_DNS_FAILURE = "network_dns_failure"
    
    # Existing from Reflexion
    UNKNOWN = "unknown"


class ExplorationHint(BaseModel):
    """Hints for exploring alternatives based on failure."""
    search_space: list[str]  # What dimensions to explore
    constraints: list[str]   # What to avoid
    priority_order: list[str]  # What to try first
    max_attempts: int = 5     # Max exploration attempts


class EnhancedFailureAnalysis(FailureAnalysis):
    """Extended failure analysis with exploration hints."""
    enhanced_type: EnhancedFailureType
    exploration_hint: ExplorationHint
    failure_context: dict[str, Any]  # Parsed context (e.g., file path, command args)
    similar_past_failures: list[str]  # IDs of similar failures


class EnhancedFailureDetector(FailureDetector):
    """Enhanced detector with fine-grained categorization."""
    
    def detect_enhanced_failure(
        self, observation: Observation
    ) -> EnhancedFailureAnalysis | None:
        """Detect and categorize failure with exploration hints."""
        pass
    
    def parse_failure_context(
        self, observation: Observation, failure_type: EnhancedFailureType
    ) -> dict[str, Any]:
        """Extract structured context from failure (paths, args, etc.)."""
        pass
    
    def generate_exploration_hint(
        self, failure_type: EnhancedFailureType, context: dict
    ) -> ExplorationHint:
        """Generate exploration hints based on failure type."""
        pass
    
    def find_similar_failures(
        self, current_failure: EnhancedFailureAnalysis
    ) -> list[str]:
        """Find similar failures in history using semantic matching."""
        pass
```

**Key Features**:
- 20+ fine-grained failure categories (vs 11 in basic FailureDetector)
- Context parsing (extract file paths, command args, line numbers, etc.)
- Exploration hints generation (what to try next)
- Similar failure detection (avoid repeating same mistakes)

---

### Phase 2: Exploration Strategy Module

#### Task 2.1: Create ExplorationStrategy
**File**: `openhands/fireact/exploration_strategy.py`

**Components**:
```python
class ExplorationDimension(Enum):
    """Dimensions along which to explore."""
    PARAMETER_VALUES = "parameter_values"  # Try different argument values
    COMMAND_ALTERNATIVES = "command_alternatives"  # Try different commands
    PATH_ALTERNATIVES = "path_alternatives"  # Try different paths
    TOOL_ALTERNATIVES = "tool_alternatives"  # Try different tools
    APPROACH_ALTERNATIVES = "approach_alternatives"  # Try different algorithms
    SEQUENCE_ALTERNATIVES = "sequence_alternatives"  # Try different step ordering


class ExplorationCandidate(BaseModel):
    """A candidate alternative approach to try."""
    dimension: ExplorationDimension
    description: str
    action_template: str  # Template for generating action
    rationale: str  # Why this might work
    estimated_success_probability: float  # 0.0 to 1.0
    priority: int  # Lower = higher priority


class ExplorationStrategy:
    """Generates exploration strategies based on failure type."""
    
    def __init__(self, llm: LLM):
        self.llm = llm
        self.strategy_templates = self._load_strategy_templates()
    
    def generate_exploration_candidates(
        self,
        failure_analysis: EnhancedFailureAnalysis,
        exploration_memory: 'ExplorationMemory',
        state: Any,
    ) -> list[ExplorationCandidate]:
        """
        Generate ranked list of exploration candidates.
        
        Args:
            failure_analysis: The enhanced failure analysis
            exploration_memory: Memory of what's been tried
            state: Current agent state
            
        Returns:
            Ordered list of exploration candidates (highest priority first)
        """
        pass
    
    def _explore_command_error(
        self, failure: EnhancedFailureAnalysis, memory: 'ExplorationMemory'
    ) -> list[ExplorationCandidate]:
        """Generate exploration candidates for command errors."""
        # Examples:
        # - Try command with --help
        # - Try command with minimal args
        # - Try alternative commands (e.g., grep vs rg, cat vs less)
        # - Try command with corrected argument syntax
        pass
    
    def _explore_file_not_found(
        self, failure: EnhancedFailureAnalysis, memory: 'ExplorationMemory'
    ) -> list[ExplorationCandidate]:
        """Generate exploration candidates for file not found."""
        # Examples:
        # - Try finding file with 'find' command
        # - Try glob patterns
        # - Try parent/sibling directories
        # - Try creating the file
        # - Try alternative file names (common typos)
        pass
    
    def _explore_permission_error(
        self, failure: EnhancedFailureAnalysis, memory: 'ExplorationMemory'
    ) -> list[ExplorationCandidate]:
        """Generate exploration candidates for permission errors."""
        # Examples:
        # - Try operation in tmp directory
        # - Try alternative tools that don't require permissions
        # - Try copying to accessible location
        pass
    
    def _explore_syntax_error(
        self, failure: EnhancedFailureAnalysis, memory: 'ExplorationMemory'
    ) -> list[ExplorationCandidate]:
        """Generate exploration candidates for syntax errors."""
        # Examples:
        # - Try with syntax validator first
        # - Try simplified version
        # - Try line-by-line execution
        pass
    
    def _explore_missing_dependency(
        self, failure: EnhancedFailureAnalysis, memory: 'ExplorationMemory'
    ) -> list[ExplorationCandidate]:
        """Generate exploration candidates for missing dependencies."""
        # Examples:
        # - Try installing with pip/npm/apt
        # - Try alternative package names
        # - Try using builtin alternatives
        pass
    
    async def generate_llm_guided_alternatives(
        self,
        failure: EnhancedFailureAnalysis,
        base_candidates: list[ExplorationCandidate],
    ) -> list[ExplorationCandidate]:
        """Use LLM to generate creative alternative approaches."""
        pass
    
    def rank_candidates(
        self,
        candidates: list[ExplorationCandidate],
        memory: 'ExplorationMemory',
    ) -> list[ExplorationCandidate]:
        """Rank candidates by estimated success probability."""
        pass
```

**Key Features**:
- 6 exploration dimensions
- Failure-type-specific candidate generation
- LLM-guided creative alternatives
- Priority ranking based on success probability

---

### Phase 3: Exploration Memory

#### Task 3.1: Create ExplorationMemory
**File**: `openhands/fireact/exploration_memory.py`

**Components**:
```python
class ExplorationAttempt(BaseModel):
    """Record of a single exploration attempt."""
    attempt_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=datetime.now)
    failure_id: str  # ID of the failure that triggered this
    failure_type: EnhancedFailureType
    failure_context: dict[str, Any]
    
    exploration_dimension: ExplorationDimension
    candidate_description: str
    action_taken: str
    
    outcome: str  # "success", "failure", "partial_success"
    outcome_details: str
    new_failure_type: EnhancedFailureType | None  # If failed again
    
    learned_lesson: str | None = None


class ExplorationPath(BaseModel):
    """A sequence of exploration attempts for a task."""
    path_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    task_description: str
    initial_failure: EnhancedFailureAnalysis
    attempts: list[ExplorationAttempt] = Field(default_factory=list)
    
    status: str = "exploring"  # "exploring", "resolved", "stuck"
    resolution_attempt_id: str | None = None  # Which attempt resolved it
    total_attempts: int = 0
    

class ExplorationMemory:
    """Tracks exploration history to avoid repeating failed attempts."""
    
    def __init__(self):
        self.current_path: ExplorationPath | None = None
        self.path_history: list[ExplorationPath] = []
        self.failure_outcome_map: dict[str, list[str]] = {}  # failure_sig -> outcomes
    
    def start_exploration(
        self, failure: EnhancedFailureAnalysis, task: str
    ) -> None:
        """Start a new exploration path."""
        pass
    
    def record_attempt(
        self,
        candidate: ExplorationCandidate,
        action: str,
        outcome: str,
        outcome_details: str,
        new_failure: EnhancedFailureAnalysis | None = None,
    ) -> ExplorationAttempt:
        """Record an exploration attempt."""
        pass
    
    def has_tried(
        self, candidate: ExplorationCandidate, failure_context: dict
    ) -> bool:
        """Check if we've already tried this candidate for similar failure."""
        pass
    
    def get_untried_candidates(
        self, candidates: list[ExplorationCandidate]
    ) -> list[ExplorationCandidate]:
        """Filter candidates to only those not yet tried."""
        pass
    
    def get_successful_patterns(
        self, failure_type: EnhancedFailureType
    ) -> list[ExplorationAttempt]:
        """Get attempts that successfully resolved this failure type."""
        pass
    
    def mark_resolved(self, attempt_id: str) -> None:
        """Mark current path as resolved."""
        pass
    
    def mark_stuck(self, reason: str) -> None:
        """Mark current path as stuck."""
        pass
    
    def get_exploration_summary(self) -> dict[str, Any]:
        """Get summary of exploration for current path."""
        pass
    
    def calculate_recovery_rate(self) -> float:
        """Calculate success rate across all exploration paths."""
        pass
```

**Key Features**:
- Tracks all exploration attempts with outcomes
- Prevents retrying failed approaches
- Learns successful patterns
- Calculates recovery metrics

---

### Phase 4: Enhanced Stuck Detection

#### Task 4.1: Extend StuckDetector with Exploration Awareness
**File**: `openhands/fireact/enhanced_stuck_detector.py`

**Components**:
```python
class ExplorationStuckAnalysis(StuckDetector.StuckAnalysis):
    """Extended stuck analysis with exploration context."""
    repeated_failure_types: list[EnhancedFailureType]
    exhausted_dimensions: list[ExplorationDimension]
    attempts_in_loop: int
    exploration_path_id: str


class EnhancedStuckDetector(StuckDetector):
    """Enhanced stuck detector aware of exploration patterns."""
    
    def __init__(self, state: State, exploration_memory: ExplorationMemory):
        super().__init__(state)
        self.exploration_memory = exploration_memory
    
    def is_stuck_exploration_loop(self) -> bool:
        """
        Detect if agent is stuck in exploration loop.
        
        Conditions:
        - Repeating same failure type 3+ times
        - All exploration dimensions exhausted
        - No progress in last N attempts
        """
        pass
    
    def is_stuck_shallow_exploration(self) -> bool:
        """
        Detect if agent is only exploring surface-level alternatives.
        
        Conditions:
        - Only trying 1-2 dimensions
        - Not following through on failed attempts
        - Giving up too quickly
        """
        pass
    
    def detect_exploration_cycling(self) -> bool:
        """
        Detect if agent is cycling through same alternatives.
        
        Conditions:
        - Repeating candidates from memory
        - Circular dependency in exploration
        """
        pass
    
    def suggest_recovery_strategy(
        self, stuck_analysis: ExplorationStuckAnalysis
    ) -> str:
        """Suggest how to recover from stuck state."""
        # Examples:
        # - "Try unexplored dimension: APPROACH_ALTERNATIVES"
        # - "Escalate to user for guidance"
        # - "Restart with different initial approach"
        pass
```

**Key Features**:
- Detects exploration-specific stuck patterns
- Identifies exhausted search spaces
- Suggests recovery strategies

---

### Phase 5: Integration Layer

#### Task 5.1: Create FireActModule
**File**: `openhands/fireact/fireact_module.py`

**Components**:
```python
class FireActModule:
    """
    Main orchestrator for FireAct failure-driven exploration.
    Integrates with existing ReflectionModule.
    """
    
    def __init__(
        self,
        llm: LLM,
        reflection_module: ReflectionModule,
        max_exploration_attempts: int = 5,
    ):
        self.llm = llm
        self.reflection_module = reflection_module
        self.max_exploration_attempts = max_exploration_attempts
        
        self.failure_detector = EnhancedFailureDetector()
        self.exploration_strategy = ExplorationStrategy(llm)
        self.exploration_memory = ExplorationMemory()
        self.stuck_detector = None  # Set by controller
    
    async def handle_failure(
        self,
        observation: Observation,
        action: Action | None,
        state: Any,
        task_description: str,
    ) -> dict[str, Any]:
        """
        Main entry point for handling failures.
        
        Workflow:
        1. Detect and categorize failure (enhanced)
        2. Check exploration memory
        3. Generate exploration candidates
        4. Optionally trigger reflection
        5. Select next action
        6. Record attempt
        
        Returns:
            {
                'should_explore': bool,
                'exploration_candidates': list[ExplorationCandidate],
                'selected_candidate': ExplorationCandidate | None,
                'reflection_triggered': bool,
                'stuck': bool,
            }
        """
        # 1. Enhanced failure detection
        failure = self.failure_detector.detect_enhanced_failure(observation)
        if not failure:
            return {'should_explore': False}
        
        # 2. Start or continue exploration
        if not self.exploration_memory.current_path:
            self.exploration_memory.start_exploration(failure, task_description)
        
        # 3. Check if stuck
        if self.stuck_detector and self.stuck_detector.is_stuck_exploration_loop():
            return self._handle_stuck_state()
        
        # 4. Generate candidates
        candidates = self.exploration_strategy.generate_exploration_candidates(
            failure, self.exploration_memory, state
        )
        
        # 5. Filter untried candidates
        untried = self.exploration_memory.get_untried_candidates(candidates)
        
        if not untried:
            # All candidates exhausted, trigger reflection
            return await self._trigger_reflection_fallback(failure, state)
        
        # 6. Select best candidate
        selected = untried[0] if untried else None
        
        return {
            'should_explore': True,
            'exploration_candidates': candidates,
            'selected_candidate': selected,
            'reflection_triggered': False,
            'stuck': False,
        }
    
    async def _trigger_reflection_fallback(
        self, failure: EnhancedFailureAnalysis, state: Any
    ) -> dict[str, Any]:
        """Trigger Reflexion when exploration exhausted."""
        pass
    
    def _handle_stuck_state(self) -> dict[str, Any]:
        """Handle stuck exploration state."""
        pass
    
    def record_outcome(
        self,
        candidate: ExplorationCandidate,
        action: str,
        outcome: str,
        observation: Observation,
    ) -> None:
        """Record outcome of exploration attempt."""
        pass
    
    def get_recovery_rate(self) -> float:
        """Get current recovery rate."""
        return self.exploration_memory.calculate_recovery_rate()
```

---

### Phase 6: Prompt Templates

#### Task 6.1: Create Exploration Prompt Templates
**Files**: `openhands/fireact/prompts/`

**Templates**:

1. **exploration_candidates.jinja** - Generate alternatives
```jinja
You failed at: {{ failure_description }}
Failure type: {{ failure_type }}

Context:
{{ failure_context }}

Already tried:
{% for attempt in tried_attempts %}
- {{ attempt.description }}: {{ attempt.outcome }}
{% endfor %}

Generate 3-5 alternative approaches to try next:
1. [Alternative 1]
2. [Alternative 2]
...
```

2. **failure_signature.jinja** - Identify similar failures
3. **exploration_guidance.jinja** - Guide exploration process
4. **recovery_strategy.jinja** - Suggest recovery when stuck

---

### Phase 7: AgentController Integration

#### Task 7.1: Integrate FireAct with AgentController
**File**: `openhands/controller/agent_controller.py`

**Changes**:
```python
class AgentController:
    def __init__(self, ...):
        # ... existing init
        
        # Add FireAct
        if self.fireact_enabled:
            self.fireact_module = FireActModule(
                llm=self.llm,
                reflection_module=self.reflection_module,
                max_exploration_attempts=config.get('max_exploration_attempts', 5)
            )
            # Link stuck detector
            self.fireact_module.stuck_detector = self._stuck_detector
    
    async def _step_with_exception_handling(self) -> None:
        try:
            await self._step()
        except Exception as e:
            # Try FireAct first, then Reflexion
            if self.fireact_enabled:
                await self._handle_failure_with_fireact(e)
            elif self.reflection_enabled:
                await self._perform_reflection(e)
            else:
                await self._react_to_exception(e)
    
    async def _handle_failure_with_fireact(self, error: Exception) -> None:
        """Handle failure using FireAct exploration."""
        # Convert error to observation
        obs = ErrorObservation(content=str(error))
        
        # Get last action
        last_action = self._get_last_action()
        
        # Handle with FireAct
        result = await self.fireact_module.handle_failure(
            observation=obs,
            action=last_action,
            state=self.state,
            task_description=self._get_task_description(),
        )
        
        if result['should_explore'] and result['selected_candidate']:
            # Execute exploration candidate
            await self._execute_exploration_candidate(result['selected_candidate'])
        elif result['stuck']:
            # Escalate to user or stop
            await self._handle_stuck_exploration()
        elif result['reflection_triggered']:
            # Fallback to reflexion
            await self._perform_reflection(error)
```

---

### Phase 8: Testing

#### Task 8.1: Unit Tests
**Files**: `tests/unit/fireact/`

**Test Coverage**:
- `test_enhanced_failure_detector.py`
- `test_exploration_strategy.py`
- `test_exploration_memory.py`
- `test_enhanced_stuck_detector.py`
- `test_fireact_module.py`

**Target**: >80% coverage on critical paths

#### Task 8.2: Integration Tests
**Files**: `tests/integration/fireact/`

**Scenarios**:
1. Command error → Parameter exploration → Success
2. File not found → Path exploration → Success
3. Permission error → Tool alternative → Success
4. Repeated failures → Exploration exhaustion → Reflection fallback
5. Stuck loop → Detection → Recovery
6. Cross-failure learning (similar failures)

**Target**: 60% recovery rate

---

## 📊 Success Metrics

### Quantitative
- ✅ >60% recovery rate from initial failures
- ✅ <10 exploration attempts per failure (efficiency)
- ✅ >80% test coverage
- ✅ Stuck detection within 5 repeated failures
- ✅ <3s overhead per exploration attempt

### Qualitative
- 🎯 Meaningful exploration candidates (not random)
- 🔄 Learning from past failures (memory utilization)
- 📈 Progressive exploration (breadth → depth)
- 💡 Creative alternatives (LLM-guided)

---

## 🔄 Integration with Reflexion (AAIW-10)

FireAct **complements** Reflexion:

| Feature | Reflexion (AAIW-10) | FireAct (AAIW-18) |
|---------|---------------------|-------------------|
| **Purpose** | Learn from failures | Explore alternatives |
| **Mechanism** | LLM self-critique | Systematic search |
| **Output** | Learned lessons, strategy | Exploration candidates |
| **When** | After 1-2 failures | On each failure |
| **Depth** | Deep reasoning | Broad exploration |
| **Fallback** | Give up after 3 attempts | Try reflection |

**Combined Workflow**:
```
Failure → FireAct (explore alternatives)
       ↓
    If exploration exhausted
       ↓
Reflexion (deep reasoning, learn lessons)
       ↓
    If reflection exhausted
       ↓
Escalate to user / give up
```

---

## ⚠️ Risks & Mitigation

### Risk 1: Exploration Explosion
**Problem**: Too many candidates, slow execution
**Mitigation**: 
- Max 5 candidates per failure
- Priority ranking
- Timeout per exploration

### Risk 2: Shallow Exploration
**Problem**: Agent gives up too quickly
**Mitigation**:
- Min 3 exploration attempts
- Fallback to reflection
- Stuck detector enforcement

### Risk 3: Memory Overhead
**Problem**: ExplorationMemory grows large
**Mitigation**:
- TTL for old attempts (1 hour)
- Max history size (100 paths)
- Periodic cleanup

### Risk 4: LLM Cost
**Problem**: Expensive LLM calls for candidate generation
**Mitigation**:
- Rule-based candidates first
- LLM only for creative alternatives
- Caching similar failures

---

## 🔧 Configuration

```toml
[fireact]
enabled = true
max_exploration_attempts = 5
max_candidates_per_failure = 5
exploration_timeout_seconds = 30
enable_llm_guided_exploration = true

# Memory settings
max_path_history = 100
attempt_ttl_seconds = 3600

# Stuck detection
stuck_threshold_attempts = 5
shallow_exploration_threshold = 2

# Reflexion fallback
fallback_to_reflection_after_attempts = 5
```

---

## 📅 Implementation Timeline

| Phase | Tasks | Estimated Time |
|-------|-------|----------------|
| Phase 1 | Enhanced Failure Detector | 2 days |
| Phase 2 | Exploration Strategy | 3 days |
| Phase 3 | Exploration Memory | 2 days |
| Phase 4 | Enhanced Stuck Detector | 1 day |
| Phase 5 | FireAct Module Integration | 2 days |
| Phase 6 | Prompt Templates | 1 day |
| Phase 7 | AgentController Integration | 2 days |
| Phase 8 | Testing & Validation | 3 days |
| **Total** | | **16 days (~3 weeks)** |

---

## 📝 Notes

### Design Decisions
1. **Build on Reflexion**: Reuse FailureDetector base, extend don't replace
2. **Rule-based + LLM**: Hybrid approach for efficiency
3. **Memory-based**: Learn from past explorations
4. **Prioritized search**: Not random exploration

### Future Enhancements
- Transfer learning across tasks
- Multi-agent exploration (parallel alternatives)
- Reinforcement learning for candidate ranking
- User-in-the-loop exploration

---

**Last Updated**: 2025-12-07
**Next Review**: After Phase 1 completion
**Owner**: TBD
**Related**: AAIW-10 (Reflexion), AAIW-17 (Loop Detection)
