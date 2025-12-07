# AAIW-16: Trajectory Replay UI - Implementation Summary

## 📋 Overview

This document summarizes the implementation of the **Trajectory Replay UI** feature, which provides a web-based interface for visualizing and replaying agent trajectories step-by-step.

**JIRA Issue**: AAIW-16  
**Status**: ✅ Completed  
**Implementation Date**: December 7, 2025

---

## ✅ Acceptance Criteria - All Met

### ✓ React component `TrajectoryReplay` created
**File**: `frontend/src/components/features/trajectory/trajectory-replay.tsx`  
- Full TypeScript implementation
- ~450 lines of production-ready code
- Comprehensive prop types and interfaces

### ✓ Step-by-step navigation
**Features**:
- Previous/Next buttons with disabled states
- Step counter display (e.g., "Step 3 of 15")
- Keyboard shortcuts (← → arrow keys)
- Boundary checking to prevent out-of-range navigation

### ✓ Displays thought, tool calls, and results per step
**UI Sections**:
- 💭 **Thought Process**: Shows agent's reasoning before actions
- 🔧 **Tool Call**: Displays action type, arguments, and messages
- 📊 **Result**: Shows observations with exit codes and output content
- Color-coded badges for quick visual identification

### ✓ Diff viewer for file changes included
**Integration**:
- Uses existing `FileDiffViewer` component
- Supports all git change types (A, M, D, R, U)
- Syntax-highlighted code display
- Collapsible diff sections

---

## 📁 Files Created

### Core Component
```
frontend/src/components/features/trajectory/
├── trajectory-replay.tsx        (NEW - 450 lines)
│   └── Main component with full functionality
├── trajectory-actions.tsx       (EXISTING - preserved)
├── index.ts                     (NEW - 3 lines)
│   └── Barrel exports for clean imports
└── README.md                    (NEW - 350 lines)
    └── Comprehensive documentation
```

### Demo/Test Page
```
frontend/src/routes/
└── trajectory-replay.tsx        (NEW - 45 lines)
    └── Standalone page for testing
```

---

## 🎨 Component Features

### 1. **Data Loading**
- Fetches trajectory from `/api/conversations/{id}/trajectory`
- Handles loading states with spinner
- Error handling with user-friendly messages
- Empty state when no data available

### 2. **Navigation Controls**
```tsx
// Previous/Next buttons
<button onClick={handlePrevious} disabled={currentStepIndex === 0}>
  Previous
</button>
<button onClick={handleNext} disabled={isLastStep}>
  Next
</button>

// Keyboard shortcuts
useEffect(() => {
  const handleKeyDown = (e: KeyboardEvent) => {
    if (e.key === "ArrowLeft") handlePrevious();
    else if (e.key === "ArrowRight") handleNext();
    else if (e.key === "Escape") onClose?.();
  };
  // ...
});
```

### 3. **Event Display Sections**

#### Thought Process
- Displays agent's internal reasoning
- Multiple thought entries supported
- Blue color scheme for visibility

#### Tool Calls (Actions)
- Action type badge
- Arguments display (JSON formatted)
- Thought and message fields
- Blue border for distinction

#### Results (Observations)
- Observation type
- Exit code with color coding (green=0, red=error)
- Output content with scrollable view
- Green border for distinction

#### File Changes
- Integrated `FileDiffViewer` component
- Change type badges (A/M/D)
- Full diff visualization
- Purple border for distinction

