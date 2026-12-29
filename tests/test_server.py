"""Exercise the installed console script without a live AIL instance."""

import asyncio
import subprocess
from importlib.metadata import version

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


def test_cli_version():
    output = subprocess.check_output(["ail-mcp", "--version"], text=True, timeout=30)
    assert output.strip() == f"ail-mcp {version('ail-mcp')}"


def test_stdio_server():
    async def check_server():
        transport = StdioTransport(command="ail-mcp", args=[], keep_alive=False)
        async with Client(transport, timeout=15) as client:
            info = client.initialize_result.serverInfo
            assert info.name == "AIL-MCP"
            assert info.version == version("ail-mcp")
            assert await client.ping()
            assert await client.list_tools() == []
            assert await client.list_resources() == []
            assert await client.list_prompts() == []

    asyncio.run(check_server())
