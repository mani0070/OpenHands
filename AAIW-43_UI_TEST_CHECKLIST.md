# UI Testing Checklist - StateGraphController

## ✅ Quick Test (5 minutes)

### Step 1: Enable StateGraphController
```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# IMPORTANT: Disable workflow to use StateGraphController
unset WORKFLOW_PATH

# StateGraphController is now DEFAULT (no need to set flags)
# But you can explicitly enable if needed:
# export AGENT__USE_STATEGRAPH_CONTROLLER=true
# export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100

# Rebuild and restart to use new defaults
docker compose build
docker compose restart
```

### Step 2: Open UI
Open browser: http://localhost:3000

### Step 3: Test Simple Task
In UI input box, type:
```
Create a file called hello.py that prints "Hello from StateGraph!"
```

### Step 4: Verify
- [ ] File is created
- [ ] Task completes successfully
- [ ] No errors shown in UI

### Step 5: Check Logs
```bash
docker compose logs | grep -i "controllerfactory\|stategraph"
```
Expected: `[ControllerFactory] Using StateGraphController for session...`

**Note**: If you see `"Using LangGraph controller with workflow"`, the workflow is still active - go back to Step 1 and unset WORKFLOW_PATH

---

## ✅ Full Test Suite (30 minutes)

### Test 1: Basic Operations
- [ ] Create file
- [ ] Edit file
- [ ] Read file
- [ ] Delete file

### Test 2: Code Execution
- [ ] Run Python code
- [ ] Run bash command
- [ ] Handle syntax error

### Test 3: Module Integration
- [ ] Reflection triggers on error (check logs: `grep reflection`)
- [ ] Stuck detection works (give impossible task)
- [ ] Trajectory logged (check `logs/trajectories.db`)

### Test 4: A/B Testing
```bash
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=50
docker compose restart
```
- [ ] Open UI 10 times (new session each time)
- [ ] Check logs: ~5 StateGraph, ~5 AgentController

### Test 5: Performance
- [ ] Compare execution time for same task
- [ ] Generate metrics report:
```bash
python -c "from openhands.controller.controller_monitoring import get_controller_monitor; get_controller_monitor().print_comparison_report()"
```

---

## ✅ Rollback Test

### Test Emergency Rollback
```bash
export AGENT__USE_STATEGRAPH_CONTROLLER=false
docker compose restart
```
- [ ] UI still works
- [ ] Logs show: `Using AgentController`

---

## ✅ Visual Verification

### What to Look For in UI:
- [ ] **Response Time**: Similar to before
- [ ] **Error Messages**: None or same as before
- [ ] **File Operations**: All working
- [ ] **Code Execution**: No issues
- [ ] **Multi-turn Conversation**: Works smoothly

### What to Look For in Logs:
- [ ] `[ControllerFactory] Using StateGraphController`
- [ ] `[StateGraph] Controller initialized`
- [ ] `[StateGraph] Action node` (during execution)
- [ ] `[StateGraph] Reflection node` (on errors)
- [ ] No errors or fallback messages

---

## ✅ Quick Commands

```bash
# Use default (StateGraphController is now default)
unset WORKFLOW_PATH
docker compose build
docker compose restart

# Test 50/50 A/B testing
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=50
docker compose restart

# Switch to AgentController (opt-out)
export AGENT__USE_STATEGRAPH_CONTROLLER=false
docker compose restart

# Switch to LangGraphController (SDLC workflow)
export WORKFLOW_PATH="./workflows/sdlc.yaml"
docker compose restart

# Watch logs
docker compose logs -f | grep -i "controllerfactory\|stategraph"

# Check metrics
python -c "from openhands.controller.controller_monitoring import get_controller_monitor; get_controller_monitor().print_comparison_report()"
```

---

## ✅ Success Criteria

Testing passes when:
- [ ] All UI features work
- [ ] No visible errors
- [ ] Logs show StateGraphController usage
- [ ] Performance is acceptable
- [ ] Rollback works instantly

---

**Status**: Ready to test ✅
**URL**: http://localhost:3000
**Time**: 5-30 minutes depending on depth
