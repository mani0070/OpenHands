#!/usr/bin/env python3
"""
Standalone Jira MCP SSE Server for OpenHands
Runs on your host machine so OpenHands container can connect to it.

Usage:
    # Set environment variables first:
    export JIRA_SITE="https://developer-mani.atlassian.net"
    export JIRA_EMAIL="c.manimaran@gmail.com"
    export JIRA_TOKEN="your-token-here"

    # Then run:
    python run_jira_mcp_server.py --port 8080

    # OpenHands will connect via: http://host.docker.internal:8080/mcp/sse
"""
import argparse
import asyncio
import json
import os
import sys

# Ensure we can import jira
try:
    from jira import JIRA
except ImportError:
    print("ERROR: jira library not installed. Install with: pip install jira")
    sys.exit(1)

try:
    from mcp.server import Server
    from mcp.server.sse import SseServerTransport
    import mcp.types as types
    import uvicorn
except ImportError:
    print("ERROR: Required MCP libraries not installed.")
    print("Install with: pip install mcp uvicorn")
    sys.exit(1)


# Jira client (lazy initialization)
_jira = None


def get_jira():
    global _jira
    if _jira is None:
        site = os.getenv("JIRA_SITE")
        email = os.getenv("JIRA_EMAIL")
        token = os.getenv("JIRA_TOKEN")
        print(f"DEBUG: JIRA_SITE={site}")
        print(f"DEBUG: JIRA_EMAIL={email}")
        print(f"DEBUG: JIRA_TOKEN={'SET' if token else 'NOT SET'}")

        if not all([site, email, token]):
            print("DEBUG: Missing one or more Jira environment variables!")
            raise ValueError("Missing required environment variables: JIRA_SITE, JIRA_EMAIL, JIRA_TOKEN")

        try:
            _jira = JIRA(
                server=site,
                basic_auth=(email, token)
            )
            print("DEBUG: Jira client initialized successfully.")
            myself = _jira.myself()
            print(f"DEBUG: Jira API user: {myself.get('displayName', myself)}")
        except Exception as e:
            print(f"DEBUG: Error initializing Jira client: {e}")
            raise
    return _jira

# Create MCP server
app_mcp = Server("jira-mcp-server")

@app_mcp.list_tools()
async def list_tools():
    return [
        types.Tool(
            name="jira_search_issues",
            description="Search Jira issues using JQL (Jira Query Language). Returns up to 50 matching issues.",
            inputSchema={
                "type": "object",
                "properties": {
                    "jql": {
                        "type": "string",
                        "description": "JQL query string (e.g., 'project = PROJ AND status = Open')"
                    }
                },
                "required": ["jql"]
            }
        ),
        types.Tool(
            name="jira_create_issue",
            description="Create a new Jira issue in the specified project.",
            inputSchema={
                "type": "object",
                "properties": {
                    "project": {
                        "type": "string",
                        "description": "Project key (e.g., 'PROJ')"
                    },
                    "summary": {
                        "type": "string",
                        "description": "Issue summary/title"
                    },
                    "issuetype": {
                        "type": "string",
                        "description": "Issue type (default: 'Task')",
                        "default": "Task"
                    }
                },
                "required": ["project", "summary"]
            }
        ),
        types.Tool(
            name="jira_add_comment",
            description="Add a comment to an existing Jira issue.",
            inputSchema={
                "type": "object",
                "properties": {
                    "issue_key": {
                        "type": "string",
                        "description": "Issue key (e.g., 'PROJ-123')"
                    },
                    "comment": {
                        "type": "string",
                        "description": "Comment text"
                    }
                },
                "required": ["issue_key", "comment"]
            }
        ),
        types.Tool(
            name="jira_transition",
            description="Change the status of a Jira issue (e.g., move to 'In Progress', 'Done').",
            inputSchema={
                "type": "object",
                "properties": {
                    "issue_key": {
                        "type": "string",
                        "description": "Issue key (e.g., 'PROJ-123')"
                    },
                    "status": {
                        "type": "string",
                        "description": "Target status name (e.g., 'In Progress', 'Done')"
                    }
                },
                "required": ["issue_key", "status"]
            }
        )
    ]

