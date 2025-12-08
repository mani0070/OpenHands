# AAIW-41: Workflow Tab Quick Start Guide

## Overview
The Workflow tab provides a visual interface for tracking SDLC workflow progression in OpenDevin conversations.

## Accessing the Workflow Tab

1. **Start OpenDevin**:
   ```bash
   cd /Users/manichand/agentic-ai-mani/opendevin
   docker-compose up -d
   ```

2. **Open in Browser**:
   Navigate to http://localhost:3000

3. **Start a Conversation**:
   - Create a new conversation
   - Ensure LangGraphController is active (workflow_path configured in config.toml)

4. **Open Workflow Tab**:
   - Look for the circuit icon (⚡) in the tab bar (right side of screen)
   - Click the icon to switch to Workflow view

## What You'll See

### Workflow Header
- **Workflow Name**: "SDLC Workflow"
- **Current Phase**: Shows which phase is active (e.g., "planning", "coding")

### Progress Bar
- Visual indicator of overall completion
- Shows "X of Y phases" text
- Updates as workflow progresses

### Phase Cards
Each workflow phase is displayed as a card showing:

#### Current Phase (Blue)
- Blue border and background
- Pulsing blue dot indicator
- "Active" badge
- Step number in blue circle

#### Completed Phases (Green)
- Green border and background
- Checkmark (✓) instead of number
- "Completed" status text

#### Pending Phases (Gray)
- Gray border and background
- Step number in gray circle
- "Pending" status text

### Phase Emojis
- 📋 **Planning**: Requirements gathering and task breakdown
- 💻 **Coding**: Implementation and development
- 🧪 **Testing**: Quality assurance and validation
- 👀 **Review**: Code review and approval
- 🚀 **Deployment**: Release and deployment

### Configuration Panel
- Shows workflow structure
- Lists agents assigned to each phase
- Displays transition paths

## How It Works

### Real-time Updates
- Workflow state refreshes every 5 seconds automatically
- No manual refresh needed
- See phase transitions happen live

### Workflow Transitions
When a task completes in the current phase:
1. LangGraphController evaluates transition conditions
2. If ready, workflow moves to next phase
3. Completed phase gets checkmark ✓
4. New current phase highlights in blue
5. Progress bar updates

### Example Flow
```
📋 Planning (Current) → Complete task
   ↓
💻 Coding (Current) → Complete implementation  
   ↓
🧪 Testing (Current) → Tests pass
   ↓
👀 Review (Current) → Approval received
   ↓
🚀 Deployment (Current) → Deploy complete
```

## Troubleshooting

### "No workflow active" Message
**Cause**: Conversation not using LangGraphController

**Solution**:
1. Check `config.toml` has `workflow_path = "./workflows/sdlc.yaml"`
2. Restart conversation to pick up configuration
3. Verify agent uses LangGraphController in session logs

### Workflow Tab Not Appearing
**Cause**: Frontend build issue or old Docker image

**Solution**:
```bash
cd /Users/manichand/agentic-ai-mani/opendevin
./build.sh
docker-compose build
docker-compose up -d
```

### State Not Updating
**Cause**: API connection issue or backend error

**Solution**:
1. Check Docker container logs:
   ```bash
   docker logs openhands-app-
   ```
2. Verify endpoint responds:
   ```bash
   curl http://localhost:3000/api/conversations/{conversation_id}/workflow
   ```
3. Check browser console for errors

### Wrong Phase Displayed
**Cause**: Transition condition not met or state sync issue

**Solution**:
1. Wait 5 seconds for next poll
2. Check chat messages for transition announcements
3. Verify task completion in current phase
4. Review transition conditions in `/workflows/sdlc.yaml`

## Configuration

### Customizing Workflow Phases

Edit `/workflows/sdlc.yaml` to change phases:

```yaml
states:
  custom_phase:
    agent: SWEAgent
    prompt: "Your custom phase prompt"
    transitions:
      - event: task_complete
        target: next_phase
        condition:
          current_state: custom_phase
```

After editing:
```bash
docker-compose restart
```

### Changing Refresh Interval

Edit `/frontend/src/routes/workflow-tab.tsx`:

```typescript
// Change from 5000ms (5s) to your preferred interval
const interval = setInterval(fetchWorkflowState, 10000); // 10 seconds
```

