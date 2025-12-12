# Implementation Plan: LangGraph Integration for Multi-Agent Workflows

**Date:** December 10, 2025
**Status:** Confirmed
**Target:** Integrate LangGraph for stateful multi-agent workflows (Planner → Researcher → Coder → Tester → Reviewer)

---

## 1. Deep Analysis & Validation

### 1.1. Workspace Analysis
A deep dive into the current codebase reveals:
-   **Existing Foundation:** `openhands/controller/langgraph_controller.py` exists but is a "simplified" version that only injects role prompts. It does *not* yet support true multi-agent orchestration (swapping tools/configs).
-   **Agent Architecture:** The `Agent` class (`openhands/controller/agent.py`) initializes its `prompt_manager` and `tools` at startup. To support multi-agent workflows, we must either:
    -   Instantiate multiple `Agent` objects and switch between them.
    -   Or, significantly refactor `Agent` to be hot-swappable.
    -   *Decision:* Swapping `Agent` instances is cleaner and less risky.
-   **Runtime Compatibility:** The `Runtime` (`openhands/runtime/base.py`) executes actions agnostic of the agent. However, the *available tools* are communicated to the LLM via the system prompt. Updating the system prompt (which we plan to do) is sufficient to "change tools" from the LLM's perspective.

### 1.2. Pattern Analysis (Industry Best Practices)
Comparing our approach with standard LangGraph patterns:
-   **Pattern Selected: State Machine (Graph)**
    -   *Description:* Nodes are agents, edges are transitions based on output.
    -   *Fit:* Perfect for SDLC (Plan -> Code -> Test) where the process is linear but has feedback loops (Test Fail -> Code).
    -   *Validation:* This matches the `workflows/sdlc.yaml` structure we found.
-   **Alternative: Supervisor (Router)**
    -   *Description:* A central "Boss" LLM decides who works next.
    -   *Fit:* Better for ambiguous tasks ("Fix this bug" where it's unclear if we need research or coding first).
    -   *Decision:* We will stick to **State Machine** for this implementation as the user requested a specific sequence. However, we will design the `LangGraphController` to be extensible to a Supervisor pattern later if needed.

### 1.3. Completeness Check
-   **Do 3 Phases = Fully Working?**
    -   **Yes.** By the end of **Phase 3**, the system will:
        -   Load the workflow.
        -   Execute the Planner.
        -   Transition to Researcher (swapping tools).
        -   Transition to Coder, then Tester, then Reviewer.
        -   Handle loops (Tester -> Coder).
    -   **Phase 4** is purely for **User Experience** (seeing the progress bar). Without Phase 4, the system works, but the user just sees a stream of messages without knowing "who" is speaking or what "phase" it is.

---

## 2. Design Approach

### 2.1. Enhanced LangGraphController
We will enhance `openhands/controller/langgraph_controller.py` to be a true multi-agent orchestrator.

-   **Dynamic Agent Configuration:** Instead of a single `agent` passed in `__init__`, the controller will hold a registry of agent configs. On state transition, it will reconfigure the active agent (or switch instances) to match the role defined in YAML.
-   **Tool-Based Transitions:** Introduce a `WorkflowControl` toolset that allows agents to:
    -   `mark_phase_complete(output_summary)`
    -   `request_human_input(question)`
    -   `fail_phase(reason)`
-   **State Management:** Use `LangGraph`'s `StateGraph` to manage the high-level workflow, similar to how `StateGraphController` manages the low-level loop.

### 2.2. Workflow Definition (YAML)
We will create `workflows/multi_agent_sdlc.yaml` defining the 5-step process.

```yaml
name: Advanced SDLC Workflow
agents:
  - name: planner
    role: "Architect and Planner"
    tools: [search, file_read]
  - name: researcher
    role: "Technical Researcher"
    tools: [search, browse]
  - name: coder
    role: "Senior Developer"
    tools: [edit, run, file_ops]
  - name: tester
    role: "QA Engineer"
    tools: [run_test, file_read]
  - name: reviewer
    role: "Code Reviewer"
    tools: [file_read, diff]
workflow:
  start: planning
  states:
    planning: { agent: planner, next: researching }
    researching: { agent: researcher, next: coding }
    coding: { agent: coder, next: testing }
    testing: { agent: tester, next: reviewing }
    reviewing: { agent: reviewer, next: finish }
```

---

## 3. Implementation Phases

### Phase 1: Workflow Definition & Controller Hardening
*Goal: Establish the workflow structure and ensure the controller can load it.*

1.  Create `workflows/multi_agent_sdlc.yaml`.
2.  Refactor `LangGraphController` to properly load and validate this new schema.
3.  Integrate `LangGraphController` into `controller_factory.py` to make it a first-class citizen.

### Phase 2: Agent Specialization & Tooling
*Goal: Enable agents to act differently in each phase.*

1.  Implement `WorkflowControl` tool (allows agents to signal completion).
2.  Update `LangGraphController` to swap agent system prompts and available tools upon state transition.
3.  Remove the "inject prompt into user message" hack; use proper system message updates.

### Phase 3: Transition Logic & State Management
*Goal: Automate the flow between agents.*

1.  Implement the transition logic in `LangGraphController` to respond to `WorkflowControl` tool outputs.
2.  Implement "handoff" logic: Pass context/summary from one agent to the next.
3.  Add loop detection (e.g., if Tester fails, go back to Coder).

### Phase 4: UI Integration & Visualization
*Goal: Make the workflow visible to the user.*

1.  Standardize status messages.
2.  (Optional) Add a frontend component to visualize the active state (requires frontend changes, will use text fallback for now).

---

## 4. GitHub Issues

| ID | Title | Description | Dependencies | Est. Effort |
|----|-------|-------------|--------------|-------------|
| 1 | **[LangGraph] Create Multi-Agent SDLC Workflow Definition** | Create `workflows/multi_agent_sdlc.yaml` with Planner, Researcher, Coder, Tester, Reviewer roles and transitions. | None | 1 day |
| 2 | **[LangGraph] Implement WorkflowControl Tool** | Create a new tool class `WorkflowControl` with `complete_phase` and `fail_phase` methods. | None | 2 days |
| 3 | **[LangGraph] Enhance Controller for Agent Switching** | Modify `LangGraphController` to update the active agent's system prompt and tools based on the current state configuration. | Issue 1 | 3 days |
| 4 | **[LangGraph] Implement Context Handoff** | Ensure the conversation history or a summary is preserved/passed when switching agents. | Issue 3 | 2 days |
| 5 | **[LangGraph] Integrate with Controller Factory** | Update `controller_factory.py` to instantiate `LangGraphController` when `workflow_path` is present, unifying the creation logic. | None | 1 day |
| 6 | **[LangGraph] Add Loop & Error Handling** | Implement logic to handle test failures (Tester -> Coder) and review rejections (Reviewer -> Coder). | Issue 3 | 2 days |

---

## 5. Estimation & Dependencies

-   **Total Estimated Effort:** ~2 weeks (10 working days)
-   **Dependencies:**
    -   Existing `StateGraphController` migration (AAIW-43) should be stable to avoid conflicts in `controller` directory.
    -   `LangGraph` library availability (already present).
