"""Unit tests for Chain-of-Thought reasoning module."""

import pytest

from openhands.cot.cot_reasoning import (
    CoTReasoningModule,
    CoTStep,
    ComplexityIndicators,
    TaskComplexity,
    ValidationResult,
)


class TestComplexityAssessment:
    """Tests for task complexity assessment."""

    def test_assess_complexity_simple_task(self):
        """Test complexity assessment for simple tasks."""
        cot = CoTReasoningModule()

        task = 'Print hello world'
        complexity, indicators = cot.assess_complexity(task)

        assert complexity == TaskComplexity.LOW
        assert len(indicators.to_list()) == 0

    def test_assess_complexity_multi_step(self):
        """Test complexity assessment for multi-step tasks."""
        cot = CoTReasoningModule()

        task = 'First search for the file, then edit it, and finally run tests'
        complexity, indicators = cot.assess_complexity(task)

        assert complexity in [TaskComplexity.MEDIUM, TaskComplexity.HIGH]
        assert indicators.multi_step_required
        assert indicators.requires_file_search

    def test_assess_complexity_with_failures(self):
        """Test complexity increases with failures."""
        cot = CoTReasoningModule()

        task = 'Edit the config file'

        complexity1, _ = cot.assess_complexity(task, recent_failures=0)
        complexity2, _ = cot.assess_complexity(task, recent_failures=3)

        # Map to numeric values for comparison
        complexity_values = {
            TaskComplexity.LOW: 0,
            TaskComplexity.MEDIUM: 1,
            TaskComplexity.HIGH: 2,
            TaskComplexity.VERY_HIGH: 3,
        }

        assert complexity_values[complexity2] > complexity_values[complexity1]

    def test_assess_complexity_file_search(self):
        """Test detection of file search requirements."""
        cot = CoTReasoningModule()

        task = 'Find all Python files with import errors'
        complexity, indicators = cot.assess_complexity(task)

        assert indicators.requires_file_search
        # Single indicator scores 1, which is LOW complexity
        # That's expected behavior - not all file searches are complex
        assert complexity in [TaskComplexity.LOW, TaskComplexity.MEDIUM]

    def test_assess_complexity_conditional_logic(self):
        """Test detection of conditional logic."""
        cot = CoTReasoningModule()

        task = 'If the file exists, edit it, otherwise create it'
        complexity, indicators = cot.assess_complexity(task)

        assert indicators.nested_conditions
        # Single indicator scores 1, which is LOW complexity
        assert complexity in [TaskComplexity.LOW, TaskComplexity.MEDIUM]

    def test_assess_complexity_external_dependencies(self):
        """Test detection of external dependencies."""
        cot = CoTReasoningModule()

        task = 'Connect to the API server and fetch data'
        complexity, indicators = cot.assess_complexity(task)

        assert indicators.external_dependencies
        # Single indicator scores 1, which is LOW complexity
        assert complexity in [TaskComplexity.LOW, TaskComplexity.MEDIUM]

    def test_assess_complexity_unclear_requirements(self):
        """Test detection of unclear requirements."""
        cot = CoTReasoningModule()

        task = 'Maybe fix the issue if it might be related to the config'
        complexity, indicators = cot.assess_complexity(task)

        assert indicators.unclear_requirements
        # Unclear requirements score 2 points plus conditionals, resulting in MEDIUM
        assert complexity in [TaskComplexity.MEDIUM, TaskComplexity.HIGH]

    def test_assess_complexity_very_high(self):
        """Test very high complexity detection."""
        cot = CoTReasoningModule()

        task = (
            'Find all Python files, then search for circular imports, '
            'analyze dependencies, and maybe suggest fixes if possible, '
            'considering the API might not be available'
        )
        complexity, indicators = cot.assess_complexity(task)

        assert complexity in [TaskComplexity.HIGH, TaskComplexity.VERY_HIGH]
        assert len(indicators.to_list()) >= 3


class TestCoTTriggeringLogic:
    """Tests for CoT triggering decisions."""

    def test_should_use_cot_low_complexity(self):
        """Test CoT not triggered for low complexity."""
        cot = CoTReasoningModule(complexity_threshold=TaskComplexity.MEDIUM)

        should_use, _ = cot.should_use_cot('Print hello')

        assert not should_use

    def test_should_use_cot_high_complexity(self):
        """Test CoT triggered for high complexity."""
        cot = CoTReasoningModule(complexity_threshold=TaskComplexity.MEDIUM)

        should_use, _ = cot.should_use_cot(
            'First find all Python files, then analyze imports, '
            'identify circular dependencies, and suggest fixes'
        )

        assert should_use

    def test_should_use_cot_after_failures(self):
        """Test CoT forced after multiple failures."""
        cot = CoTReasoningModule(complexity_threshold=TaskComplexity.HIGH)

        # Low complexity task but multiple failures
        should_use, _ = cot.should_use_cot('Edit file.txt', recent_failures=3)

        assert should_use

    def test_should_use_cot_forced(self):
        """Test CoT when forced."""
        cot = CoTReasoningModule(complexity_threshold=TaskComplexity.VERY_HIGH)

        should_use, _ = cot.should_use_cot('Simple task', force=True)

        assert should_use

    def test_should_use_cot_threshold_low(self):
        """Test CoT with LOW threshold triggers more often."""
        cot = CoTReasoningModule(complexity_threshold=TaskComplexity.LOW)

        should_use, _ = cot.should_use_cot('Edit a file and run a test')

        assert should_use

    def test_should_use_cot_threshold_very_high(self):
        """Test CoT with VERY_HIGH threshold triggers rarely."""
        cot = CoTReasoningModule(complexity_threshold=TaskComplexity.VERY_HIGH)

        should_use, _ = cot.should_use_cot('Find and edit multiple files')

        # Should not trigger unless extremely complex
        assert not should_use


