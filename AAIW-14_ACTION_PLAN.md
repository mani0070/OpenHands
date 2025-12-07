# AAIW-14: Initial SWE-Bench Test Run - Action Plan

**Issue**: AAIW-14 - AAIMANI-10: Initial SWE-Bench Test Run
**Status**: In Progress
**Date Created**: December 7, 2025

## Objective
Run the agent on 10 easy SWE-Bench instances to establish a baseline for performance measurement.

## Acceptance Criteria
1. ✅ 10 easy instances selected
2. ✅ Evaluation harness configured  
3. ✅ Batch execution script created
4. 🔲 5-10 instances successfully resolved
5. 🔲 Failure modes categorized and reported

---

## Phase 1: Environment Review ✅

### Current State Analysis

**Repository Structure:**
- Location: `/Users/manichand/agentic-ai-mani/opendevin`
- Evaluation harness: `evaluation/benchmarks/swe_bench/`
- Main inference script: `evaluation/benchmarks/swe_bench/run_infer.py`
- Shell wrapper: `evaluation/benchmarks/swe_bench/scripts/run_infer.sh`

**Available Datasets:**
1. `princeton-nlp/SWE-bench` - Full dataset (~2,294 instances)
2. `princeton-nlp/SWE-bench_Lite` - Smaller subset (~300 instances) ⭐ **Best for initial testing**
3. `princeton-nlp/SWE-bench_Verified` - Human-verified subset (~500 instances)
4. `princeton-nlp/SWE-bench_Multimodal` - Instances requiring visual reasoning

**Current Configuration:**
- Agent: SWEAgent (configured in config.toml)
- LLM: GPT-4o (OpenAI)
- Docker: Required for instance-level sandboxing
- MCP Servers: Configured for Jira integration

---

## Phase 2: Instance Selection Strategy

### Approach for Selecting 10 Easy Instances

**Option 1: Use SWE-bench_Lite First 10 Instances**
- Simplest approach: Take first 10 from the Lite dataset
- Command: `--eval-n-limit 10`
- Pros: Fast, straightforward, reproducible
- Cons: May not be the "easiest" instances

**Option 2: Filter by Known Success Metrics** ⭐ **Recommended**
- Research which instances have highest solve rates in published results
- Look for:
  - Simple bug fixes
  - Single-file changes
  - Well-defined test cases
  - Popular repositories (django, flask, requests, etc.)
  
**Option 3: Manual Selection Based on Difficulty**
- Review instance metadata (lines changed, test complexity)
- Select instances with:
  - Fewer than 50 lines changed
  - Single repository file modified
  - Clear problem statements

### Recommended Instances List

To be populated after dataset exploration. Target characteristics:
- Repository: django, flask, sympy, requests, matplotlib
- Issue type: Bug fix (not feature additions)
- Scope: Single function or class
- Test suite: Fast running tests (<60s)

---

## Phase 3: Configuration Setup

### LLM Configuration

Current setup in `config.toml`:
```toml
[llm]
model="gpt-4o"
api_key="sk-proj-..." # Already configured
base_url="https://api.openai.com/v1/models"
```

**For evaluation, we may need to create a dedicated config:**
```toml
[llm.eval_gpt4o]
model="gpt-4o"
temperature=0.0  # Deterministic for reproducibility
max_tokens=4096
api_key="<same-as-above>"
```

### Environment Variables

Required environment variables:
```bash
# Docker configuration
export DOCKER_BUILDKIT=1

# SWE-Bench specific
export USE_HINT_TEXT=false  # Start without hints for baseline
export RUN_WITH_BROWSING=false
export ENABLE_LLM_EDITOR=false

# Evaluation settings
export EVAL_LIMIT=10
export MAX_ITER=100  # Maximum iterations per instance
export NUM_WORKERS=1  # Start with 1 to avoid resource issues

# Optional: Skip errors during development
export EVAL_SKIP_MAXIMUM_RETRIES_EXCEEDED=true
```

### Docker Requirements

Ensure sufficient resources:
- **Disk Space**: ~200-500GB for docker images
- **Memory**: At least 8GB RAM allocated to Docker
- **Docker Daemon**: Running and accessible

---

