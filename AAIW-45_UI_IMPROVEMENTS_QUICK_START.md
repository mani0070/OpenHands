# AAIW-45: UI Improvements Quick Start Guide

## What Was Implemented

Enhanced the workflow tab UI with real-time status indicators, tool visibility, agent information, and workflow memory states.

## Quick Test (5 Minutes)

### Prerequisites
```bash
cd /Users/manichand/agentic-ai-mani/opendevin
```

### Step 1: Verify Tests Pass
```bash
poetry run pytest tests/unit/tools/test_workflow_control.py \
  tests/unit/controller/test_langgraph_tool_filtering.py \
  tests/integration/test_workflow_control_smoke.py -v --tb=short
```

**Expected**: 37/37 tests passing

### Step 2: Build Frontend
```bash
cd frontend
npm run build
```

### Step 3: Rebuild Docker
```bash
cd ..
docker compose build openhands
docker compose up -d
```

### Step 4: Access UI
1. Open browser: http://localhost:3000
2. Start a new conversation
3. Click the **Workflow** tab (circuit icon 🔌)

## New UI Features to Test

### 1. Enhanced Header
**Look for**:
- Current phase name (e.g., "planning", "coding")
- Agent info below phase: "Agent: planner_agent • Software Planner"

### 2. Human Input Alert
**How to trigger**:
- Agent calls `workflow_control(action='human_input', message='...')`

**Look for**:
- Yellow banner at top: ⚠️ "Human Input Required"
- Message: "The workflow is waiting for your response to continue."

### 3. Phase Failure Detection
**How to trigger**:
- Agent calls `workflow_control(action='fail', message='...')`

**Look for**:
- Red phase card with ✗ icon
- Status: "Failed - Needs Attention"

### 4. Tool Availability Display
**Look for** (under current phase card):
- "Available Tools:" label
- Blue pills showing: `execute_bash`, `str_replace_editor`, `workflow_control`
- Only visible for CURRENT phase

### 5. Agent Info Panel
**Look for** (purple panel):
- 🤖 "Current Agent: {name}"
- Role description
- All configured tools listed
- Active tools marked with ✓
- Inactive tools dimmed (gray)

### 6. Workflow Memory Panel
**Look for** (at bottom):
- 🔍 "Workflow Memory (Debug)"
- Grid of flags: `planning_complete: ✓`, `needs_input: ✗`, etc.
- Green ✓ for true, Gray ✗ for false

## Visual Verification Checklist

### Color Coding
- [ ] Blue border/background: Current phase
- [ ] Green border/background: Completed phases
- [ ] Red border/background: Failed phases
- [ ] Purple panel: Agent information
- [ ] Yellow banner: Human input alert
- [ ] Gray border/background: Pending phases

### Status Indicators
- [ ] Pulsing blue dot on current phase
- [ ] ✓ checkmark on completed phases
- [ ] ✗ cross on failed phases
- [ ] Number badges on pending phases

### Information Display
- [ ] Agent name and role in header
- [ ] Tool pills under current phase
- [ ] Agent panel shows all tools
- [ ] Memory flags update correctly

## API Testing

### Manual API Call
```bash
# Replace {conversation_id} with actual ID
curl http://localhost:3000/api/conversations/{conversation_id}/workflow | jq
```

**Expected Response** (example):
```json
{
  "workflow_enabled": true,
  "workflow_name": "SDLC Workflow",
  "current_state": "coding",
  "completed_states": ["planning"],
  "all_states": ["planning", "coding", "testing", "review", "deployment"],
  "workflow_memory": {
    "planning_complete": true,
    "needs_input": false
  },
  "current_phase_tools": [
    "execute_bash",
    "str_replace_editor",
    "workflow_control"
  ],
  "current_agent": {
    "name": "coder_agent",
    "role": "Software Engineer",
    "tools": ["execute_bash", "str_replace_editor", "workflow_control"]
  },
  "workflow_config": { ... }
}
```

## Common Issues

### Issue 1: UI Not Updating
**Symptom**: Workflow tab shows old data
**Solution**: Wait 5 seconds (polling interval) or refresh page

### Issue 2: New Fields Missing
**Symptom**: Agent info or tools not showing
**Solution**:
- Check conversation uses LangGraphController
- Verify workflow YAML is loaded correctly
- Check browser console for errors

