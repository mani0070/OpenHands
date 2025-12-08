# AAIW-43: Replace agent_controller.py with LangGraph StateGraph

## 📚 Documentation Index

This task involves migrating the imperative ReAct loop in `agent_controller.py` to a declarative LangGraph StateGraph architecture. Five comprehensive documents have been created to guide the implementation:

### 🎯 Start Here

1. **AAIW-43_QUICK_START.md** ⭐ **START HERE**
   - Executive summary of the migration
   - High-level overview of all documents
   - Quick reference for getting started
   - Links to all other documents

### 📖 Core Documentation

2. **AAIW-43_LANGGRAPH_MIGRATION_PLAN.md**
   - **Audience:** Project managers, tech leads, full team
   - Complete 6-phase migration plan
   - Timeline (6 weeks)
   - Success metrics and risk mitigation
   - Resource allocation

3. **AAIW-43_ARCHITECTURE_DESIGN.md**
   - **Audience:** Architects, senior developers, reviewers
   - Detailed technical architecture
   - 15 node definitions with code
   - State schema specification
   - Testing and observability strategies

### 🛠️ Implementation Guides

4. **AAIW-43_PHASE1_QUICKSTART.md**
   - **Audience:** Developers implementing Phase 1
   - Hands-on guide for state schema migration
   - Complete code examples
   - Step-by-step instructions
   - Test templates

5. **AAIW-43_VISUAL_GUIDE.md**
   - **Audience:** Visual learners, all team members
   - Architecture diagrams
   - Flow visualizations
   - Before/after comparisons
   - File structure diagrams

### 📊 Reference Materials

6. **AAIW-43_COMPARISON_TABLE.md**
   - **Audience:** Anyone needing quick reference
   - Side-by-side comparisons
   - Old vs new mapping tables
   - Method-to-node mapping
   - Quick checklists

---

## 🎯 Quick Navigation

### By Role

| Role | Start With | Then Read |
|------|-----------|-----------|
| **Project Manager** | QUICK_START.md | MIGRATION_PLAN.md |
| **Tech Lead** | QUICK_START.md | ARCHITECTURE_DESIGN.md, MIGRATION_PLAN.md |
| **Backend Developer** | QUICK_START.md | PHASE1_QUICKSTART.md, ARCHITECTURE_DESIGN.md |
| **QA Engineer** | QUICK_START.md | MIGRATION_PLAN.md (Phase 5), COMPARISON_TABLE.md |
| **DevOps** | QUICK_START.md | MIGRATION_PLAN.md (Phase 6) |
| **New Team Member** | VISUAL_GUIDE.md | QUICK_START.md, ARCHITECTURE_DESIGN.md |

### By Task

| Task | Document |
|------|----------|
| **Understanding the project** | QUICK_START.md |
| **Planning timeline** | MIGRATION_PLAN.md |
| **Implementing Phase 1** | PHASE1_QUICKSTART.md |
| **Understanding architecture** | ARCHITECTURE_DESIGN.md |
| **Visual overview** | VISUAL_GUIDE.md |
| **Quick reference** | COMPARISON_TABLE.md |
| **Code review** | ARCHITECTURE_DESIGN.md |

---

## 📋 Project Overview

### Goal
Replace the imperative ReAct loop in `agent_controller.py` (~1840 lines) with a declarative LangGraph StateGraph architecture.

### Why?
- ✅ Better modularity (15 testable nodes vs 1 monolithic method)
- ✅ Enhanced observability (LangSmith tracing + visualization)
- ✅ Easier maintenance (clear separation of concerns)
- ✅ Improved debugging (node-by-node inspection)
- ✅ Future-proof (aligns with LangChain ecosystem)

### Timeline
6 weeks across 6 phases

### Status
📍 **Phase 0: Planning Complete** → Ready to start Phase 1

---

## 🗺️ High-Level Architecture

### Current (Imperative)
```
AgentController._step() [1840 lines]
    ├─ Check state
    ├─ Check pending
    ├─ Stuck detection
    ├─ Control flags
    ├─ agent.step() [ReAct]
    ├─ Security check
    ├─ Confirmation check
    ├─ Emit action
    ├─ Handle observation
    └─ Error handling
```

### Proposed (Declarative)
```
StateGraph with 15 nodes:
    START
      ↓
    initialization
      ↓
    check_state [routing]
      ↓
    pre_step_checks
      ↓
    agent_step [ReAct]
      ↓
    security_check
      ↓
    confirmation_check
      ↓
    emit_action
      ↓
    handle_obs
      ↓
    [continue or END]
```

---

## 📅 6-Phase Plan

| Phase | Duration | Goal | Key Deliverable |
|-------|----------|------|-----------------|
| **Phase 1** | Week 1 | State Schema Migration | TypedDict + converters |
| **Phase 2** | Week 2-3 | Node Implementation | 15 node functions |
| **Phase 3** | Week 3 | Graph Construction | Compiled StateGraph |
| **Phase 4** | Week 4 | Controller Integration | LangGraphAgentController |
| **Phase 5** | Week 5 | Testing & Validation | 100% test coverage |
| **Phase 6** | Week 6 | Feature Flag Rollout | Production deployment |

---

## 🚀 Getting Started