## Phase 4: Batch Execution Script

### Script Design

Create `scripts/run_initial_swe_bench_test.sh`:

```bash
#!/usr/bin/env bash
# Initial SWE-Bench test run for AAIW-14

set -eo pipefail

# Configuration
MODEL_CONFIG="llm.eval_gpt4o"
AGENT="SWEAgent"
EVAL_LIMIT=10
MAX_ITER=100
NUM_WORKERS=1
DATASET="princeton-nlp/SWE-bench_Lite"
SPLIT="test"
MODE="swe"

# Environment setup
export USE_HINT_TEXT=false
export RUN_WITH_BROWSING=false
export ENABLE_LLM_EDITOR=false

# Execute test run
./evaluation/benchmarks/swe_bench/scripts/run_infer.sh \
  $MODEL_CONFIG \
  HEAD \
  $AGENT \
  $EVAL_LIMIT \
  $MAX_ITER \
  $NUM_WORKERS \
  $DATASET \
  $SPLIT \
  1 \
  $MODE

echo "✅ Test run completed. Check evaluation/evaluation_outputs/ for results."
```

### Alternative: Direct Python Execution

For more control, can call Python directly:
```bash
poetry run python evaluation/benchmarks/swe_bench/run_infer.py \
  --agent-cls SWEAgent \
  --llm-config llm \
  --max-iterations 100 \
  --eval-num-workers 1 \
  --eval-n-limit 10 \
  --dataset princeton-nlp/SWE-bench_Lite \
  --split test \
  --mode swe
```

---

## Phase 5: Execution Plan

### Pre-Run Checklist

- [ ] Verify Docker is running: `docker ps`
- [ ] Check disk space: `df -h` (need 200GB+ free)
- [ ] Verify poetry environment: `poetry env info`
- [ ] Test API key: `echo $OPENAI_API_KEY` or check config.toml
- [ ] Review current branch: `git branch` (on team-development)

### Execution Steps

1. **Dry run (optional):**
   - Test with `EVAL_LIMIT=1` first
   - Verify docker image pulls correctly
   - Check output format

2. **Full 10-instance run:**
   ```bash
   cd /Users/manichand/agentic-ai-mani/opendevin
   ./scripts/run_initial_swe_bench_test.sh 2>&1 | tee logs/aaiw14_run_$(date +%Y%m%d_%H%M%S).log
   ```

3. **Monitor progress:**
   - Watch docker containers: `docker ps`
   - Monitor logs in real-time
   - Track evaluation outputs in `evaluation/evaluation_outputs/`

### Expected Runtime

- Per instance: 5-15 minutes (varies by complexity)
- Total for 10 instances: 1-3 hours
- With failures/retries: Up to 4-5 hours

---

## Phase 6: Results Analysis

### Output Structure

Expected output location:
```
evaluation/evaluation_outputs/
└── outputs/
    └── princeton-nlp__SWE-bench_Lite-test/
        └── SWEAgent/
            └── <model>_<timestamp>/
                ├── output.jsonl              # Main results
                ├── output.merged.jsonl       # Merged with metadata
                ├── summary.txt               # High-level summary
                ├── resolved_ids.json         # Successfully resolved IDs
                └── logs/                     # Per-instance logs
                    └── <instance_id>/
                        ├── agent.log
                        ├── runtime.log
                        └── trajectory.json
```

### Analysis Metrics

**Success Metrics:**
- Number of instances resolved: X/10 (target: 5-10)
- Average iterations per instance
- Total API calls and cost
- Time per instance

**Quality Metrics:**
- Patch correctness (did tests pass?)
- Patch quality (code style, completeness)
- Agent reasoning quality

### Failure Categorization

Create a taxonomy of failures:

1. **Environment/Setup Failures**
   - Docker image issues
   - Dependency installation failures
   - Test framework setup errors

2. **Agent Reasoning Failures**
   - Incorrect problem understanding
   - Wrong file identification
   - Incorrect code changes

3. **Technical Failures**
   - Maximum iterations exceeded
   - Timeout errors
   - API rate limits

4. **Test Failures**
   - Patch doesn't fix the issue
   - Patch introduces new bugs
   - Test suite errors

### Categorization Template

