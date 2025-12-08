"""
Test script for LangGraph POC

Tests the minimal LangGraph implementation with the "create hello.py" scenario.
"""

import asyncio
import os
import sys
from pathlib import Path

# Add openhands to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from openhands.controller.langgraph_poc import LangGraphPOCController
from openhands.core.config.openhands_config import OpenHandsConfig
from openhands.core.config.sandbox_config import SandboxConfig
from openhands.core.logger import openhands_logger as logger
from openhands.events import EventStream
from openhands.llm.llm_registry import LLMRegistry
from openhands.runtime import get_runtime_cls
from openhands.storage.memory import InMemoryFileStore


async def test_create_hello_py():
    """Test case: Create hello.py file with print('Hello World')."""
    
    print("\n" + "="*80)
    print("LangGraph POC Test: Create hello.py")
    print("="*80 + "\n")
    
    # Initialize configuration
    workspace_base = Path('/tmp/langgraph_poc_test')
    workspace_base.mkdir(parents=True, exist_ok=True)
    
    config = OpenHandsConfig(
        workspace_base=str(workspace_base),
        runtime='docker',
        default_agent='CodeActAgent',
        max_iterations=30,
        file_store='memory',
        sandbox=SandboxConfig(
            base_container_image='nikolaik/python-nodejs:python3.11-nodejs22',
            use_host_network=False,
        )
    )
    
    print(f"✓ Config initialized")
    print(f"  Workspace: {workspace_base}")
    
    # Initialize LLM
    llm_registry = LLMRegistry(config)
    llm_config = config.get_llm_config()
    llm = llm_registry.get_llm("agent_llm", llm_config)
    
    print(f"✓ LLM initialized: {llm_config.model}")
    
    # Initialize runtime
    file_store = InMemoryFileStore({})
    event_stream = EventStream('test', file_store)
    
    RuntimeCls = get_runtime_cls(config.runtime)
    runtime = RuntimeCls(
        config=config,
        event_stream=event_stream,
        llm_registry=llm_registry,
        sid='test',
    )
    
    print(f"✓ Runtime initialized: {config.runtime}")
    
    try:
        # Initialize runtime
        await runtime.ainit()
        print("✓ Runtime started")
        
        # Create controller
        controller = LangGraphPOCController(runtime=runtime, llm=llm)
        print("✓ LangGraph POC Controller created")
        
        # Define task
        task = "Create a file named hello.py that contains: print('Hello World')"
        print(f"\n📋 Task: {task}\n")
        
        # Run task
        print("🚀 Starting task execution...\n")
        result = controller.run_task(task, max_iterations=15)
        
        # Display results
        print("\n" + "="*80)
        print("RESULTS")
        print("="*80 + "\n")
        
        print(f"Task: {result['task']}")
        print(f"Completed: {result['completed']}")
        print(f"Error: {result.get('error', 'None')}")
        print(f"Messages: {len(result['messages'])} total")
        
        # Show conversation
        print("\n" + "-"*80)
        print("Conversation History:")
        print("-"*80 + "\n")
        
        for i, msg in enumerate(result['messages'], 1):
            msg_type = type(msg).__name__
            print(f"{i}. [{msg_type}]")
            if hasattr(msg, 'content'):
                content = str(msg.content)[:200]
                print(f"   Content: {content}")
            if hasattr(msg, 'tool_calls') and msg.tool_calls:
                print(f"   Tool Calls: {len(msg.tool_calls)}")
                for tc in msg.tool_calls:
                    print(f"     - {tc.get('name', 'unknown')}")
            print()
        
        # Verify file creation
        print("-"*80)
        print("Verification:")
        print("-"*80 + "\n")
        
        hello_py_path = config.workspace_base / 'hello.py'
        if hello_py_path.exists():
            print("✅ hello.py exists!")
            content = hello_py_path.read_text()
            print(f"   Content: {repr(content)}")
            
            if "print('Hello World')" in content or 'print("Hello World")' in content:
                print("✅ File content is correct!")
            else:
                print("❌ File content doesn't match expected")
        else:
            print("❌ hello.py was not created")
        
        print("\n" + "="*80)
        print("TEST COMPLETE")
        print("="*80 + "\n")
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {str(e)}")
        logger.error("Test error", exc_info=True)
        
    finally:
        # Cleanup
        await runtime.aclose()
        print("✓ Runtime closed")


async def test_bash_tool():
    """Test case: Use bash tool to list files."""
    
    print("\n" + "="*80)
    print("LangGraph POC Test: Bash Tool")
    print("="*80 + "\n")
    
    workspace_base = Path('/tmp/langgraph_poc_test_bash')
    workspace_base.mkdir(parents=True, exist_ok=True)
    
    config = OpenHandsConfig(
        workspace_base=str(workspace_base),
        runtime='docker',
        default_agent='CodeActAgent',
        max_iterations=30,
        file_store='memory',
        sandbox=SandboxConfig(
            base_container_image='nikolaik/python-nodejs:python3.11-nodejs22',
            use_host_network=False,
        )
    )
    
    llm_registry = LLMRegistry(config)
    llm = llm_registry.get_llm("agent_llm", config.get_llm_config())
    
    file_store = InMemoryFileStore({})
    event_stream = EventStream('test-bash', file_store)
    RuntimeCls = get_runtime_cls(config.runtime)
    runtime = RuntimeCls(
        config=config,
        event_stream=event_stream,
        llm_registry=llm_registry,
        sid='test-bash',
    )
    
    try:
        await runtime.ainit()
        
        controller = LangGraphPOCController(runtime=runtime, llm=llm)
        
        task = "Use the bash command to show the current date and list files in the current directory"
        print(f"📋 Task: {task}\n")
        
        result = controller.run_task(task, max_iterations=10)
        
        print(f"\nCompleted: {result['completed']}")
        print(f"Messages: {len(result['messages'])}")
        
        print("\n✅ Bash tool test complete")
        
    finally:
        await runtime.aclose()


if __name__ == '__main__':
    # Run tests
    print("\n🧪 Starting LangGraph POC Tests\n")
    
    # Test 1: Create hello.py (main acceptance test)
    asyncio.run(test_create_hello_py())
    
    # Test 2: Bash tool
    # asyncio.run(test_bash_tool())
    
    print("\n✅ All tests complete!\n")
