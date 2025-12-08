#!/usr/bin/env python3
"""
Simple demo script for LangGraph POC

This script demonstrates the LangGraph POC with a simple "create hello.py" task.
Run this to quickly verify the implementation works.
"""

import asyncio
import sys
from pathlib import Path

# Ensure we can import openhands
sys.path.insert(0, str(Path(__file__).parent))

from openhands.controller.langgraph_poc import LangGraphPOCController
from openhands.core.config import OpenHandsConfig
from openhands.events import EventStream
from openhands.llm.llm_registry import LLMRegistry
from openhands.runtime import get_runtime_cls
from openhands.storage.memory import InMemoryFileStore


async def main():
    """Run a simple demo of the LangGraph POC."""
    
    print("\n" + "="*70)
    print("  LangGraph POC Demo - Create hello.py")
    print("="*70 + "\n")
    
    # Configuration
    print("📝 Initializing configuration...")
    config = OpenHandsConfig.get_defaults()
    config.workspace_base = Path('/tmp/langgraph_demo')
    config.workspace_base.mkdir(parents=True, exist_ok=True)
    print(f"   Workspace: {config.workspace_base}")
    
    # LLM Setup
    print("\n🤖 Setting up LLM...")
    llm_registry = LLMRegistry(config)
    llm_config = config.get_llm_config()
    llm = llm_registry.get_llm_from_config(llm_config)
    print(f"   Model: {llm_config.model}")
    
    # Runtime Setup
    print("\n🔧 Initializing runtime...")
    event_stream = EventStream('demo')
    RuntimeCls = get_runtime_cls(config.runtime)
    runtime = RuntimeCls(
        config=config,
        event_stream=event_stream,
        llm_registry=llm_registry,
        sid='demo',
    )
    
    try:
        await runtime.ainit()
        print(f"   Runtime: {config.runtime}")
        
        # Create controller
        print("\n🚀 Creating LangGraph POC Controller...")
        controller = LangGraphPOCController(runtime=runtime, llm=llm)
        print("   Controller ready!")
        
        # Run task
        task = "Create a file named hello.py that contains: print('Hello World')"
        print(f"\n📋 Task: {task}")
        print("\n⏳ Executing task...\n")
        
        result = controller.run_task(task, max_iterations=15)
        
        # Results
        print("\n" + "="*70)
        print("  RESULTS")
        print("="*70 + "\n")
        
        if result['completed']:
            print("✅ Task completed successfully!")
        else:
            print("⚠️  Task did not complete")
        
        if result.get('error'):
            print(f"❌ Error: {result['error']}")
        
        print(f"\n💬 Conversation messages: {len(result['messages'])}")
        
        # File verification
        print("\n" + "-"*70)
        print("  FILE VERIFICATION")
        print("-"*70 + "\n")
        
        hello_py = config.workspace_base / 'hello.py'
        if hello_py.exists():
            print("✅ hello.py created!")
            content = hello_py.read_text()
            print(f"\n📄 Content:")
            print("-" * 40)
            print(content)
            print("-" * 40)
            
            # Try to execute
            print("\n▶️  Executing hello.py...")
            import subprocess
            result = subprocess.run(
                [sys.executable, str(hello_py)],
                capture_output=True,
                text=True
            )
            if result.returncode == 0:
                print(f"   Output: {result.stdout.strip()}")
                print("✅ Execution successful!")
            else:
                print(f"❌ Execution failed: {result.stderr}")
        else:
            print("❌ hello.py was not created")
        
        print("\n" + "="*70)
        print("  DEMO COMPLETE")
        print("="*70 + "\n")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Demo interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Demo failed: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        print("\n🧹 Cleaning up...")
        await runtime.aclose()
        print("✅ Done!\n")


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nGoodbye! 👋\n")
