# OpenHands Architecture & Workflow

This document provides a comprehensive overview of the OpenHands architecture, component interactions, and data flow.

## Table of Contents
- [System Overview](#system-overview)
- [Architecture Diagram](#architecture-diagram)
- [Component Details](#component-details)
- [Workflow Sequence](#workflow-sequence)
- [Data Flow](#data-flow)
- [Technology Stack](#technology-stack)

## System Overview

OpenHands is an AI-driven development platform that enables autonomous software engineering through an agent-based architecture. The system consists of:

- **Frontend UI**: React-based single-page application
- **Backend API**: FastAPI server with WebSocket support
- **Agent System**: AI-powered agent with tool calling capabilities
- **Sandbox Environment**: Docker-based isolated execution environment
- **LLM Integration**: Multi-provider LLM support (OpenAI, Anthropic)

## Architecture Diagram

```mermaid
graph TB
    subgraph "Client Layer"
        UI[React Frontend<br/>Port 3001]
        Browser[Web Browser]
    end

    subgraph "API Layer"
        FastAPI[FastAPI Server<br/>Port 3000]
        WebSocket[WebSocket Handler]
        REST[REST Endpoints]
    end

    subgraph "Core Services"
        ConvMgr[Conversation Manager]
        SandboxSvc[Sandbox Service]
        EventSvc[Event Service]
        SecuritySvc[Security Analyzer]
    end

    subgraph "Agent System"
        Controller[Agent Controller]
        Agent[CodeAct Agent]
        State[State Manager]
        Memory[Conversation Memory]
        Condenser[Memory Condenser]
    end

    subgraph "LLM Integration"
        LLMRouter[LLM Router]
        OpenAI[OpenAI GPT-4o]
        Claude[Anthropic Claude]
        Provider[LiteLLM Provider]
    end

    subgraph "Sandbox Environment"
        Docker[Docker Engine]
        Runtime[Runtime Container<br/>nikolaik image]
        AgentServer[Agent Server<br/>Port 60000]
        Workspace[Workspace Mount<br/>/opt/workspace_base]
        Tools[Agent Tools]
    end

    subgraph "Execution Tools"
        Bash[Bash Tool<br/>cmd_run]
        IPython[IPython Tool<br/>Jupyter]
        FileEdit[File Edit Tool<br/>str_replace]
        Browser2[Browser Tool<br/>web interaction]
        Finish[Finish Tool]
    end

    subgraph "Storage Layer"
        DB[(SQLite Database)]
        FileStore[File Store<br/>~/.openhands]
        ConfigFile[config.toml]
    end

    subgraph "Event System"
        EventStream[Event Stream]
        Actions[Actions]
        Observations[Observations]
        EventLog[Event Log]
    end

    Browser -->|HTTP/WS| UI
    UI -->|REST API| FastAPI
    UI -->|WebSocket| WebSocket
    
    FastAPI --> REST
    REST --> ConvMgr
    REST --> SandboxSvc
    REST --> SecuritySvc
    
    WebSocket --> EventSvc
    ConvMgr --> Controller
    
    Controller -->|Manages| Agent
    Controller -->|Updates| State
    Controller -->|Uses| EventStream
    
    Agent -->|Calls| LLMRouter
    Agent -->|Maintains| Memory
    Agent -->|Generates| Actions
    
    Memory -->|Compresses| Condenser
    
    LLMRouter -->|Routes to| Provider
    Provider -->|API Call| OpenAI
    Provider -->|API Call| Claude
    
    SandboxSvc -->|Creates/Manages| Docker
    Docker -->|Runs| Runtime
    Runtime -->|Hosts| AgentServer
    Runtime -->|Mounts| Workspace
    
    AgentServer -->|Provides| Tools
    Tools --> Bash
    Tools --> IPython
    Tools --> FileEdit
    Tools --> Browser2
    Tools --> Finish
    
    Controller -->|Executes via| AgentServer
    Actions -->|Sent to| AgentServer
    AgentServer -->|Returns| Observations
    
    EventStream -->|Logs| EventLog
    Actions -.->|Recorded in| EventStream
    Observations -.->|Recorded in| EventStream
    
    ConvMgr -->|Stores| DB
    State -->|Persists to| DB
    FileStore -.->|Stores| DB
    
    FastAPI -->|Reads| ConfigFile
    LLMRouter -->|Uses| ConfigFile
    SandboxSvc -->|Uses| ConfigFile
    
    Docker -->|Volume Mount| FileStore
    Docker -->|Socket| FastAPI
    
    SecuritySvc -->|Validates| Actions
    
    classDef frontend fill:#61dafb,stroke:#333,stroke-width:2px,color:#000
    classDef backend fill:#ff6b6b,stroke:#333,stroke-width:2px,color:#fff
    classDef agent fill:#4ecdc4,stroke:#333,stroke-width:2px,color:#000
    classDef llm fill:#ffe66d,stroke:#333,stroke-width:2px,color:#000
    classDef sandbox fill:#95e1d3,stroke:#333,stroke-width:2px,color:#000
    classDef storage fill:#f38181,stroke:#333,stroke-width:2px,color:#fff
    classDef events fill:#aa96da,stroke:#333,stroke-width:2px,color:#fff
    
    class UI,Browser frontend
    class FastAPI,WebSocket,REST,ConvMgr,SandboxSvc,SecuritySvc backend
    class Controller,Agent,State,Memory,Condenser agent
    class LLMRouter,OpenAI,Claude,Provider llm
    class Docker,Runtime,AgentServer,Workspace,Tools,Bash,IPython,FileEdit,Browser2,Finish sandbox
    class DB,FileStore,ConfigFile storage
    class EventStream,Actions,Observations,EventLog events
```

## Component Details

### 1. Client Layer

#### React Frontend (Port 3001)
- **Technology**: React 18 + React Router 7 + Vite
- **Purpose**: User interface for interacting with OpenHands
- **Features**:
  - Real-time updates via WebSocket
  - Chat interface for task input
  - File browser and editor
  - Execution log viewer
  - Settings management

#### Web Browser
- Standard web browser accessing the frontend
- Supports modern JavaScript features
- WebSocket support required

### 2. API Layer

#### FastAPI Server (Port 3000)
- **Technology**: FastAPI + Uvicorn
- **Purpose**: Main backend server
- **Responsibilities**:
  - HTTP REST API endpoints
  - WebSocket connections for real-time updates
  - Request routing and validation
  - Authentication and authorization
  - Session management

#### REST Endpoints
Key API routes:
- `/api/conversations` - Conversation management
- `/api/sandboxes` - Sandbox lifecycle
- `/api/files` - File operations
- `/api/settings` - Configuration management
- `/api/health` - Health checks

#### WebSocket Handler
- Real-time bidirectional communication
- Event streaming to frontend
- Action execution status updates
- Live logs and output

### 3. Core Services

#### Conversation Manager
- **Purpose**: Manages conversation lifecycle
- **Responsibilities**:
  - Create/start/stop conversations
  - Track conversation state
  - Coordinate between UI and agent
  - Persist conversation history

#### Sandbox Service
- **Purpose**: Manages sandbox containers
- **Types**:
  - `DockerSandboxService` - Local Docker containers
  - `RemoteSandboxService` - Remote runtime instances
  - `ProcessSandboxService` - Process-based sandboxes
- **Operations**:
  - `start_sandbox()` - Create new sandbox
  - `pause_sandbox()` - Pause running sandbox
  - `resume_sandbox()` - Resume paused sandbox
  - `delete_sandbox()` - Clean up sandbox

#### Event Service
- **Purpose**: Event stream management
- **Features**:
  - Event logging and persistence
  - Event subscription/notification
  - Event replay capabilities
  - Event filtering and search

#### Security Analyzer
- **Purpose**: Validates actions for security risks
- **Checks**:
  - Command injection prevention
  - File system access validation
  - Network request filtering
  - Sensitive data protection

### 4. Agent System

#### Agent Controller
- **File**: `openhands/controller/agent_controller.py`
- **Purpose**: Orchestrates agent execution loop
- **Responsibilities**:
  - Initialize and manage agent lifecycle
  - Execute action-observation loop
  - Handle errors and retries
  - Manage agent state transitions
  - Coordinate with sandbox and LLM

**Execution Loop**:
```
1. Get action from agent
2. Validate action (security check)
3. Execute action in sandbox
4. Collect observation
5. Update agent with observation
6. Check termination conditions
7. Repeat or finish
```

#### CodeAct Agent
- **File**: `openhands/agenthub/codeact_agent/codeact_agent.py`
- **Purpose**: Main AI agent implementation
- **Capabilities**:
  - Natural language understanding
  - Task planning and decomposition
  - Tool selection and usage
  - Error recovery
  - Context management

**Available Tools**:
- `cmd_run` - Execute bash commands
- `ipython` - Run Python code
- `str_replace_editor` - Edit files
- `browse` - Web browsing
- `finish` - Complete task
- `think` - Internal reasoning

#### State Manager
- **Purpose**: Tracks agent state and progress
- **States**:
  - `INIT` - Initial state
  - `RUNNING` - Agent executing
  - `AWAITING_USER_INPUT` - Waiting for user
  - `FINISHED` - Task completed
  - `STOPPED` - Manually stopped
  - `ERROR` - Error occurred

#### Conversation Memory
- **Purpose**: Maintains conversation context
- **Features**:
  - Message history storage
  - Context window management
  - Token counting
  - Message retrieval

#### Memory Condenser
- **Purpose**: Compress conversation history
- **When**: Context window approaching limit
- **How**: Summarize older messages while preserving recent context

### 5. LLM Integration

#### LLM Router
- **Purpose**: Route requests to appropriate LLM provider
- **Features**:
  - Multi-provider support
  - Fallback mechanisms
  - Load balancing
  - Cost tracking

#### LiteLLM Provider
- **Technology**: LiteLLM library
- **Purpose**: Unified interface for multiple LLM providers
- **Supported Providers**:
  - OpenAI (GPT-4, GPT-3.5)
  - Anthropic (Claude 3.5 Sonnet, Claude 3 Opus)
  - Azure OpenAI
  - Google (Gemini)
  - Ollama (local models)

#### Configuration
Located in `config.toml`:
```toml
[llm]
model = "gpt-4o"
api_key = "sk-..."
base_url = "https://api.openai.com/v1/models"
```

### 6. Sandbox Environment

#### Docker Engine
- **Purpose**: Container runtime
- **Requirements**:
  - Docker Desktop 20.10+ or Docker Engine
  - Docker socket access (`/var/run/docker.sock`)
  - Sufficient resources (4GB+ RAM, 2+ CPUs)

#### Runtime Container
- **Image**: `docker.openhands.dev/openhands/runtime:0.62-nikolaik`
- **Base**: nikolaik/python-nodejs (Python + Node.js)
- **Features**:
  - Python 3.11+
  - Node.js 20+
  - Jupyter kernel
  - Common development tools
  - Agent server

#### Agent Server (Port 60000)
- **Purpose**: Execution engine inside sandbox
- **Responsibilities**:
  - Execute bash commands
  - Run IPython code
  - File system operations
  - Browser automation
  - Return observations

#### Workspace Mount
- **Host Path**: `./workspace` (configurable)
- **Container Path**: `/opt/workspace_base`
- **Purpose**: Persistent file storage
- **Access**: Read/write from both host and container

#### Agent Tools
Tools available to the agent for task execution:

##### Bash Tool
- Execute shell commands
- Capture stdout/stderr
- Handle timeouts
- Support for pipes and redirects

##### IPython Tool
- Execute Python code
- Jupyter kernel integration
- Variable persistence across cells
- Rich output support (images, plots)

##### File Edit Tool
- String replacement editing
- Multi-file support
- Syntax validation
- Backup creation

##### Browser Tool
- Web page navigation
- Element interaction
- Content extraction
- Screenshot capture

##### Finish Tool
- Signal task completion
- Return final result
- Clean up resources

### 7. Event System

#### Event Stream
- **Purpose**: Log all system events
- **Features**:
  - Ordered event sequence
  - Event persistence
  - Replay capability
  - Subscription support

#### Actions
Events representing agent intentions:
- `CmdRunAction` - Run bash command
- `IPythonRunCellAction` - Execute Python
- `FileEditAction` - Edit file
- `BrowseInteractiveAction` - Browse web
- `AgentFinishAction` - Complete task
- `MessageAction` - Send message

#### Observations
Events representing execution results:
- `CmdOutputObservation` - Command output
- `IPythonRunCellObservation` - Python execution result
- `FileEditObservation` - File edit result
- `BrowserOutputObservation` - Browser result
- `ErrorObservation` - Error details
- `AgentDelegateObservation` - Delegation result

#### Event Log
- Persistent storage of all events
- Searchable and filterable
- Used for debugging and analysis
- Supports event replay for development

### 8. Storage Layer

#### SQLite Database
- **Location**: `~/.openhands/openhands.db`
- **Purpose**: Application data persistence
- **Tables**:
  - `conversations` - Conversation metadata
  - `events` - Event log
  - `sandboxes` - Sandbox information
  - `users` - User data (if enabled)

#### File Store
- **Location**: `~/.openhands/`
- **Contents**:
  - Database file
  - User preferences
  - Cached data
  - Logs

#### Configuration File
- **Location**: `./config.toml` (repository root)
- **Purpose**: Application configuration
- **Sections**:
  - `[core]` - Core settings
  - `[llm]` - LLM provider configuration
  - `[agent]` - Agent behavior settings
  - `[security]` - Security settings
  - `[sandbox]` - Sandbox configuration

## Workflow Sequence

### Task Execution Flow

```mermaid
sequenceDiagram
    participant User
    participant Frontend
    participant FastAPI
    participant Controller
    participant Agent
    participant LLM
    participant Sandbox
    participant Tools
    
    User->>Frontend: Enter task/prompt
    Frontend->>FastAPI: POST /conversation/start
    FastAPI->>Controller: Create conversation
    
    Controller->>Sandbox: Start sandbox container
    Sandbox-->>Controller: Sandbox ready (ID + session key)
    
    Controller->>Agent: Initialize with task
    Agent->>Controller: Ready
    
    loop Agent Execution Loop
        Controller->>Agent: Get next action
        Agent->>LLM: Generate action from context
        LLM-->>Agent: Action (bash/ipython/edit/browse)
        
        Agent->>Controller: Return action
        Controller->>Sandbox: Execute action via AgentServer
        Sandbox->>Tools: Run tool (bash/ipython/etc)
        Tools-->>Sandbox: Tool result
        Sandbox-->>Controller: Observation
        
        Controller->>Agent: Update with observation
        Agent->>Agent: Update memory & state
        
        alt Task Complete
            Agent->>Controller: AgentFinishAction
            Controller->>FastAPI: Task completed
            FastAPI->>Frontend: Success response
            Frontend->>User: Show results
        else Need More Actions
            Agent->>Controller: Continue loop
        else Error Occurred
            Sandbox-->>Controller: ErrorObservation
            Controller->>Agent: Handle error
        end
    end
    
    Controller->>Sandbox: Pause/Stop sandbox
    Sandbox-->>Controller: Sandbox paused
```

### Sandbox Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Creating: start_sandbox()
    Creating --> Starting: Container created
    Starting --> Running: Agent server ready
    Running --> Paused: pause_sandbox()
    Paused --> Running: resume_sandbox()
    Running --> Stopping: Task complete
    Paused --> Stopping: delete_sandbox()
    Stopping --> [*]: Container removed
    
    Running --> Error: Container crash
    Starting --> Error: Startup failure
    Error --> [*]: Cleanup
```

### Agent State Transitions

```mermaid
stateDiagram-v2
    [*] --> INIT: Create agent
    INIT --> RUNNING: Start task
    RUNNING --> RUNNING: Execute action
    RUNNING --> AWAITING_USER_INPUT: Need user input
    AWAITING_USER_INPUT --> RUNNING: User responds
    RUNNING --> FINISHED: Task complete
    RUNNING --> ERROR: Error occurred
    RUNNING --> STOPPED: User stops
    ERROR --> RUNNING: Retry
    ERROR --> FINISHED: Give up
    FINISHED --> [*]
    STOPPED --> [*]
```

## Data Flow

### Complete Data Flow Architecture

```mermaid
flowchart LR
    subgraph Input
        A[User Input]
        B[GitHub Issue]
        C[File Upload]
    end
    
    subgraph Processing
        D[API Layer]
        E[Agent Controller]
        F[Event Stream]
        G[LLM Provider]
        H[Agent Logic]
    end
    
    subgraph Execution
        I[Sandbox Runtime]
        J[Bash Shell]
        K[IPython Kernel]
        L[File System]
        M[Browser]
    end
    
    subgraph Output
        N[File Changes]
        O[Command Output]
        P[Task Result]
        Q[Error Reports]
    end
    
    subgraph Storage
        R[(Database)]
        S[Workspace]
        T[Config]
    end
    
    A --> D
    B --> D
    C --> D
    
    D --> E
    E <--> F
    E <--> H
    H <--> G
    
    E --> I
    I --> J
    I --> K
    I --> L
    I --> M
    
    J --> O
    K --> O
    L --> N
    M --> O
    
    O --> E
    N --> E
    
    E --> P
    E --> Q
    
    P --> D
    Q --> D
    
    E <--> R
    I <--> S
    E <--> T
    
    style Input fill:#e1f5ff
    style Processing fill:#fff3e0
    style Execution fill:#e8f5e9
    style Output fill:#fce4ec
    style Storage fill:#f3e5f5
```

### Message Flow Example

**User Request**: "Create a Python script that calculates Fibonacci numbers"

1. **Frontend → Backend**
   ```json
   POST /api/conversations
   {
     "task": "Create a Python script that calculates Fibonacci numbers",
     "agent": "CodeActAgent"
   }
   ```

2. **Controller → Agent**
   - Initialize agent with task
   - Set up conversation memory
   - Start execution loop

3. **Agent → LLM**
   ```json
   {
     "messages": [
       {"role": "system", "content": "You are CodeAct agent..."},
       {"role": "user", "content": "Create a Python script..."}
     ],
     "tools": ["cmd_run", "ipython", "str_replace_editor", ...]
   }
   ```

4. **LLM → Agent**
   ```json
   {
     "tool_calls": [{
       "name": "str_replace_editor",
       "arguments": {
         "command": "create",
         "path": "fibonacci.py",
         "file_text": "def fibonacci(n):\n    ..."
       }
     }]
   }
   ```

5. **Agent → Sandbox**
   - Send `FileEditAction` to sandbox
   - Agent server executes file creation

6. **Sandbox → Agent**
   ```json
   {
     "observation": "File created successfully",
     "content": "fibonacci.py",
     "exit_code": 0
   }
   ```

7. **Agent → LLM** (next iteration)
   - Include previous observation
   - Request next action

8. **Final: Agent → Frontend**
   ```json
   {
     "status": "finished",
     "result": "Created fibonacci.py with implementation",
     "files_changed": ["fibonacci.py"]
   }
   ```

## Technology Stack

### Frontend
- **Framework**: React 18
- **Router**: React Router 7
- **Build Tool**: Vite 5
- **Language**: TypeScript 5
- **Styling**: Tailwind CSS
- **State Management**: React Context + Hooks
- **WebSocket**: Native WebSocket API

### Backend
- **Framework**: FastAPI 0.104+
- **Server**: Uvicorn
- **Language**: Python 3.12+
- **Dependency Management**: Poetry
- **Database**: SQLAlchemy + SQLite
- **WebSocket**: FastAPI WebSocket
- **HTTP Client**: httpx (for remote services)

### Agent System
- **Agent Framework**: Custom (OpenHands)
- **LLM Integration**: LiteLLM
- **Function Calling**: Tool-based architecture
- **Memory Management**: Custom condenser

### Sandbox
- **Container Runtime**: Docker 20.10+
- **Base Image**: nikolaik/python-nodejs
- **Python**: 3.11+
- **Node.js**: 20+
- **Jupyter**: IPython kernel
- **Shell**: Bash

### LLM Providers
- **OpenAI**: GPT-4o, GPT-4-turbo, GPT-3.5-turbo
- **Anthropic**: Claude 3.5 Sonnet, Claude 3 Opus
- **Azure OpenAI**: Available
- **Google**: Gemini models
- **Ollama**: Local model support

### Development Tools
- **Version Control**: Git
- **Package Manager**: Poetry (Python), npm (Node.js)
- **Testing**: pytest, vitest
- **Linting**: ruff (Python), ESLint (TypeScript)
- **Formatting**: black (Python), Prettier (TypeScript)
- **Type Checking**: mypy (Python), TypeScript

### Infrastructure
- **Containerization**: Docker + Docker Compose
- **Networking**: Bridge network with host gateway
- **Storage**: Volume mounts, Docker volumes
- **Logging**: Python logging + custom logger
- **Monitoring**: Optional (Application Insights, etc.)

## Security Considerations

### Sandbox Isolation
- Docker container isolation
- Limited file system access
- Network restrictions (configurable)
- Resource limits (CPU, memory)
- User permission separation

### Action Validation
- Security analyzer checks all actions
- Command injection prevention
- Path traversal protection
- Sensitive data filtering

### API Security
- Authentication (configurable)
- Rate limiting
- CORS configuration
- Input validation
- API key management

### Data Protection
- Configuration files (.gitignore)
- API keys in config.toml (not committed)
- Session keys for sandbox access
- Encrypted storage (optional)

## Performance Considerations

### Sandbox Management
- Sandbox pooling (planned)
- Lazy container start
- Pause instead of stop
- Resource cleanup
- Image caching

### Memory Management
- Conversation memory condensation
- Event log pruning
- Token counting and limits
- Context window optimization

### Network Optimization
- WebSocket for real-time updates
- Efficient event streaming
- Batch operations
- Caching strategies

## Deployment Options

### Local Development
```bash
make run
# Backend: http://127.0.0.1:3000
# Frontend: http://127.0.0.1:3001
```

### Docker Compose
```bash
docker-compose up
# All-in-one deployment
```

### Production
- Kubernetes deployment (available)
- Cloud platform support
- Scalable architecture
- Load balancing
- High availability

## Troubleshooting

### Common Issues

**Docker not running**
```bash
# Start Docker Desktop
open -a Docker
# Verify
docker ps
```

**Port conflicts**
```bash
# Check ports
lsof -i :3000
lsof -i :3001
# Kill processes or change ports
```

**Sandbox fails to start**
```bash
# Check Docker resources
docker info
# Pull runtime image
docker pull docker.openhands.dev/openhands/runtime:0.62-nikolaik
```

**LLM API errors**
- Verify API key in `config.toml`
- Check rate limits
- Validate model name
- Review base_url

## Future Enhancements

### Planned Features
- Multi-agent collaboration
- Enhanced memory system
- Plugin architecture
- Cloud sandbox support
- Team collaboration features
- Advanced debugging tools

### Scalability
- Distributed agent execution
- Sandbox pooling
- Load balancing
- Horizontal scaling
- Cloud-native deployment

## Resources

- **Documentation**: https://docs.openhands.dev
- **Repository**: https://github.com/OpenDevin/OpenHands
- **Community**: Discord, GitHub Discussions
- **Paper**: https://arxiv.org/abs/2511.03690

---

**Last Updated**: December 6, 2025
**Version**: OpenHands 0.62
**Maintainer**: OpenHands Team
