# AAIW-43 Phase 5: UI Testing Guide

## Quick Start - Test StateGraphController in OpenHands UI

### Method 1: Enable Globally (Fastest)

**Step 1: Set Environment Variables**
```bash
cd /Users/manichand/agentic-ai-mani/opendevin

export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
```

**Step 2: Rebuild and Restart**
```bash
docker compose build
docker compose down
docker compose up -d
```

**Step 3: Open UI**
```
Open browser: http://localhost:3000
```

**Step 4: Verify in Logs**
```bash
# Watch for "Using StateGraphController"
docker compose logs -f | grep -i stategraph

# You should see:
# [ControllerFactory] Using StateGraphController for session abc123
# [StateGraph] Controller initialized for session abc123
```

---

### Method 2: Configuration File

**Step 1: Edit config.toml**
```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# Create or edit config.toml
cat > config.toml << 'EOF'
[agent]
use_stategraph_controller = true
stategraph_controller_rollout_percentage = 100
EOF
```

**Step 2: Restart**
```bash
docker compose restart
```

**Step 3: Test in UI**
Open http://localhost:3000 and start a conversation

---

## A/B Testing in UI

### Test 50/50 Split

**Step 1: Set 50% Rollout**
```bash
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=50
docker compose restart
```

**Step 2: Test Multiple Sessions**
1. Open http://localhost:3000
2. Start conversation → Note session ID from URL
3. Open incognito/private window
4. Start new conversation → Different session ID
5. Repeat 10-20 times

**Step 3: Check Distribution**
```bash
# Count controller usage
docker compose logs | grep "Using.*Controller" | sort | uniq -c

# Expected: ~50% StateGraph, ~50% Agent
# Example output:
#   5 Using AgentController for session...
#   5 Using StateGraphController for session...
```

---

## Visual Testing Checklist

### Test Scenario 1: Simple Task
**Controller**: StateGraphController (100%)

1. **Open UI**: http://localhost:3000
2. **Task**: "Create a hello.py file that prints 'Hello World'"
3. **Observe**:
   - ✅ File is created
   - ✅ No errors in UI
   - ✅ Task completes successfully
4. **Check Logs**:
   ```bash
   docker compose logs | grep -i stategraph | tail -20
   ```

### Test Scenario 2: Complex Task with Reflection
**Controller**: StateGraphController (100%)

1. **Task**: "Write a Python function to calculate fibonacci, but introduce a bug first, then fix it"
2. **Observe**:
   - ✅ Agent introduces bug
   - ✅ Agent detects error
   - ✅ Reflection triggers (check logs)
   - ✅ Agent fixes bug
3. **Check Logs**:
   ```bash
   docker compose logs | grep -i "reflection"
   # Should see: [StateGraph] Reflection node
   ```

### Test Scenario 3: Loop Detection
**Controller**: StateGraphController (100%)

1. **Task**: "Keep trying to read a file that doesn't exist"
2. **Observe**:
   - ✅ Agent tries multiple times
   - ✅ Stuck detection triggers
   - ✅ Agent recovers or stops gracefully
3. **Check Logs**:
   ```bash
   docker compose logs | grep -i "stuck"
   # Should see: [StateGraph] Agent stuck in loop
   ```

---

## Compare StateGraph vs AgentController

### Side-by-Side Test

**Step 1: Test with AgentController**
```bash
export AGENT__USE_STATEGRAPH_CONTROLLER=false
docker compose restart
```

1. Open UI: http://localhost:3000
2. Task: "Create a function to sort a list"
3. Note: Time taken, iterations, result quality

**Step 2: Test with StateGraphController**
```bash
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
docker compose restart
```

1. Open UI: http://localhost:3000
2. Same task: "Create a function to sort a list"
3. Compare: Time, iterations, result

**Step 3: Review Metrics**
```bash
python -c "
from openhands.controller.controller_monitoring import get_controller_monitor
monitor = get_controller_monitor()
monitor.print_comparison_report()
"
```

---

## Monitoring in Real-Time

### Terminal 1: Watch Logs
```bash
cd /Users/manichand/agentic-ai-mani/opendevin
docker compose logs -f | grep -i "\[StateGraph\]\|\[ControllerFactory\]"
```

### Terminal 2: Monitor Metrics
```bash
# Watch metrics directory
watch -n 5 'ls -lh logs/controller_metrics/ | tail -10'
```

### Terminal 3: UI
Open http://localhost:3000 and interact

---

## Verify Module Integration

### Check Reflection Module
**Test**: Introduce error, verify reflection triggers

```bash
# In UI, give task that will fail:
Task: "Run: python nonexistent_file.py"

# Check logs:
docker compose logs | grep -i "reflection"
# Should see: [StateGraph] Reflection node
# Should see: reflection_count incremented
```

### Check FireAct Module
**Test**: Give complex task requiring exploration

```bash
# In UI:
Task: "Find the bug in this code and fix it" (provide buggy code)

# Check logs:
docker compose logs | grep -i "fireact"
# Should see: [StateGraph] FireAct exploration node
```

### Check Trajectory Logging
**Test**: Verify execution is logged to database

```bash
# After running a task in UI:
sqlite3 logs/trajectories.db "SELECT * FROM trajectories ORDER BY id DESC LIMIT 1;"

# Should show latest trajectory
```