class TestThoughtQualityValidation:
    """Tests for thought quality validation."""

    def test_validate_thought_quality_good(self):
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

    def test_validate_thought_quality_poor(self):
        """Test validation of poor quality thought."""
        cot = CoTReasoningModule()

        thought = "I'll do it"

        result = cot.validate_thought_quality(thought)

        assert not result.is_valid
        assert result.confidence_score < 0.6
        assert len(result.issues) > 0

    def test_validate_thought_missing_required_elements(self):
        """Test validation with missing required elements."""
        cot = CoTReasoningModule()

        thought = "I'll search for files and edit them"
        required = ['backup strategy', 'validation plan']

        result = cot.validate_thought_quality(thought, required_elements=required)

        assert not result.is_valid
        assert len(result.issues) >= 2  # Missing both required elements

    def test_validate_thought_no_structure(self):
        """Test validation of thought without structure."""
        cot = CoTReasoningModule()

        thought = (
            'I am going to edit the file now and hope it works out correctly '
            'without any issues or problems that might occur during the process'
        )

        result = cot.validate_thought_quality(thought)

        # Should have structure issue even if confidence >= 0.6
        assert any('structure' in issue.lower() for issue in result.issues)

    def test_validate_thought_no_conclusion(self):
        """Test validation of thought without conclusion."""
        cot = CoTReasoningModule()

        thought = """
        First I need to find the file.
        Then I need to check if it exists.
        After that I need to look at its contents.
        """

        result = cot.validate_thought_quality(thought)

        # Should have issue about missing conclusion
        assert any('conclusion' in issue.lower() or 'decision' in issue.lower() for issue in result.issues)

    def test_validate_thought_with_required_elements_present(self):
        """Test validation passes when required elements are present."""
        cot = CoTReasoningModule()

        thought = """
        Step 1: Backup strategy - I'll create a backup before editing.
        Step 2: Validation plan - I'll run tests after changes.
        Step 3: Execute the edit.
        Therefore, I will proceed with the backup first.
        """
        required = ['backup strategy', 'validation plan']

        result = cot.validate_thought_quality(thought, required_elements=required)

        assert result.is_valid
        assert result.confidence_score > 0.8


class TestReasoningStepExtraction:
    """Tests for extracting structured steps from thoughts."""

    def test_extract_reasoning_steps_structured(self):
        """Test extraction of well-structured steps."""
        cot = CoTReasoningModule()

        thought = """
        Step 1: Analyze the problem - need to fix syntax error
        Step 2: Locate the file causing the error
        Step 3: Fix the error by adding missing quote
        """

        steps = cot.extract_reasoning_steps(thought)

        assert len(steps) >= 3
        assert all(step.step_number > 0 for step in steps)
        assert all(len(step.reasoning) > 0 for step in steps)

    def test_extract_reasoning_steps_unstructured(self):
        """Test extraction from unstructured thought."""
        cot = CoTReasoningModule()

        thought = 'I need to find the file and then edit it'

        steps = cot.extract_reasoning_steps(thought)

        # Should create at least one step
        assert len(steps) >= 1
        assert steps[0].reasoning == thought

    def test_extract_reasoning_steps_with_markers(self):
        """Test extraction with various step markers."""
        cot = CoTReasoningModule()

        thought = """
        First, I'll search the directory
        Next, I'll open the file
        Then, I'll make the edits
        Finally, I'll test the changes
        """

        steps = cot.extract_reasoning_steps(thought)

        assert len(steps) >= 4


class TestComplexityIndicators:
    """Tests for ComplexityIndicators dataclass."""

    def test_complexity_indicators_to_list_empty(self):
        """Test conversion of empty indicators to list."""
        indicators = ComplexityIndicators()

        indicator_list = indicators.to_list()

        assert len(indicator_list) == 0

    def test_complexity_indicators_to_list_with_values(self):
        """Test conversion of indicators with values to list."""
        indicators = ComplexityIndicators(
            multi_step_required=True, recent_failures=2, unclear_requirements=True
        )

        indicator_list = indicators.to_list()

        assert len(indicator_list) == 3
        assert any('multi-step' in ind.lower() for ind in indicator_list)
        assert any('failures' in ind.lower() for ind in indicator_list)

    def test_complexity_indicators_all_true(self):
        """Test all indicators set to True."""
        indicators = ComplexityIndicators(
            multi_step_required=True,
            requires_file_search=True,
            recent_failures=3,
            nested_conditions=True,
            external_dependencies=True,
            unclear_requirements=True,
        )

        indicator_list = indicators.to_list()

        assert len(indicator_list) == 6


class TestCoTReasoningModuleConfiguration:
    """Tests for CoT module configuration."""

    def test_default_configuration(self):
        """Test default configuration values."""
        cot = CoTReasoningModule()

        assert cot.complexity_threshold == TaskComplexity.MEDIUM
        assert cot.require_validation is True

    def test_custom_threshold(self):
        """Test custom complexity threshold."""
        cot = CoTReasoningModule(complexity_threshold=TaskComplexity.HIGH)

        assert cot.complexity_threshold == TaskComplexity.HIGH

    def test_validation_disabled(self):
        """Test disabling validation."""
        cot = CoTReasoningModule(require_validation=False)

        assert cot.require_validation is False