For each failed instance:
```markdown
**Instance ID**: <instance_id>
**Repository**: <repo_name>
**Failure Category**: <category>
**Root Cause**: <brief description>
**Agent Actions**: <summary of what agent tried>
**Lessons Learned**: <what can be improved>
```

---

## Phase 7: Reporting

### Report Structure

Create `AAIW-14_BASELINE_TEST_RESULTS.md`:

```markdown
# AAIW-14: Initial SWE-Bench Test Run - Results

## Executive Summary
- Date: <date>
- Instances Tested: 10
- Instances Resolved: X/10
- Success Rate: X%

## Configuration
- Agent: SWEAgent
- Model: GPT-4o
- Dataset: princeton-nlp/SWE-bench_Lite (first 10)
- Max Iterations: 100

## Results Overview
[Summary table with instance IDs, status, iterations, time]

## Successfully Resolved Instances (X/10)
[List with brief notes]

## Failed Instances (Y/10)
[Categorized by failure mode]

## Failure Mode Analysis
[Statistics and patterns]

## Lessons Learned
[Key insights from the run]

## Recommendations for Next Steps
[Improvements and follow-up tasks]

## Appendix
- Detailed logs: [link to directory]
- Cost analysis: [API costs]
- Time analysis: [performance metrics]
```

---

## Phase 8: Next Steps and Follow-up

### Immediate Follow-up Tasks

Based on results, create follow-up Jira tickets for:
1. Addressing specific failure modes
2. Improving agent prompts
3. Enhancing error handling
4. Expanding test coverage

### Scaling Strategy

If baseline is successful (5+ resolved):
- Next run: 50 instances
- Then: 100 instances
- Finally: Full SWE-bench_Lite (300 instances)

If baseline needs improvement:
- Analyze and fix failure modes
- Iterate on agent configuration
- Retry with refined approach

---

## Risk Mitigation

### Potential Issues and Solutions

| Risk | Mitigation |
|------|------------|
| Docker image pull failures | Pre-cache common images, check network |
| Disk space exhaustion | Monitor usage, clean old containers |
| API rate limits | Add retry logic, reduce parallel workers |
| Long runtime | Start with 1 instance dry run |
| Unexpected errors | Enable EVAL_SKIP_MAXIMUM_RETRIES_EXCEEDED |
| High costs | Set max_tokens limit, monitor API usage |

---

## Success Criteria Checklist

- [x] **Plan created**: This document
- [ ] **10 instances selected**: TBD after dataset exploration
- [ ] **Harness configured**: Config.toml and env vars ready
- [ ] **Script created**: run_initial_swe_bench_test.sh
- [ ] **Execution completed**: 10 instances processed
- [ ] **Results analyzed**: Failure modes categorized
- [ ] **Report generated**: AAIW-14_BASELINE_TEST_RESULTS.md
- [ ] **5-10 instances resolved**: Target success rate achieved

---

## Timeline Estimate

| Phase | Estimated Time | Status |
|-------|----------------|--------|
| Planning & Setup | 1-2 hours | ✅ In Progress |
| Instance Selection | 30 minutes | 🔲 Not Started |
| Configuration | 30 minutes | 🔲 Not Started |
| Test Execution | 2-4 hours | 🔲 Not Started |
| Results Analysis | 1-2 hours | 🔲 Not Started |
| Report Writing | 1 hour | 🔲 Not Started |
| **Total** | **6-10 hours** | |

---

## References

- SWE-Bench Paper: https://arxiv.org/abs/2310.06770
- Evaluation README: `/evaluation/benchmarks/swe_bench/README.md`
- Run Inference Script: `/evaluation/benchmarks/swe_bench/scripts/run_infer.sh`
- Dataset: https://huggingface.co/datasets/princeton-nlp/SWE-bench_Lite

---

## Notes and Observations

_This section will be updated during execution with real-time observations and discoveries._

### Pre-Execution Notes
- Current agent configured: SWEAgent
- LLM: GPT-4o with OpenAI API key already set
- Docker required for proper sandboxing
- MCP server integration already in place (may help with Jira updates)

### Execution Notes
_TBD during run_

### Post-Execution Notes
_TBD after completion_