---

## Debugging in UI

### Enable Debug Mode

**Step 1: Set Debug Flag**
```bash
export OPENHANDS_DEBUG=true
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
docker compose restart
```

**Step 2: Watch Detailed Logs**
```bash
docker compose logs -f
```

### Common Issues

#### Issue: StateGraphController Not Used

**Check**:
```bash
# Verify config
docker compose exec app python -c "
from openhands.core.config import load_openhands_config
config = load_openhands_config()
agent = config.get_agent_config()
print(f'Enabled: {agent.use_stategraph_controller}')
print(f'Rollout: {agent.stategraph_controller_rollout_percentage}%')
"
```

**Fix**:
```bash
# Ensure environment variables are set
env | grep AGENT__
# Should show:
# AGENT__USE_STATEGRAPH_CONTROLLER=true
# AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
```

#### Issue: Errors in UI

**Check Logs**:
```bash
docker compose logs | grep -i error | tail -50
```

**Check Fallback**:
```bash
docker compose logs | grep -i "falling back"
# If StateGraphController failed, should see:
# [ControllerFactory] Failed to create StateGraphController
# [ControllerFactory] Falling back to AgentController
```

---

## Performance Testing in UI

### Measure Response Time

**Test 1: Simple Task**
```bash
# Time the execution
Task: "Print hello world"
# Note: Start time → Completion time
```

**Test 2: Complex Task**
```bash
Task: "Create a web server with 5 endpoints"
# Note: Total time, iteration count
```

**Compare**:
```bash
python -c "
from openhands.controller.controller_monitoring import get_controller_monitor
report = get_controller_monitor().get_comparison_report()
print(f\"StateGraph avg: {report['controllers']['StateGraphController']['avg_duration']:.2f}s\")
print(f\"Agent avg: {report['controllers']['AgentController']['avg_duration']:.2f}s\")
"
```

---

## UI Feature Testing

### Test All UI Features with StateGraphController

1. **File Operations**
   - ✅ Create file
   - ✅ Edit file
   - ✅ Delete file
   - ✅ Read file

2. **Code Execution**
   - ✅ Run Python
   - ✅ Run bash commands
   - ✅ Handle errors

3. **Interactive Features**
   - ✅ Multi-turn conversation
   - ✅ File uploads
   - ✅ Code suggestions

4. **Advanced Features**
   - ✅ Reflection on errors
   - ✅ Stuck detection
   - ✅ Strategy adjustment

---

## Rollout Testing Plan

### Week 1: 5% Rollout
```bash
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=5
docker compose restart
```

**Test**:
- Run 100 sessions in UI
- ~5 should use StateGraphController
- Monitor for any errors

**Verify**:
```bash
docker compose logs | grep "Using.*Controller" | sort | uniq -c
```

### Week 2: 25% Rollout
```bash
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=25
```

**Test**: Same as Week 1, expect ~25% StateGraph

### Week 5: 100% Rollout
```bash
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
```

**Test**: All sessions use StateGraphController

---

## Automated UI Testing (Optional)

### Selenium Test Script
```python
# test_ui_stategraph.py
from selenium import webdriver
from selenium.webdriver.common.by import By
import time

def test_stategraph_in_ui():
    driver = webdriver.Chrome()

    # Open OpenHands UI
    driver.get("http://localhost:3000")
    time.sleep(2)

    # Find input and send task
    input_box = driver.find_element(By.ID, "user-input")
    input_box.send_keys("Create hello.py")

    # Submit
    submit = driver.find_element(By.ID, "send-button")
    submit.click()

    # Wait for completion
    time.sleep(10)

    # Verify file created
    # ... check UI for success message

    driver.quit()

if __name__ == "__main__":
    test_stategraph_in_ui()
```

---

## Quick Commands Reference

```bash
# Enable StateGraphController
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
docker compose restart

# Disable StateGraphController
export AGENT__USE_STATEGRAPH_CONTROLLER=false
docker compose restart

# 50/50 A/B test
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=50
docker compose restart

# Watch logs
docker compose logs -f | grep -i stategraph

# Check metrics
python -c "from openhands.controller.controller_monitoring import get_controller_monitor; get_controller_monitor().print_comparison_report()"

# Check config
docker compose exec app python -c "from openhands.core.config import load_openhands_config; config = load_openhands_config(); print(config.get_agent_config().use_stategraph_controller)"
```

---

## Success Criteria

UI testing is successful when:
- ✅ StateGraphController runs without errors
- ✅ All UI features work identically
- ✅ No performance degradation visible
- ✅ Logs show proper module integration
- ✅ Users cannot tell which controller is running

---

## Troubleshooting Quick Guide

| Symptom | Check | Fix |
|---------|-------|-----|
| Not using StateGraph | Environment vars | `export AGENT__USE_STATEGRAPH_CONTROLLER=true` |
| Errors in UI | Logs | `docker compose logs \| grep error` |
| Slow performance | Metrics | Generate comparison report |
| Can't tell which controller | Logs | `grep "Using.*Controller"` |

---

**Test Location**: http://localhost:3000
**Logs**: `docker compose logs -f`
**Metrics**: `logs/controller_metrics/`

**Ready to test!** 🚀
