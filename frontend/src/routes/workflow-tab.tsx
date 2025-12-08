import { useEffect, useState } from "react";
import { useParams } from "react-router";

interface WorkflowStateConfig {
  agent?: string;
  transitions?: Array<{ target: string }>;
}

interface WorkflowState {
  workflow_enabled: boolean;
  workflow_name?: string;
  current_state?: string;
  completed_states?: string[];
  all_states?: string[];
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

  const { workflow_name: workflowName, current_state: currentState, completed_states: completedStates = [], all_states: allStates = [] } = workflowState;

  // Helper to determine state status
  const getStateStatus = (state: string): "completed" | "current" | "pending" => {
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
        </div>

        {/* Progress Bar */}
        <div className="mb-8">
          <div className="relative">
            <div className="h-2 bg-gray-700 rounded-full">
              <div
                className="h-2 bg-blue-500 rounded-full transition-all duration-500"
                style={{
                  width: `${((completedStates.length + 1) / allStates.length) * 100}%`,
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
                    status === "current"
                      ? "border-blue-500 bg-blue-500/10"
                      : status === "completed"
                        ? "border-green-500 bg-green-500/10"
                        : "border-gray-700 bg-gray-800/50"
                  }
                `}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-4">
                    {/* Step Number */}
                    <div
                      className={`
                        w-10 h-10 rounded-full flex items-center justify-center font-bold
                        ${
                          status === "current"
                            ? "bg-blue-500 text-white"
                            : status === "completed"
                              ? "bg-green-500 text-white"
                              : "bg-gray-700 text-gray-400"
                        }
                      `}
                    >
                      {status === "completed" ? "✓" : index + 1}
                    </div>

                    {/* State Info */}
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-2xl">{emoji}</span>
                        <h3 className="text-lg font-semibold text-white capitalize">{state}</h3>
                      </div>
                      <p className="text-sm text-gray-400 mt-1">
                        {status === "completed" ? "Completed" : status === "current" ? "In Progress" : "Pending"}
                      </p>
                    </div>
                  </div>

                  {/* Status Badge */}
                  {status === "current" && (
                    <div className="flex items-center gap-2">
                      <div className="w-2 h-2 bg-blue-500 rounded-full animate-pulse" />
                      <span className="text-blue-400 text-sm font-medium">
                        Active
                      </span>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* Workflow Details */}
        {workflowState.workflow_config && (
          <div className="mt-8 p-4 bg-gray-800/50 rounded-lg border border-gray-700">
            <h3 className="text-lg font-semibold text-white mb-3">
              Workflow Configuration
            </h3>
            <div className="space-y-2 text-sm">
              {Object.entries(workflowState.workflow_config.states).map(([stateName, stateConfig]) => (
                <div key={stateName} className="flex items-start gap-2">
                  <span className="text-gray-400 min-w-[100px] capitalize">
                    {stateName}
                    :
                  </span>
                  <div className="flex-1">
                    {stateConfig.agent && (
                      <div className="text-gray-300">
                        Agent:
                        {' '}
                        <span className="text-blue-400">{stateConfig.agent}</span>
                      </div>
                    )}
                    {stateConfig.transitions && (
                      <div className="text-gray-300 mt-1">
                        Next:
                        {' '}
                        {stateConfig.transitions.map((t) => t.target).join(", ")}
                      </div>
                    )}
                  </div>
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