### Issue 3: Build Errors
**Symptom**: Frontend build fails
**Solution**:
```bash
cd frontend
rm -rf node_modules package-lock.json
npm install
npm run build
```

### Issue 4: Docker Not Reflecting Changes
**Symptom**: UI looks the same after rebuild
**Solution**:
```bash
docker compose down
docker compose build --no-cache openhands
docker compose up -d
```

## Full Integration Test Scenario

### Scenario: Complete Planning Phase

1. **Start conversation** with workflow enabled
2. **Observe Workflow Tab**:
   - Current phase: "planning"
   - Status: Blue border, pulsing indicator
   - Available tools: `search_codebase`, `think`, `finish`
   - Agent: "planner_agent • Software Planner"

3. **Agent completes planning**:
   ```python
   workflow_control(action='complete', message='Planning finished')
   ```

4. **Verify UI Updates** (within 5 seconds):
   - Planning card: Green border, ✓ checkmark
   - Coding card: Blue border, pulsing indicator
   - Current phase: "coding"
   - Available tools: `execute_bash`, `str_replace_editor`, `workflow_control`
   - Agent: "coder_agent • Software Engineer"
   - Memory: `planning_complete: ✓`

5. **Trigger human input**:
   ```python
   workflow_control(action='human_input', message='Should I use async/await?')
   ```

6. **Verify Alert Appears**:
   - Yellow banner at top
   - ⚠️ "Human Input Required"
   - Memory: `needs_input: ✓`

7. **User responds** in chat

8. **Verify Alert Clears**:
   - Yellow banner disappears
   - Memory: `needs_input: ✗`

## Files to Inspect

If issues occur, check these files:

### Backend
```bash
# API endpoint
cat openhands/server/routes/conversation.py | grep -A 50 "def get_workflow_state"

# Controller
cat openhands/controller/langgraph_controller.py | grep -A 10 "workflow_memory"
```

### Frontend
```bash
# Workflow tab component
cat frontend/src/routes/workflow-tab.tsx | grep -A 20 "interface WorkflowState"
```

### Logs
```bash
# Backend logs
docker compose logs -f openhands | grep -i "workflow"

# Frontend build logs
cd frontend && npm run build
```

## Success Criteria

- ✅ All 37 tests passing
- ✅ Frontend builds without errors
- ✅ Docker container starts successfully
- ✅ Workflow tab renders all new UI elements
- ✅ API returns new fields (workflow_memory, current_phase_tools, current_agent)
- ✅ Status colors display correctly
- ✅ Tool lists populate
- ✅ Agent info shows in header and panel

## Next Steps After Verification

1. **Test with Real Workflow**:
   - Run full SDLC workflow (planning → coding → testing → review → deployment)
   - Verify all phase transitions update UI correctly
   - Test failure scenarios

2. **Gather Feedback**:
   - Share with team for UX feedback
   - Note any confusing elements
   - Identify missing information

3. **Performance Testing**:
   - Monitor polling overhead
   - Check render performance with long tool lists
   - Test with 10+ phases

4. **Documentation**:
   - Update user guide with new features
   - Add screenshots to documentation
   - Create video demo

## Rollback Plan

If critical issues found:

```bash
# Revert backend changes
cd /path/to/opendevin
git diff openhands/server/routes/conversation.py
git checkout openhands/server/routes/conversation.py

# Revert frontend changes
git diff frontend/src/routes/workflow-tab.tsx
git checkout frontend/src/routes/workflow-tab.tsx

# Rebuild
cd frontend && npm run build
cd .. && docker compose build openhands && docker compose up -d
```

## Support

**Tests Failing?** Check:
- Python version: 3.12.11
- pytest version: 8.4.1
- All dependencies installed: `poetry install`

**UI Not Showing?** Check:
- Browser console for errors
- Network tab for API call to `/workflow`
- Response includes new fields

**Docker Issues?** Check:
- Port 3000 not in use: `lsof -i :3000`
- Logs: `docker compose logs -f openhands`
- Restart: `docker compose restart openhands`

## Related Documentation

- `AAIW-45_UI_IMPROVEMENTS_SUMMARY.md` - Full implementation details
- `AAIW-41_WORKFLOW_TAB_SUMMARY.md` - Original workflow tab
- `AAIW-45_VALIDATION_SUMMARY.md` - E2E smoke tests

---

**Status**: ✅ Implementation Complete
**Last Updated**: December 10, 2025
**Test Status**: 37/37 passing