### 1. Read the Documentation (30-60 minutes)
Start with **AAIW-43_QUICK_START.md** for an overview, then dive into phase-specific docs.

### 2. Set Up Environment
```bash
cd /Users/manichand/agentic-ai-mani/opendevin
git checkout -b aaiw-43-langgraph-migration
source ../.venv/bin/activate
poetry add langgraph langchain-core
```

### 3. Start Phase 1
Follow **AAIW-43_PHASE1_QUICKSTART.md** for hands-on implementation.

---

## 📊 Success Criteria

### Functional
- ✅ All existing tests pass
- ✅ Feature parity achieved
- ✅ Backward compatible API

### Performance
- ⚡ Latency within 5% of baseline
- 📈 Memory increase <10%
- 🔄 Throughput maintained

### Code Quality
- 📝 100% type hints
- 🧪 >90% test coverage
- 📚 Complete documentation

---

## 🔑 Key Files

### Existing (to understand)
- `openhands/controller/agent_controller.py` (1840 lines)
- `openhands/controller/state/state.py` (319 lines)
- `openhands/controller/langgraph_poc/` (reference example)

### New (to create)
- `openhands/controller/state/langgraph_state.py`
- `openhands/controller/state/state_converters.py`
- `openhands/controller/graph/builder.py`
- `openhands/controller/graph/nodes/*.py`
- `openhands/controller/langgraph_agent_controller.py`

---

## 🧪 Testing Strategy

```
                Testing Pyramid
                     ┌──┐
                    ╱ E2E ╲
                   ╱────────╲
                  ╱Integration╲
                 ╱──────────────╲
                ╱   Unit Tests   ╲
               ╱──────────────────╲
              
Unit:        Each node + converters (>95% coverage)
Integration: Full graph execution scenarios
E2E:         Real tasks with comparison to old controller
```

---

## 📞 Support

- **Slack:** #aaiw-43
- **Documentation:** See index above
- **Examples:** `openhands/controller/langgraph_poc/`
- **LangGraph Docs:** https://langchain-ai.github.io/langgraph/

---

## 🎯 Next Steps

1. **Now:** Read AAIW-43_QUICK_START.md
2. **Today:** Review all documentation
3. **This Week:** Start Phase 1 implementation
4. **Next Week:** Continue Phase 1, begin Phase 2

---

## ✨ Expected Benefits

After completion, we'll have:

1. **Better Architecture:** Modular, testable, maintainable
2. **Enhanced Observability:** LangSmith tracing, graph visualization
3. **Easier Debugging:** Node-by-node inspection, state snapshots
4. **Future-Proof:** Easy to extend, industry standard
5. **Better Developer Experience:** Clear code structure, parallel development

---

## 📝 Document Summary

| Document | Pages | Purpose | When to Read |
|----------|-------|---------|--------------|
| **QUICK_START.md** | 4 | Overview & navigation | First |
| **MIGRATION_PLAN.md** | 12 | Complete project plan | Planning phase |
| **ARCHITECTURE_DESIGN.md** | 15 | Technical specification | Before implementation |
| **PHASE1_QUICKSTART.md** | 8 | Hands-on Phase 1 guide | During Phase 1 |
| **VISUAL_GUIDE.md** | 10 | Visual diagrams | Anytime for clarity |
| **COMPARISON_TABLE.md** | 6 | Quick reference | As needed |

**Total:** ~55 pages of comprehensive documentation

---

## 🎓 Learning Path

### Beginner (New to Project)
1. Read: VISUAL_GUIDE.md
2. Read: QUICK_START.md
3. Read: ARCHITECTURE_DESIGN.md
4. Explore: `openhands/controller/langgraph_poc/`

### Intermediate (Familiar with OpenHands)
1. Read: QUICK_START.md
2. Read: PHASE1_QUICKSTART.md
3. Read: ARCHITECTURE_DESIGN.md
4. Start: Phase 1 implementation

### Advanced (Will Review/Approve)
1. Read: QUICK_START.md
2. Read: ARCHITECTURE_DESIGN.md
3. Read: MIGRATION_PLAN.md
4. Review: Risk mitigation strategies

---

## 🏆 Team Assignments

| Phase | Team | Lead |
|-------|------|------|
| Phase 1-2 | Backend | TBD |
| Phase 3 | Architecture + Backend | TBD |
| Phase 4 | Full Team | TBD |
| Phase 5 | QA + Backend | TBD |
| Phase 6 | DevOps + Backend | TBD |

---

## 📈 Progress Tracking

Current Status: **Planning Complete** ✅

- [x] Requirements gathered
- [x] Architecture designed
- [x] Documentation complete
- [ ] Phase 1: State Schema
- [ ] Phase 2: Node Implementation
- [ ] Phase 3: Graph Construction
- [ ] Phase 4: Controller Integration
- [ ] Phase 5: Testing & Validation
- [ ] Phase 6: Feature Flag Rollout

---

## 🎉 Let's Begin!

Ready to transform agent_controller.py? **Start with AAIW-43_QUICK_START.md**! 🚀

---

*Last Updated: December 8, 2025*  
*Status: Planning Complete, Ready for Implementation*  
*Implementation Owner: TBD*  
*Architecture Review: Required*
