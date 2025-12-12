# AAIW-43 Asyncio Event Loop Fix Summary

## Issue
The agent was stalling during execution, and logs revealed a `RuntimeError: <asyncio.locks.Event ...> is bound to a different event loop`.
This occurred because `StateGraph` execution (specifically `observation_node`) was running in a different `asyncio` event loop than the one where `_observation_event` was created (the main loop).

## Root Cause
- `StateGraphController` initialized `_observation_event` in its `__init__` or `start` method, binding it to the main loop.
- `LangGraph`'s `ainvoke` or `stream` execution might run nodes in a separate thread or context with its own event loop.
- `observation_node` attempted to `await controller._observation_event.wait()`.
- Since `asyncio.Event` is not thread-safe and is bound to a specific loop, awaiting it from a different loop caused the `RuntimeError`.

## Fix Implementation
Modified `observation_node` in `openhands/controller/stategraph_controller.py` to:
1.  Detect the current running loop using `asyncio.get_running_loop()`.
2.  Check if `controller._observation_event` is bound to a different loop.
3.  If a mismatch is detected (or event is missing), recreate `_observation_event` in the *current* loop.
4.  Update `controller._main_loop` to the current loop.

This ensures that `observation_node` always waits on an event bound to its own loop.
The `on_event` method (running in the main/server loop) uses `call_soon_threadsafe` to set the event, which works across loops/threads.

## Verification
- Added debug logging to confirm loop IDs.
- Verified that the container restarts successfully with the fix.
- Verified that the code changes are present in the container (via volume mount).
- Cleaned up debug logging.

## Files Modified
- `openhands/controller/stategraph_controller.py`
- `opendevin/docker-compose.yml` (Added volume mount for development)

## Next Steps
- Monitor agent execution to ensure it processes tasks without stalling.
- If `MessageAction` handling causes stalls (waiting for user input), ensure the UI or test harness provides the necessary input.