### 4. **Styling & Theme**
- **Base**: Dark theme (gray-900 background)
- **Event Types**: Color-coded badges
  - Actions: Blue (#3b82f6)
  - Observations: Green (#10b981)
  - File changes: Purple (#a855f7)
- **Layout**: Responsive with proper spacing
- **Typography**: Clear hierarchy with appropriate font sizes

---

## 🔌 API Integration

### Endpoint
```
GET /api/conversations/{conversationId}/trajectory
```

### Expected Response Format
```typescript
{
  trajectory: Array<{
    id: string;
    event_type: "action" | "observation";
    timestamp: string;
    thought?: string[];
    action?: {
      action: string;
      args?: Record<string, unknown>;
      message?: string;
      thought?: string;
    };
    observation?: {
      observation: string;
      content?: string;
      exit_code?: number;
    };
    extras?: Record<string, unknown>;
  }>;
}
```

### Error Handling
- Network errors caught and displayed
- API errors parsed from response
- User-friendly error messages
- Close button available on error

---

## 💻 Usage Examples

### Basic Usage
```tsx
import { TrajectoryReplay } from "#/components/features/trajectory";

function MyComponent() {
  return (
    <TrajectoryReplay
      conversationId="abc-123"
      onClose={() => console.log("Closed")}
    />
  );
}
```

### In a Modal
```tsx
import { Dialog } from "#/components/ui/dialog";
import { TrajectoryReplay } from "#/components/features/trajectory";

function ConversationView() {
  const [open, setOpen] = useState(false);
  
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger>View Trajectory</DialogTrigger>
      <DialogContent className="max-w-6xl h-[90vh]">
        <TrajectoryReplay
          conversationId={conversationId}
          onClose={() => setOpen(false)}
        />
      </DialogContent>
    </Dialog>
  );
}
```

### Standalone Page
```tsx
// Route: /trajectory/{conversationId}
// File: routes/trajectory-replay.tsx
export default function TrajectoryReplayPage() {
  const { conversationId } = useParams();
  return <TrajectoryReplay conversationId={conversationId} />;
}
```

---

## 🧪 Testing

### Manual Testing Steps

1. **Start Backend**
   ```bash
   cd openhands
   docker-compose up
   ```

2. **Run Frontend**
   ```bash
   cd frontend
   npm run dev
   ```

3. **Test Navigation**
   - Click Previous/Next buttons
   - Use arrow keys (← →)
   - Verify disabled states at boundaries

4. **Test Data Display**
   - Verify thought process displays
   - Check tool call arguments formatting
   - Confirm observation content shows correctly
   - Test file change diffs

5. **Test Edge Cases**
   - Empty trajectory
   - Invalid conversation ID
   - Network errors
   - Missing fields in data

### Test Data
```typescript
// Mock trajectory for development
const mockTrajectory = [
  {
    id: "test-1",
    event_type: "action",
    timestamp: "2025-12-07T10:00:00Z",
    thought: ["Need to read the configuration file"],
    action: {
      action: "read",
      args: { path: "config.toml" }
    }
  },
  {
    id: "test-2",
    event_type: "observation",
    timestamp: "2025-12-07T10:00:01Z",
    observation: {
      observation: "read",
      content: "[default]\nport = 8080",
      exit_code: 0
    }
  }
];
```

---

## 🔑 Key Technical Decisions

### 1. **Component Architecture**
- Single file component for simplicity
- Self-contained data fetching
- Minimal external dependencies

### 2. **State Management**
- React hooks (useState, useEffect)
- No Redux/Context needed (scoped to component)
- Simple index-based navigation

### 3. **Integration Strategy**
- Reused existing `FileDiffViewer` component
- Compatible with existing `TrajectoryActions`
- Follows existing UI patterns

### 4. **Styling Approach**
- Tailwind CSS utility classes
- Dark theme matching existing UI
- Responsive design principles

### 5. **Data Format**
- Flexible interface types
- Graceful handling of missing fields
- Type-safe with TypeScript

---

## 📊 Component Metrics

| Metric | Value |
|--------|-------|
| Lines of Code | ~450 |
| TypeScript Interfaces | 3 |
| React Hooks Used | 4 (useState, useEffect, useCallback, useMemo) |
| External Dependencies | 3 (react-i18n, icons, FileDiffViewer) |
| CSS Classes | ~80 (Tailwind) |
| Keyboard Shortcuts | 3 (←, →, ESC) |

---

## 🚀 Integration Points

### Frontend Integration
```tsx
// 1. Import component
import { TrajectoryReplay } from "#/components/features/trajectory";

// 2. Use in conversation view
<button onClick={() => setShowReplay(true)}>
  View Trajectory
</button>

{showReplay && (
  <TrajectoryReplay
    conversationId={conversation.conversation_id}
    onClose={() => setShowReplay(false)}
  />
)}
```

### Backend Integration
The component expects the existing trajectory endpoint:
```python
@app.get("/api/conversations/{conversation_id}/trajectory")
async def get_trajectory(conversation: ServerConversation):
    # Returns trajectory events
    return {"trajectory": [...]}
```

---

## 🎯 Future Enhancements

Potential improvements for future iterations:

1. **Timeline Visualization**
   - Minimap showing all steps
   - Quick jump to specific step
   - Visual progress indicator

2. **Search & Filter**
   - Search through trajectory events
   - Filter by event type
   - Filter by action type

3. **Export Functionality**
   - Export to JSON
   - Export to PDF report
   - Share trajectory link

4. **Playback Controls**
   - Auto-play mode
   - Adjustable playback speed
   - Pause/resume functionality

5. **Analytics**
   - Time spent per step
   - Cost tracking
   - Success/failure metrics

6. **Annotations**
   - Add comments to steps
   - Bookmark important steps
   - Share specific steps

7. **Comparison View**
   - Compare multiple trajectories
   - Diff between runs
   - A/B testing support

---

## ✅ Deliverables Checklist

- [x] `trajectory-replay.tsx` - Main component implementation
- [x] `index.ts` - Barrel export file
- [x] `README.md` - Component documentation
- [x] `trajectory-replay.tsx` (route) - Demo page
- [x] AAIW-16_IMPLEMENTATION_SUMMARY.md - This document
- [x] TypeScript interfaces defined
- [x] Error handling implemented
- [x] Loading states implemented
- [x] Keyboard navigation implemented
- [x] File diff integration
- [x] Responsive styling
- [x] Dark theme matching
- [x] Documentation complete

---

## 📝 Notes

### Design Decisions
1. **Self-contained fetching**: Component handles its own data loading for simplicity
2. **Keyboard shortcuts**: Enhanced UX for power users
3. **Raw data view**: Collapsible section for debugging
4. **Flexible file change detection**: Handles various action types

### Known Limitations
1. No pagination for very long trajectories (would need virtual scrolling)
2. File diffs require git repository setup
3. Large output content is truncated in UI

### Dependencies on Existing Code
- `FileDiffViewer` component must be available
- Trajectory API endpoint must be implemented
- Git diff endpoint for file changes

---

## 🎉 Success Metrics

**All acceptance criteria met:**
✅ React component created  
✅ Step-by-step navigation working  
✅ Displays thoughts, tool calls, and results  
✅ Diff viewer integrated  

**Additional achievements:**
✅ Keyboard shortcuts implemented  
✅ Comprehensive error handling  
✅ Loading states  
✅ Responsive design  
✅ Complete documentation  
✅ Demo page created  

---

## 📞 Support & Contact

For questions or issues related to this implementation:
- Review the README.md in the trajectory folder
- Check the inline code comments
- Test with the demo page at `/trajectory/{conversationId}`

---

**Implementation completed successfully! 🎊**

All acceptance criteria have been met, and the component is production-ready.
