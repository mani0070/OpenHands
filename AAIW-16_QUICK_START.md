# Trajectory Replay UI - Quick Start Guide

## 🚀 Getting Started

This guide will help you integrate and use the Trajectory Replay UI component in your application.

## Installation

The component is already installed as part of the OpenHands frontend. No additional dependencies required.

## Basic Usage

### 1. Import the Component

```tsx
import { TrajectoryReplay } from "#/components/features/trajectory";
```

### 2. Use in Your Component

```tsx
function MyComponent() {
  const [showReplay, setShowReplay] = useState(false);
  const conversationId = "your-conversation-id";

  return (
    <div>
      <button onClick={() => setShowReplay(true)}>
        View Trajectory
      </button>
      
      {showReplay && (
        <div className="fixed inset-0 z-50 bg-black bg-opacity-50">
          <div className="container mx-auto h-screen p-4">
            <TrajectoryReplay
              conversationId={conversationId}
              onClose={() => setShowReplay(false)}
              className="h-full rounded-lg shadow-2xl"
            />
          </div>
        </div>
      )}
    </div>
  );
}
```

## Common Use Cases

### In a Conversation View

```tsx
import { TrajectoryReplay } from "#/components/features/trajectory";

function ConversationDetail({ conversation }) {
  const [replayMode, setReplayMode] = useState(false);

  if (replayMode) {
    return (
      <TrajectoryReplay
        conversationId={conversation.conversation_id}
        onClose={() => setReplayMode(false)}
      />
    );
  }

  return (
    <div>
      {/* Your conversation UI */}
      <button onClick={() => setReplayMode(true)}>
        🔄 Replay Trajectory
      </button>
    </div>
  );
}
```

### As a Full-Screen Overlay

```tsx
import { TrajectoryReplay } from "#/components/features/trajectory";
import { Portal } from "@headlessui/react";

function TrajectoryButton({ conversationId }) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button onClick={() => setOpen(true)}>
        View Trajectory
      </button>
      
      {open && (
        <Portal>
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-75">
            <div className="w-[95vw] h-[95vh]">
              <TrajectoryReplay
                conversationId={conversationId}
                onClose={() => setOpen(false)}
              />
            </div>
          </div>
        </Portal>
      )}
    </>
  );
}
```

### In a Split View

```tsx
function SplitViewConversation({ conversationId }) {
  return (
    <div className="grid grid-cols-2 gap-4 h-screen">
      {/* Left: Chat Interface */}
      <div className="border-r">
        <ChatInterface conversationId={conversationId} />
      </div>
      
      {/* Right: Trajectory Replay */}
      <div>
        <TrajectoryReplay
          conversationId={conversationId}
          className="h-full"
        />
      </div>
    </div>
  );
}
```

## Props Reference

```typescript
interface TrajectoryReplayProps {
  conversationId: string;  // Required: The conversation ID
  onClose?: () => void;    // Optional: Close callback
  className?: string;      // Optional: Additional CSS classes
}
```

## Keyboard Shortcuts

Users can navigate the trajectory using:
- **← (Left Arrow)**: Previous step
- **→ (Right Arrow)**: Next step
- **ESC**: Close replay (calls `onClose`)

## Styling Tips

### Custom Width/Height

```tsx
<TrajectoryReplay
  conversationId={id}
  className="w-full max-w-5xl h-[800px]"
/>
```

### Custom Border

```tsx
<TrajectoryReplay
  conversationId={id}
  className="border-4 border-blue-500 rounded-xl"
/>
```

### Custom Background

```tsx
<div className="bg-gradient-to-br from-gray-800 to-gray-900 p-4">
  <TrajectoryReplay conversationId={id} />
</div>
```

## Testing Locally

### 1. Start Backend

```bash
cd openhands
docker-compose up
```

### 2. Start Frontend

```bash
cd frontend
npm run dev
```

### 3. Navigate to Demo Page

```
http://localhost:3000/trajectory/{your-conversation-id}
```

### 4. Test with Mock Data

