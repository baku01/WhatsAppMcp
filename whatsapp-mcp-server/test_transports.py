#!/usr/bin/env python3
"""
Test script to verify all MCP features work across all transport methods.

Features to test:
- Tools (12): search_contacts, list_messages, list_chats, get_chat,
              get_direct_chat_by_contact, get_contact_chats, get_last_interaction,
              get_message_context, send_message, send_file, send_audio_message, download_media
- Resources (2): whatsapp://chats, whatsapp://chat/{jid}
- Prompts (1): summarize_chat

Transports to test:
- STDIO
- SSE
- StreamableHTTP
"""

import asyncio
import json
import subprocess
import sys
import time
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client, StdioServerParameters
from mcp.client.streamable_http import streamablehttp_client


# Expected features
EXPECTED_TOOLS = [
    "search_contacts",
    "list_messages",
    "list_chats",
    "get_chat",
    "get_direct_chat_by_contact",
    "get_contact_chats",
    "get_last_interaction",
    "get_message_context",
    "send_message",
    "send_file",
    "send_audio_message",
    "download_media",
]

EXPECTED_RESOURCES = [
    "whatsapp://chats",
]

EXPECTED_PROMPTS = [
    "summarize_chat",
]


class TestResult:
    def __init__(self, transport: str):
        self.transport = transport
        self.tools_listed: list[str] = []
        self.resources_listed: list[str] = []
        self.prompts_listed: list[str] = []
        self.errors: list[str] = []
        self.passed = True

    def add_error(self, error: str):
        self.errors.append(error)
        self.passed = False

    def summary(self) -> str:
        lines = [f"\n{'='*60}", f"Transport: {self.transport}", f"{'='*60}"]

        # Tools
        missing_tools = set(EXPECTED_TOOLS) - set(self.tools_listed)
        extra_tools = set(self.tools_listed) - set(EXPECTED_TOOLS)
        lines.append(f"\nTools ({len(self.tools_listed)}/{len(EXPECTED_TOOLS)}):")
        lines.append(f"  Listed: {', '.join(sorted(self.tools_listed)) or 'None'}")
        if missing_tools:
            lines.append(f"  ❌ Missing: {', '.join(sorted(missing_tools))}")
        if extra_tools:
            lines.append(f"  ➕ Extra: {', '.join(sorted(extra_tools))}")
        if not missing_tools:
            lines.append("  ✅ All expected tools present")

        # Resources
        missing_resources = set(EXPECTED_RESOURCES) - set(self.resources_listed)
        lines.append(f"\nResources ({len(self.resources_listed)}/{len(EXPECTED_RESOURCES)}):")
        lines.append(f"  Listed: {', '.join(sorted(self.resources_listed)) or 'None'}")
        if missing_resources:
            lines.append(f"  ❌ Missing: {', '.join(sorted(missing_resources))}")
        if not missing_resources:
            lines.append("  ✅ All expected resources present")

        # Prompts
        missing_prompts = set(EXPECTED_PROMPTS) - set(self.prompts_listed)
        lines.append(f"\nPrompts ({len(self.prompts_listed)}/{len(EXPECTED_PROMPTS)}):")
        lines.append(f"  Listed: {', '.join(sorted(self.prompts_listed)) or 'None'}")
        if missing_prompts:
            lines.append(f"  ❌ Missing: {', '.join(sorted(missing_prompts))}")
        if not missing_prompts:
            lines.append("  ✅ All expected prompts present")

        # Errors
        if self.errors:
            lines.append(f"\n❌ Errors:")
            for error in self.errors:
                lines.append(f"  - {error}")

        # Overall status
        all_tools_ok = not missing_tools
        all_resources_ok = not missing_resources
        all_prompts_ok = not missing_prompts

        if all_tools_ok and all_resources_ok and all_prompts_ok and not self.errors:
            lines.append(f"\n✅ PASSED: All features available via {self.transport}")
        else:
            lines.append(f"\n❌ FAILED: Some features missing via {self.transport}")
            self.passed = False

        return "\n".join(lines)


async def test_stdio() -> TestResult:
    """Test STDIO transport."""
    result = TestResult("STDIO")

    try:
        server_params = StdioServerParameters(
            command="uv",
            args=["run", "python", "main.py"],
            cwd="/Users/l0gic_b0mb/Zed/whatsapp-mcp/whatsapp-mcp-server",
        )

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                # Initialize
                await session.initialize()

                # List tools
                tools_result = await session.list_tools()
                result.tools_listed = [t.name for t in tools_result.tools]

                # List resources
                resources_result = await session.list_resources()
                result.resources_listed = [str(r.uri) for r in resources_result.resources]

                # List prompts
                prompts_result = await session.list_prompts()
                result.prompts_listed = [p.name for p in prompts_result.prompts]

    except Exception as e:
        result.add_error(f"Connection error: {str(e)}")

    return result


