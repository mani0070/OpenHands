# MCP Configuration for OpenHands - Troubleshooting Guide

## Why Your Jira MCP Server Isn't Loading

### The Problem
Your `config.toml` has:
```toml
[mcp]
stdio_servers = [
    { "name" = "jira", "command" = "/Users/manichand/.../python3", "args" = [...], ... }
]
```

**This doesn't work** because:
1. **stdio_servers run INSIDE the OpenHands runtime container** (not on your host machine)
2. The path `/Users/manichand/agentic-ai-mani/.venv/bin/python3` doesn't exist inside the container
3. The file `/Users/manichand/agentic-ai-mani/opendevin/openhands-mcp/jira/server.py` doesn't exist inside the container

### Solutions

#### Option 1: Use SSE Server (RECOMMENDED for development)
Run your Jira MCP server on your host machine and connect via SSE:

1. **Install fastmcp** (if not already installed):
   ```bash
   cd /Users/manichand/agentic-ai-mani
   source .venv/bin/activate
   pip install fastmcp uvicorn starlette
   ```

2. **Create a proper SSE server**:
   See `run_jira_mcp_sse.py` (created separately)

3. **Run the server**:
   ```bash
   python opendevin/run_jira_mcp_sse.py --port 8080
   ```

4. **Update config.toml**:
   ```toml
   [mcp]
   sse_servers = [
       "http://host.docker.internal:8080/mcp/sse"
   ]
   ```

#### Option 2: Mount Your Code Into the Runtime Container
Modify `docker-compose.yml` to mount your Jira MCP code:

```yaml
services:
  openhands:
    # ... existing config ...
    environment:
      # Add environment variable to tell runtime to mount extra volumes
      - SANDBOX_VOLUMES=/Users/manichand/agentic-ai-mani/opendevin/openhands-mcp:/mcp-servers:ro
```

Then update `config.toml`:
```toml
[mcp]
stdio_servers = [
    { "name" = "jira", "command" = "python3", "args" = ["/mcp-servers/jira/server.py"], "env" = { "JIRA_SITE" = "https://developer-mani.atlassian.net", "JIRA_EMAIL" = "c.manimaran@gmail.com", "JIRA_TOKEN" = "..." } }
]
```

#### Option 3: Build Custom Runtime Image
Create a custom runtime image that includes your Jira MCP server:

1. Create `Dockerfile.custom-runtime`:
   ```dockerfile
   FROM docker.openhands.dev/openhands/runtime:0.62-nikolaik
   
   # Copy Jira MCP server
   COPY openhands-mcp/jira /opt/mcp-servers/jira
   
   # Install dependencies
   RUN pip install jira
   ```

2. Build and use it:
   ```bash
   docker build -f Dockerfile.custom-runtime -t openhands-runtime-jira:latest .
   ```

3. Update `docker-compose.yml`:
   ```yaml
   environment:
     - SANDBOX_RUNTIME_CONTAINER_IMAGE=openhands-runtime-jira:latest
   ```

4. Update `config.toml`:
   ```toml
   [mcp]
   stdio_servers = [
       { "name" = "jira", "command" = "python3", "args" = ["/opt/mcp-servers/jira/server.py"], "env" = { ... } }
   ]
   ```

## Current Status
- ✅ Config.toml is properly formatted (TOML parses correctly)
- ✅ Config file is mounted into the OpenHands container
- ❌ stdio_servers not loading because paths don't exist in runtime container
- ✅ MCP system is working (default MCP servers load successfully)

## Recommended Next Step
**Use Option 1 (SSE Server)** - it's the easiest for development and doesn't require rebuilding containers.