Rebuild frontend:
```bash
./build.sh
docker-compose build
docker-compose up -d
```

## API Reference

### GET /api/conversations/{conversation_id}/workflow

**Response**:
```json
{
  "workflow_enabled": true,
  "workflow_name": "SDLC Workflow",
  "current_state": "planning",
  "completed_states": [],
  "all_states": ["planning", "coding", "testing", "review", "deployment"],
  "workflow_config": {
    "name": "SDLC Workflow",
    "states": {
      "planning": {
        "agent": "SWEAgent",
        "prompt": "...",
        "transitions": [...]
      }
    }
  }
}
```

## Tips & Best Practices

### 1. Monitor Progress
- Keep Workflow tab open during long-running tasks
- Watch for phase transitions to know when to provide input
- Use progress bar to estimate completion

### 2. Understand Phases
- Each phase has specific goals (shown in configuration panel)
- Review transition conditions to know what triggers next phase
- Check chat messages for detailed agent actions

### 3. Multi-Tab Workflow
- Use Terminal tab alongside Workflow tab to see command execution
- Check Editor tab for code changes while in coding phase
- Browser tab useful during testing phase

### 4. Debugging Workflows
- Configuration panel shows expected flow
- Compare current vs expected state
- Check transition conditions if stuck in phase

## Advanced Usage

### Testing Workflow Locally

1. **Start with Simple Task**:
   ```
   Create a hello world Python script
   ```

2. **Watch Workflow Progress**:
   - Planning: Agent analyzes requirements
   - Coding: Script gets written
   - Testing: Agent validates syntax
   - Review: Agent checks code quality
   - Deployment: Ready state reached

3. **Observe State Changes**:
   - Note timing of transitions
   - See which conditions trigger moves
   - Understand agent behavior per phase

### Creating Custom Workflows

1. Copy existing workflow:
   ```bash
   cp workflows/sdlc.yaml workflows/custom.yaml
   ```

2. Edit phases and agents

3. Update `config.toml`:
   ```toml
   [core]
   workflow_path = "./workflows/custom.yaml"
   ```

4. Restart containers:
   ```bash
   docker-compose restart
   ```

5. Verify in Workflow tab

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| Click workflow icon | Switch to Workflow tab |
| Browser refresh | Manual state refresh (not usually needed) |
| ESC | Close tab (if panel has close button) |

## Visual Reference

### Tab Location
```
┌─────────────────────────────────────────┐
│  Chat Area                              │
│                                         │
│  [📋 💬 Messages here]                  │
│                                         │
└─────────────────────────────────────────┘
│ Tabs: [📝] [💻] [⚡] [🌐] [📊]          │ ← Workflow tab (⚡)
└─────────────────────────────────────────┘
│  Workflow Content Area                  │
│  ┌───────────────────────────────────┐ │
│  │ SDLC Workflow                     │ │
│  │ Current Phase: planning           │ │
│  │ ▓▓▓▓▓▓░░░░░░░░░░░░ 1 of 5 phases │ │
│  │                                   │ │
│  │ [1] 📋 Planning (Active)          │ │
│  │ [2] 💻 Coding (Pending)           │ │
│  │ [3] 🧪 Testing (Pending)          │ │
│  │ [4] 👀 Review (Pending)           │ │
│  │ [5] 🚀 Deployment (Pending)       │ │
│  └───────────────────────────────────┘ │
└─────────────────────────────────────────┘
```

## Next Steps

1. **Test the Tab**: Start a conversation and open Workflow tab
2. **Watch Transitions**: Complete tasks and see phase changes
3. **Customize Workflow**: Edit SDLC YAML to match your process
4. **Provide Feedback**: Note any issues or suggestions

## Related Documentation
- `AAIW-41_WORKFLOW_TAB_SUMMARY.md` - Implementation details
- `AAIW-41_IMPLEMENTATION_PLAN.md` - Original plan
- `/workflows/sdlc.yaml` - Workflow configuration
- `/openhands/controller/langgraph_controller.py` - Controller logic

## Support

If you encounter issues:
1. Check troubleshooting section above
2. Review Docker logs
3. Verify configuration files
4. Test API endpoint directly
5. Check browser console for errors

---

**Status**: ✅ Implemented and Deployed
**Version**: 1.0.0
**Last Updated**: January 2025
