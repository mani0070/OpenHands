# Why MCP stdio_servers Aren't Loading in OpenHands

## Summary

Your MCP configuration in `config.toml` is **syntactically correct** and **properly mounted** into the OpenHands container, but **stdio_servers are not loading** because:

### The Root Cause

**stdio_servers execute INSIDE the OpenHands runtime container**, not on your host machine. Your configuration references:
- Python path: `/Users/manichand/agentic-ai-mani/.venv/bin/python3` 
- Server script: `/Users/manichand/agentic-ai-mani/opendevin/openhands-mcp/jira/server.py`

These paths **don't exist inside the runtime container**, so OpenHands silently skips loading them.

### Evidence from Logs

```
23:09:22 - openhands:WARNING: utils.py:320 - Added microagent stdio server: fetch
23:09:22 - openhands:INFO: action_execution_client.py:438 - [runtime f7a86f4eb07c4161ac2164c1f543637e] Updated MCP config: []
```

The empty array `[]` means no stdio servers from your config were loaded.

## Solutions

### ✅ RECOMMENDED: Option 1 - Use SSE Server (Easiest for Development)

Run your Jira MCP server on your **host machine** and connect via SSE:

**Step 1:** Install dependencies in your virtual environment
```bash
cd /Users/manichand/agentic-ai-mani
source .venv/bin/activate
pip install mcp starlette uvicorn jira
```

**Step 2:** Set environment variables
```bash
export JIRA_SITE="https://developer-mani.atlassian.net"
export JIRA_EMAIL="c.manimaran@gmail.com"
export JIRA_TOKEN="ATATT3xFfGF0_pWTaxoQ3CZ3d5C2i4KN0OYvdclCfwAiavNVsKBVSfSHkYavDPs_H2GxvrF2sh29iXYQHRyAAfEWiprjCj_zSRcpIBMD0VPHua27DRHK5zte-BomEwmwtedY2c6F7pJokWQD7_MWS6RmzBGPQPd0wDav-H9dWu9sLdf8zwsmm3s=D94A6FF6"
```

**Step 3:** Run the SSE server
```bash
python opendevin/run_jira_mcp_server.py --port 8080
```

**Step 4:** Update `config.toml`
```toml
[mcp]
# SSE servers run on your host, accessed via host.docker.internal
sse_servers = [
    "http://host.docker.internal:8080/mcp/sse"
]
```

**Step 5:** Restart OpenHands
```bash
cd opendevin
docker compose down
docker compose up -d
```

---

### Option 2 - Mount Your Code Into Runtime Container

Modify `docker-compose.yml` to pass volume mounts to the runtime container:

```yaml
services:
  openhands:
    # ... existing config ...
    environment:
      # ... existing env vars ...
      # Mount your MCP servers into the runtime container
      - SANDBOX_VOLUMES=/Users/manichand/agentic-ai-mani/opendevin/openhands-mcp:/mcp-servers:ro
```

Then update `config.toml`:
```toml
[mcp]
stdio_servers = [
    { "name" = "jira", "command" = "python3", "args" = ["/mcp-servers/jira/server.py"], "env" = { "JIRA_SITE" = "https://developer-mani.atlassian.net", "JIRA_EMAIL" = "c.manimaran@gmail.com", "JIRA_TOKEN" = "..." } }
]
```

**Note:** You'll also need to install the `jira` Python package in the runtime container.

---

### Option 3 - Build Custom Runtime Image

Create a Dockerfile that bundles your MCP server:

```dockerfile
FROM docker.openhands.dev/openhands/runtime:0.62-nikolaik

# Install dependencies
RUN pip install jira

# Copy MCP server code
COPY openhands-mcp/jira /opt/mcp-servers/jira
```

Build and configure:
```bash
docker build -f Dockerfile.custom-runtime -t openhands-runtime-jira:latest .
```

Update `docker-compose.yml`:
```yaml
environment:
  - SANDBOX_RUNTIME_CONTAINER_IMAGE=openhands-runtime-jira:latest
```

Update `config.toml`:
```toml
[mcp]
stdio_servers = [
    { "name" = "jira", "command" = "python3", "args" = ["/opt/mcp-servers/jira/server.py"], "env" = { "JIRA_SITE" = "...", "JIRA_EMAIL" = "...", "JIRA_TOKEN" = "..." } }
]
```

---

## What's Currently Working

✅ Config.toml is syntactically valid (TOML parses correctly)  
✅ Config file is mounted into OpenHands container at `/app/config.toml`  
✅ MCP system is functional (default MCP tools load successfully)  
✅ Docker Compose setup is correct

## What's Not Working

❌ Your Jira stdio_server isn't loading because the paths don't exist in the runtime container  
❌ The runtime container can't access your host machine's filesystem by default

## Recommended Next Steps

1. **Use Option 1 (SSE Server)** - fastest and easiest for development
2. Run the SSE server on your host: `python opendevin/run_jira_mcp_server.py --port 8080`  
3. Update config.toml to use `sse_servers` instead of `stdio_servers`
4. Restart OpenHands with `docker compose down && docker compose up -d`
5. Create a new session and verify Jira tools are available

## Additional Resources

- See `MCP_TROUBLESHOOTING.md` for detailed explanations
- The SSE server implementation is in `run_jira_mcp_server.py`
- Current config is in `config.toml`
