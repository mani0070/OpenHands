# AAIW-19: Chain-of-Thought Reasoning - Quick Start Guide

## What is CoT Reasoning?

Chain-of-Thought (CoT) reasoning enables the SWEAgent to break down complex tasks into step-by-step thought processes before taking actions. This improves task success rates by 10%+ for complex software engineering tasks.

## Quick Start

### Using CoT Automatically

CoT reasoning activates automatically when:
- Task complexity is HIGH or VERY_HIGH
- Agent has 2+ consecutive failures
- Task requires multi-step coordination

**No configuration needed!** Just use the agent normally.

### Using the `think` Tool

Manually trigger structured reasoning:

```python
# Before a complex operation
think "I need to:
1. Search for all files using the old API
2. Map each usage to the new API equivalent
3. Test each change incrementally
4. Handle backward compatibility"

# Then take action
search "import old_api"
```

### Example Scenarios

#### Scenario 1: Complex Refactoring
```python
# CoT automatically activates for this complex task
User: "Refactor the authentication system to use OAuth2"

Agent: think "Breaking down this refactoring:
1. Understand current auth implementation
2. Identify all auth-related files
3. Design OAuth2 integration approach
4. Implement changes incrementally
5. Update tests and documentation"

Agent: find_file "auth"
```

#### Scenario 2: After Errors
```python
# After 2 failures, CoT activates
User: "Fix the failing test"

Agent: think "Previous attempts failed. Let me analyze:
- Failure 1: Missing import - added but test still fails
- Failure 2: Wrong test data format
- Root cause: Test expects dict, code returns list
- Solution: Fix the code to return dict"

Agent: edit test_module.py
```

#### Scenario 3: Unclear Requirements
```python
User: "Make the app faster"

Agent: think "Requirements are unclear. Let me clarify:
- What is 'faster'? Load time? Response time? Build time?
- Which part? Frontend? Backend? Database?
- Current baseline performance unknown
- Need to: 1) Profile current performance, 2) Identify bottlenecks, 3) Optimize"

Agent: str_replace "# First, let's add performance profiling"
```

## Viewing Metrics

When the agent completes its work, you'll see metrics:

```
CoT Metrics Summary:
  Usage: 45.0% of tasks used CoT
  CoT Performance: 82.5% success rate
  Baseline Performance: 65.0% success rate
  Improvement: +17.5 percentage points ✅
```

## Best Practices

### DO ✅
- Let CoT activate automatically for complex tasks
- Use `think` when you need to show reasoning
- Break down complex problems into steps
- Document assumptions and uncertainties
- Validate intermediate results

### DON'T ❌
- Don't force CoT for simple tasks
- Don't skip thinking for complex tasks
- Don't ignore failure patterns
- Don't make assumptions without documenting
- Don't rush into actions without planning

## Troubleshooting

### "CoT not activating when I expect it"
- Check task complexity - may be assessed as LOW/MEDIUM
- Try explicit `think` command
- Check failure count (needs 2+ failures)

### "Agent using CoT too often"
- This is expected for complex codebases
- 30-50% activation rate is normal
- Simple tasks won't trigger CoT

### "Metrics show no improvement"
- Need more data - run more tasks
- Check if tasks are actually complex enough
- Baseline comparison requires both CoT and non-CoT tasks

## Advanced Usage

### Custom Complexity Threshold
```python
from openhands.cot.cot_reasoning import CoTReasoningModule, TaskComplexity

# Lower threshold = more CoT usage
cot = CoTReasoningModule(complexity_threshold=TaskComplexity.MEDIUM)
```

### Forcing CoT
```python
# In your code
should_use, reason = cot.should_use_cot(task, recent_failures=[], force_cot=True)
```

### Accessing Metrics
```python
# Check current performance
summary = agent.cot_metrics.get_summary()
print(f"Improvement: {summary['improvement']['percentage']}%")

# Validate criteria
if agent.cot_metrics.meets_acceptance_criteria():
    print("✅ Success rate improved by >=10%")
```

## Learn More

- **Full Documentation**: See `AAIW-19_IMPLEMENTATION_SUMMARY.md`
- **Source Code**: `openhands/cot/cot_reasoning.py`
- **Tests**: `tests/unit/cot/test_cot_reasoning.py`
- **Templates**: `openhands/agenthub/swe_agent/prompts/cot_*.j2`

## Support

For issues or questions:
1. Check the full implementation summary
2. Review test examples for usage patterns
3. Examine the system prompt for guidance
4. File a Jira ticket with "CoT" in the title

---

**Status**: Production Ready ✅  
**Version**: 1.0  
**Date**: January 2025