async def test_sse(host: str = "localhost", port: int = 9765) -> TestResult:
    """Test SSE transport."""
    result = TestResult("SSE")

    # Start SSE server in background
    process = subprocess.Popen(
        ["uv", "run", "python", "main.py", "--transport", "sse", "--port", str(port)],
        cwd="/Users/l0gic_b0mb/Zed/whatsapp-mcp/whatsapp-mcp-server",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        # Wait for server to start
        await asyncio.sleep(4)

        # Check server is running
        async with httpx.AsyncClient() as client:
            response = await client.get(f"http://{host}:{port}/")
            if response.status_code != 200:
                result.add_error(f"Server not responding: {response.status_code}")
                return result

        # Connect via SSE
        url = f"http://{host}:{port}/sse"
        async with sse_client(url) as (read, write):
            async with ClientSession(read, write) as session:
                # Initialize
                init_result = await session.initialize()

                # List tools
                tools_result = await session.list_tools()
                result.tools_listed = [t.name for t in tools_result.tools]

                # List resources
                resources_result = await session.list_resources()
                result.resources_listed = [str(r.uri) for r in resources_result.resources]

                # List prompts
                prompts_result = await session.list_prompts()
                result.prompts_listed = [p.name for p in prompts_result.prompts]

    except Exception as e:
        import traceback
        result.add_error(f"Connection error: {str(e)}\n{traceback.format_exc()}")
    finally:
        process.terminate()
        process.wait()

    return result


async def test_streamable_http(host: str = "localhost", port: int = 9766) -> TestResult:
    """Test StreamableHTTP transport."""
    result = TestResult("StreamableHTTP")

    # Start StreamableHTTP server in background
    process = subprocess.Popen(
        ["uv", "run", "python", "main.py", "--transport", "streamable-http", "--port", str(port)],
        cwd="/Users/l0gic_b0mb/Zed/whatsapp-mcp/whatsapp-mcp-server",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        # Wait for server to start
        await asyncio.sleep(3)

        # Check server is running
        async with httpx.AsyncClient() as client:
            response = await client.get(f"http://{host}:{port}/")
            if response.status_code != 200:
                result.add_error(f"Server not responding: {response.status_code}")
                return result

            # Check health endpoint
            health = await client.get(f"http://{host}:{port}/health")
            if health.status_code != 200:
                result.add_error(f"Health check failed: {health.status_code}")

        # Connect via StreamableHTTP
        url = f"http://{host}:{port}/mcp"
        async with streamablehttp_client(url) as (read, write, _):
            async with ClientSession(read, write) as session:
                # Initialize
                await session.initialize()

                # List tools
                tools_result = await session.list_tools()
                result.tools_listed = [t.name for t in tools_result.tools]

                # List resources
                resources_result = await session.list_resources()
                result.resources_listed = [str(r.uri) for r in resources_result.resources]

                # List prompts
                prompts_result = await session.list_prompts()
                result.prompts_listed = [p.name for p in prompts_result.prompts]

    except Exception as e:
        result.add_error(f"Connection error: {str(e)}")
    finally:
        process.terminate()
        process.wait()

    return result


async def main():
    """Run all transport tests."""
    print("=" * 60)
    print("MCP Transport Feature Verification Test")
    print("=" * 60)

    print("\nExpected features:")
    print(f"  Tools ({len(EXPECTED_TOOLS)}): {', '.join(EXPECTED_TOOLS)}")
    print(f"  Resources ({len(EXPECTED_RESOURCES)}): {', '.join(EXPECTED_RESOURCES)}")
    print(f"  Prompts ({len(EXPECTED_PROMPTS)}): {', '.join(EXPECTED_PROMPTS)}")

    results = []

    # Test STDIO
    print("\n\nTesting STDIO transport...")
    stdio_result = await test_stdio()
    results.append(stdio_result)
    print(stdio_result.summary())

    # Test SSE
    print("\n\nTesting SSE transport...")
    sse_result = await test_sse()
    results.append(sse_result)
    print(sse_result.summary())

    # Test StreamableHTTP
    print("\n\nTesting StreamableHTTP transport...")
    http_result = await test_streamable_http()
    results.append(http_result)
    print(http_result.summary())

    # Final summary
    print("\n" + "=" * 60)
    print("FINAL SUMMARY")
    print("=" * 60)

    all_passed = all(r.passed for r in results)
    for r in results:
        status = "✅ PASS" if r.passed else "❌ FAIL"
        print(f"  {r.transport}: {status}")

    print("\n" + ("✅ ALL TESTS PASSED" if all_passed else "❌ SOME TESTS FAILED"))

    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