@app_mcp.call_tool()
async def call_tool(name: str, arguments: dict):
    try:
        jira = get_jira()

        if name == "jira_search_issues":
            jql = arguments["jql"]
            print(f"DEBUG: Searching Jira with JQL: {jql}")
            issues = jira.search_issues(jql, maxResults=50)
            print(f"DEBUG: Found {len(issues)} issues")
            results = []
            for issue in issues:
                # Get comments
                comments = []
                try:
                    comments = [
                        {"author": c.author.displayName, "body": c.body, "created": c.created}
                        for c in jira.comments(issue.key)
                    ]
                except Exception as e:
                    print(f"DEBUG: Error fetching comments for {issue.key}: {e}")
                # Get description, assignee, reporter, created, updated, etc.
                fields = issue.fields
                result = {
                    "key": issue.key,
                    "summary": getattr(fields, "summary", None),
                    "status": getattr(fields.status, "name", None),
                    "description": getattr(fields, "description", None),
                    "assignee": getattr(fields.assignee, "displayName", None) if getattr(fields, "assignee", None) else None,
                    "reporter": getattr(fields.reporter, "displayName", None) if getattr(fields, "reporter", None) else None,
                    "created": getattr(fields, "created", None),
                    "updated": getattr(fields, "updated", None),
                    "comments": comments
                }
                results.append(result)
            return [types.TextContent(type="text", text=json.dumps(results, indent=2))]

        elif name == "jira_create_issue":
            issue = jira.create_issue(
                project=arguments["project"],
                summary=arguments["summary"],
                issuetype=arguments.get("issuetype", "Task")
            )
            return [types.TextContent(type="text", text=f"Created {issue.key}")]

        elif name == "jira_add_comment":
            jira.add_comment(arguments["issue_key"], arguments["comment"])
            return [types.TextContent(type="text", text=f"Comment added to {arguments['issue_key']}")]

        elif name == "jira_transition":
            transitions = jira.transitions(arguments["issue_key"])
            target = next(
                (t for t in transitions if t["name"].lower() == arguments["status"].lower()),
                None
            )
            if target:
                jira.transition_issue(arguments["issue_key"], target["id"])
                return [types.TextContent(type="text", text=f"Moved {arguments['issue_key']} → {arguments['status']}")]
            else:
                return [types.TextContent(type="text", text=f"Status '{arguments['status']}' not found")]

        else:
            raise ValueError(f"Unknown tool: {name}")

    except Exception as e:
        print(f"DEBUG: Jira MCP error: {e}")
        return [types.TextContent(type="text", text=f"Error: {str(e)}")]

async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Jira MCP Server with SSE Transport")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8080, help="Port to bind to")
    args = parser.parse_args()

    print("=" * 60)
    print("Starting Jira MCP SSE Server")
    print("=" * 60)
    print(f"Host: {args.host}")
    print(f"Port: {args.port}")
    print(f"SSE Endpoint: http://localhost:{args.port}/mcp/sse")
    print(f"For OpenHands: http://host.docker.internal:{args.port}/mcp/sse")
    print("=" * 60)
    print()

    # Verify environment variables
    required_env = ["JIRA_SITE", "JIRA_EMAIL", "JIRA_TOKEN"]
    missing = [env for env in required_env if not os.getenv(env)]
    if missing:
        print(f"ERROR: Missing environment variables: {', '.join(missing)}")
        print("\nSet them with:")
        for env in missing:
            print(f"  export {env}=<value>")
        sys.exit(1)

    # Create SSE transport
    sse = SseServerTransport("/mcp/sse")

    # Create ASGI app that routes SSE requests properly
    async def sse_asgi_app(scope, receive, send):
        """ASGI app that handles SSE transport."""
        if scope["type"] == "http" and scope["path"] == "/mcp/sse":
            if scope["method"] == "GET":
                # GET request - establish SSE connection
                async with sse.connect_sse(scope, receive, send) as streams:
                    await app_mcp.run(
                        streams[0],
                        streams[1],
                        app_mcp.create_initialization_options()
                    )
            elif scope["method"] == "POST":
                # POST request - handle MCP message (this sends response itself)
                await sse.handle_post_message(scope, receive, send)
        else:
            # 404 for other paths
            await send({
                "type": "http.response.start",
                "status": 404,
                "headers": [[b"content-type", b"text/plain"]],
            })
            await send({
                "type": "http.response.body",
                "body": b"Not Found",
            })

    # Run server
    config = uvicorn.Config(
        sse_asgi_app,
        host=args.host,
        port=args.port,
        log_level="info"
    )
    server = uvicorn.Server(config)
    await server.serve()


if __name__ == "__main__":
    asyncio.run(main())