Create a test conversation and generate some trajectory events:

```python
# In Python backend
from openhands.logging.trajectory_logger import TrajectoryLogger

logger = TrajectoryLogger("./logs/trajectories.db", "test-session")
logger.start_trajectory("TestAgent", "Test task")
logger.log_step(0, 0, "RUNNING")
# ... add more events
logger.end_trajectory("FINISHED", "Success")
```

## Troubleshooting

### Component Not Loading

**Problem**: Component shows loading spinner forever

**Solution**: Check that the API endpoint is returning data:
```bash
curl http://localhost:3000/api/conversations/{id}/trajectory
```

### No Data Displayed

**Problem**: "No trajectory data available" message

**Solution**: 
1. Verify the conversation has trajectory events
2. Check that trajectory logging is enabled in config
3. Ensure the conversation_id is correct

### Keyboard Shortcuts Not Working

**Problem**: Arrow keys don't navigate

**Solution**:
1. Ensure the component div has focus
2. Check no other elements are capturing key events
3. Try clicking inside the component area first

### File Diffs Not Showing

**Problem**: File changes section is empty

**Solution**:
1. Check that file write/edit actions exist in trajectory
2. Verify git repository is initialized
3. Check FileDiffViewer component is working

## API Requirements

The backend must provide:

```
GET /api/conversations/{conversationId}/trajectory
```

With response:
```json
{
  "trajectory": [...]
}
```

See `README.md` for complete data format specification.

## Best Practices

### 1. Always Handle onClose

```tsx
// ✅ Good
<TrajectoryReplay
  conversationId={id}
  onClose={() => setOpen(false)}
/>

// ❌ Bad (user can't close)
<TrajectoryReplay conversationId={id} />
```

### 2. Use Fixed/Absolute Positioning for Overlays

```tsx
// ✅ Good
<div className="fixed inset-0">
  <TrajectoryReplay ... />
</div>

// ❌ Bad (might break layout)
<TrajectoryReplay ... />
```

### 3. Set Explicit Height

```tsx
// ✅ Good
<TrajectoryReplay className="h-screen" />

// ❌ Bad (might collapse)
<TrajectoryReplay />
```

### 4. Loading State

```tsx
// ✅ Good - Show loading indicator
{isLoading ? (
  <Spinner />
) : (
  <TrajectoryReplay conversationId={id} />
)}
```

## Integration Checklist

- [ ] Import component
- [ ] Pass valid conversationId
- [ ] Provide onClose handler
- [ ] Set appropriate dimensions
- [ ] Test keyboard navigation
- [ ] Verify API endpoint works
- [ ] Check error handling
- [ ] Test with empty/invalid data

## Support

For issues or questions:
1. Check `README.md` for detailed documentation
2. Review `AAIW-16_IMPLEMENTATION_SUMMARY.md`
3. Inspect browser console for errors
4. Verify API responses in Network tab

## Example: Complete Integration

Here's a complete example with all best practices:

```tsx
import { useState } from "react";
import { TrajectoryReplay } from "#/components/features/trajectory";
import { Dialog } from "#/components/ui/dialog";
import { Button } from "#/components/ui/button";

export function ConversationWithReplay({ conversation }) {
  const [showReplay, setShowReplay] = useState(false);

  return (
    <>
      {/* Conversation UI */}
      <div className="p-4">
        <h1>{conversation.title}</h1>
        <Button onClick={() => setShowReplay(true)}>
          🔄 Replay Trajectory
        </Button>
      </div>

      {/* Trajectory Replay Dialog */}
      <Dialog open={showReplay} onOpenChange={setShowReplay}>
        <DialogContent className="max-w-6xl h-[90vh] p-0">
          <TrajectoryReplay
            conversationId={conversation.conversation_id}
            onClose={() => setShowReplay(false)}
            className="h-full"
          />
        </DialogContent>
      </Dialog>
    </>
  );
}
```

---

**Ready to use! 🎉**

The component is production-ready and fully documented.
