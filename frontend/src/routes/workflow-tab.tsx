import { useEffect, useState } from "react";
import { useParams } from "react-router";

interface WorkflowStateConfig {
  agent?: string;
  type?: string;
  transitions?: Array<{ target?: string; next?: string; condition?: string }>;
}

interface WorkflowMemory {
  needs_input?: boolean;
  planning_complete?: boolean;
  coding_complete?: boolean;
  testing_complete?: boolean;
  review_complete?: boolean;
  deployment_complete?: boolean;
  planning_failed?: boolean;
  coding_failed?: boolean;
  testing_failed?: boolean;
  review_failed?: boolean;
  deployment_failed?: boolean;
  [key: string]: boolean | undefined;
}

interface AgentInfo {
  name?: string;
  role?: string;
  tools?: string[];
}

interface WorkflowState {
  workflow_enabled: boolean;
  workflow_name?: string;
  current_state?: string;
  completed_states?: string[];
  all_states?: string[];
  workflow_memory?: WorkflowMemory;
  current_phase_tools?: string[];
  current_agent?: AgentInfo;
  workflow_config?: {
    name: string;
    states: Record<string, WorkflowStateConfig>;
  };
}

function WorkflowTab() {
  const { conversationId } = useParams();
  const [workflowState, setWorkflowState] = useState<WorkflowState | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchWorkflowState = async () => {
      if (!conversationId) return;

      try {
        setLoading(true);
        const response = await fetch(`/api/conversations/${conversationId}/workflow`);
        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }
        const data = await response.json();
        setWorkflowState(data);
        setError(null);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to fetch workflow state");
        // eslint-disable-next-line no-console
        console.error("Error fetching workflow state:", err);
      } finally {
        setLoading(false);
      }
    };

    fetchWorkflowState();
    // Poll every 5 seconds for updates
    const interval = setInterval(fetchWorkflowState, 5000);
    return () => clearInterval(interval);
  }, [conversationId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-gray-400">Loading workflow...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-red-400">
          Error:
          {' '}
          {error}
        </div>
      </div>
    );
  }

  if (!workflowState?.workflow_enabled) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-gray-400">
          No workflow active for this conversation
        </div>
      </div>
    );
  }

  const {
    workflow_name: workflowName,
    current_state: currentState,
    completed_states: completedStates = [],
    all_states: allStates = [],
    workflow_memory: workflowMemory = {},
    current_phase_tools: currentPhaseTools = [],
    current_agent: currentAgent,
  } = workflowState;

  // Helper to determine state status
  const getStateStatus = (state: string): "completed" | "current" | "pending" | "failed" => {
    const failKey = `${state}_failed`;
    if (workflowMemory[failKey]) return "failed";
    if (state === currentState) return "current";
    if (completedStates.includes(state)) return "completed";
    return "pending";
  };

  // Get emoji for each state
  const getStateEmoji = (state: string): string => {
    const emojiMap: Record<string, string> = {
      planning: "📋",
      coding: "💻",
      testing: "🧪",
      review: "👀",
      deployment: "🚀",
    };
    return emojiMap[state] || "⚙️";
  };

  // Check if human input is needed
  const needsInput = workflowMemory.needs_input === true;

  return (
    <div className="h-full overflow-y-auto p-6 bg-[#0D0F11]">
      <div className="max-w-4xl mx-auto">
        {/* Header */}
        <div className="mb-8">
          <h2 className="text-2xl font-bold text-white mb-2">{workflowName}</h2>
          <p className="text-gray-400">
            Current Phase:
            {' '}
            <span className="text-blue-400 font-semibold">{currentState}</span>
          </p>
          {currentAgent && (
            <p className="text-sm text-gray-500 mt-1">
              Agent:
              {' '}
              <span className="text-purple-400">{currentAgent.name}</span>
              {' '}
              •
              {' '}
              {currentAgent.role}
            </p>
          )}
        </div>

        {/* Alerts */}
        {needsInput && (
          <div className="mb-6 p-4 bg-yellow-500/10 border-2 border-yellow-500 rounded-lg">
            <div className="flex items-center gap-3">
              <span className="text-2xl">⚠️</span>
              <div>
                <h3 className="text-yellow-400 font-semibold">Human Input Required</h3>
                <p className="text-sm text-gray-300 mt-1">
                  The workflow is waiting for your response to continue.
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Progress Bar */}
        <div className="mb-8">
          <div className="relative">
            <div className="h-2 bg-gray-700 rounded-full">
              <div
                className="h-2 bg-blue-500 rounded-full transition-all duration-500"
                style={{
                  width: `${allStates.length > 0 ? ((completedStates.length + 1) / allStates.length) * 100 : 0}%`,
                }}
              />
            </div>
            <div className="mt-2 text-sm text-gray-400 text-right">
              {completedStates.length + 1}
              {' '}
              of
              {' '}
              {allStates.length}
              {' '}
              phases
            </div>
          </div>
        </div>

        {/* State Cards */}
        <div className="space-y-4">
          {allStates.map((state: string, index: number) => {
            const status = getStateStatus(state);
            const emoji = getStateEmoji(state);

            return (
              <div
                key={state}
                className={`
                  p-4 rounded-lg border-2 transition-all duration-300
                  ${
                    status === "failed"
                      ? "border-red-500 bg-red-500/10"
                      : status === "current"
                        ? "border-blue-500 bg-blue-500/10"
                        : status === "completed"
                          ? "border-green-500 bg-green-500/10"
                          : "border-gray-700 bg-gray-800/50"
                  }
                `}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-4 flex-1">
                    {/* Step Number */}
                    <div
                      className={`
                        w-10 h-10 rounded-full flex items-center justify-center font-bold flex-shrink-0
                        ${
                          status === "failed"
                            ? "bg-red-500 text-white"
                            : status === "current"
                              ? "bg-blue-500 text-white"
                              : status === "completed"
                                ? "bg-green-500 text-white"
                                : "bg-gray-700 text-gray-400"
                        }
                      `}
                    >
                      {status === "failed" ? "✗" : status === "completed" ? "✓" : index + 1}
                    </div>

                    {/* State Info */}
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-2xl">{emoji}</span>
                        <h3 className="text-lg font-semibold text-white capitalize">{state}</h3>
                      </div>
                      <p className="text-sm text-gray-400 mt-1">
                        {status === "failed"
                          ? "Failed - Needs Attention"
                          : status === "completed"
                            ? "Completed"
                            : status === "current"
                              ? "In Progress"
                              : "Pending"}
                      </p>

                      {/* Show tools for current phase */}
                      {status === "current" && currentPhaseTools.length > 0 && (
                        <div className="mt-2">
                          <p className="text-xs text-gray-500 mb-1">Available Tools:</p>
                          <div className="flex flex-wrap gap-1">
                            {currentPhaseTools.map((tool) => (
                              <span
                                key={tool}
                                className="px-2 py-0.5 bg-blue-500/20 text-blue-300 text-xs rounded"
                              >
                                {tool}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Status Badge */}
                  {status === "current" && (
                    <div className="flex items-center gap-2 flex-shrink-0">
                      <div className="w-2 h-2 bg-blue-500 rounded-full animate-pulse" />
                      <span className="text-blue-400 text-sm font-medium">
                        Active
                      </span>
                    </div>
                  )}
                  {status === "failed" && (
                    <div className="flex items-center gap-2 flex-shrink-0">
                      <span className="text-red-400 text-sm font-medium">
                        Failed
                      </span>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* Current Agent Info */}
        {currentAgent && currentAgent.tools && currentAgent.tools.length > 0 && (
          <div className="mt-8 p-4 bg-purple-500/10 rounded-lg border border-purple-500/30">
            <h3 className="text-lg font-semibold text-white mb-3 flex items-center gap-2">
              <span className="text-purple-400">🤖</span>
              Current Agent: {currentAgent.name}
            </h3>
            <div className="space-y-3 text-sm">
              <div>
                <span className="text-gray-400">Role:</span>
                {' '}
                <span className="text-gray-200">{currentAgent.role}</span>
              </div>
              <div>
                <span className="text-gray-400">All Configured Tools:</span>
                <div className="flex flex-wrap gap-2 mt-2">
                  {currentAgent.tools.map((tool) => (
                    <span
                      key={tool}
                      className={`px-3 py-1 rounded text-xs ${
                        currentPhaseTools.includes(tool)
                          ? "bg-purple-500/30 text-purple-200 border border-purple-500"
                          : "bg-gray-700 text-gray-400"
                      }`}
                    >
                      {tool}
                      {currentPhaseTools.includes(tool) && " ✓"}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Workflow Details */}
        {workflowState.workflow_config && workflowState.workflow_config.states && (
          <div className="mt-8 p-4 bg-gray-800/50 rounded-lg border border-gray-700">
            <h3 className="text-lg font-semibold text-white mb-3">
              Workflow Configuration
            </h3>
            <div className="space-y-2 text-sm">
              {Object.entries(workflowState.workflow_config.states || {}).map(([stateName, stateConfig]) => (
                <div key={stateName} className="flex items-start gap-2">
                  <span className="text-gray-400 min-w-[100px] capitalize">
                    {stateName}
                    :
                  </span>
                  <div className="flex-1">
                    {stateConfig.type && (
                      <div className="text-gray-300">
                        Type:
                        {' '}
                        <span className="text-purple-400">{stateConfig.type}</span>
                      </div>
                    )}
                    {stateConfig.agent && (
                      <div className="text-gray-300">
                        Agent:
                        {' '}
                        <span className="text-blue-400">{stateConfig.agent}</span>
                      </div>
                    )}
                    {stateConfig.transitions && stateConfig.transitions.length > 0 && (
                      <div className="text-gray-300 mt-1">
                        Next:
                        {' '}
                        {stateConfig.transitions
                          .map((t) => t.target || t.next || '')
                          .filter((n) => n)
                          .join(", ")}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Workflow Memory (Debug Panel) */}
        {Object.keys(workflowMemory).length > 0 && (
          <div className="mt-8 p-4 bg-gray-900/50 rounded-lg border border-gray-800">
            <h3 className="text-sm font-semibold text-gray-400 mb-2 flex items-center gap-2">
              <span>🔍</span>
              Workflow Memory (Debug)
            </h3>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-2 text-xs">
              {Object.entries(workflowMemory).map(([key, value]) => (
                <div key={key} className="flex items-center justify-between bg-gray-800/50 px-2 py-1 rounded">
                  <span className="text-gray-400">{key}:</span>
                  <span className={value ? "text-green-400" : "text-gray-600"}>
                    {value ? "✓" : "✗"}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default WorkflowTab;
