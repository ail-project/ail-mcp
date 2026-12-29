"""End-to-end tests of the installed command against a local AIL API stand-in."""

import asyncio
import json
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
from threading import Thread
from urllib.parse import parse_qs, urlsplit

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport


TOOLS = {
    "ail_ping", "ail_get_version", "ail_get_object", "ail_get_investigation",
    "ail_get_crawler_stats", "ail_list_chat_instances", "ail_list_chats", "ail_get_chat_messages",
}
KEY = "test-key-not-for-production"
INSTANCE = "748f111d-56f2-5d11-8103-e202be6c5a19"
INVESTIGATION = "a232b13a-5b63-45ee-a975-4e019d8cc940"


def stdio_client(**env):
    transport = StdioTransport(command="ail-mcp", args=[], env=env, keep_alive=False)
    return Client(transport, timeout=15)


def test_cli_version():
    output = subprocess.check_output(["ail-mcp", "--version"], text=True, timeout=30)
    assert output.strip() == f"ail-mcp {version('ail-mcp')}"


def test_discovery_without_credentials():
    async def check_server():
        async with stdio_client(AIL_MCP_URL="", AIL_MCP_API_KEY="") as client:
            info = client.initialize_result.serverInfo
            assert info.name == "AIL-MCP"
            assert info.version == version("ail-mcp")
            assert await client.ping()
            tools = await client.list_tools()
            assert {tool.name for tool in tools} == TOOLS
            for tool in tools:
                assert tool.annotations.readOnlyHint is True
                assert tool.annotations.destructiveHint is False
                assert "api_key" not in tool.inputSchema["properties"]
            assert await client.list_resources() == []
            assert await client.list_prompts() == []
            result = await client.call_tool("ail_ping", {}, raise_on_error=False)
            assert result.is_error
            assert "AIL_MCP_API_KEY" in result.content[0].text

    asyncio.run(check_server())


@pytest.fixture
def api():
    """Record the exact query and authentication used for each GET."""
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlsplit(self.path)
            calls.append((url.path, parse_qs(url.query), self.headers.get("X-AIL-AUTH")))
            status, data = self.server.reply
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            if status == 302:
                self.send_header("Location", "/other")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.url = f"http://127.0.0.1:{server.server_port}/ail/"
        server.calls = calls
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def test_read_only_tools(api):
    async def run():
        async with stdio_client(AIL_MCP_URL=api.url, AIL_MCP_API_KEY=KEY) as client:
            async def check(name, args, endpoint, query, payload, expected=None):
                api.reply = (200, payload)
                result = await client.call_tool(name, args)
                assert result.structured_content == (payload if expected is None else expected)
                assert api.calls == [(f"/ail/api/v1/{endpoint}", query, KEY)]
                api.calls.clear()

            await check("ail_ping", {}, "ping", {}, {"status": "pong"})
            await check("ail_get_version", {}, "version", {}, {"version": "v6.0"})
            await check("ail_get_version", {}, "version", {}, {"version": None},
                        {"version": None, "message": "This AIL instance has no recorded version."})
            await check("ail_get_crawler_stats", {}, "crawler/stats", {}, {"web": {"up": 2}})
            await check("ail_get_crawler_stats", {"domain_type": "web"}, "crawler/stats",
                        {"domain_type": ["web"]}, {"web": {"up": 2}})

            meta = {"id": "path/test:1?a&b", "type": "item", "tags": ["sample"]}
            gid = f"item::{meta['id']}"
            await check("ail_get_object", {"gid": gid}, "object", {"gid": [gid]},
                        {**meta, "content": "private text", "parent_meta": {"content": "more"}}, meta)
            await check("ail_get_object", {"object_type": "chat", "subtype": INSTANCE, "object_id": "42"},
                        "object", {"type": ["chat"], "subtype": [INSTANCE], "id": ["42"]}, {"id": "42"})

            compact = INVESTIGATION.replace("-", "")
            await check("ail_get_investigation", {"investigation_uuid": INVESTIGATION},
                        f"investigation/{compact}", {}, {"uuid": compact, "objects": [meta]})
            await check("ail_get_investigation", {"investigation_uuid": compact},
                        f"investigation/{compact}", {}, {"uuid": compact, "objects": []})

            await check("ail_list_chat_instances", {}, "chat/instances", {"page": ["1"], "page_size": ["20"]},
                        {"instances": [{"uuid": INSTANCE}], "pagination": {"page": 1}})
            filters = {"instance_uuid": INSTANCE, "languages": ["en", "fr"], "page": 2, "page_size": 5}
            query = {"languages": ["en", "fr"], "page": ["2"], "page_size": ["5"]}
            chat_id = "room + 1/?&"
            await check("ail_list_chats", filters, f"chat/instances/{INSTANCE}/chats", query,
                        {"chats": [{"id": chat_id}], "pagination": {"page": 2}})
            await check("ail_get_chat_messages", {**filters, "chat_id": chat_id}, "chat/messages",
                        {**query, "id": [chat_id], "instance_uuid": [INSTANCE]},
                        {"chat": {"id": chat_id}, "messages": {"2026-01-01": [{"content": "bonjour"}]},
                         "pagination": {"page": 2, "total": 6}})

            for name, args in [
                ("ail_get_object", {}),
                ("ail_get_object", {"gid": "missing-subtype-and-id"}),
                ("ail_get_object", {"gid": gid, "object_id": "42"}),
                ("ail_get_investigation", {"investigation_uuid": "../settings"}),
                ("ail_list_chats", {"instance_uuid": "invalid"}),
                ("ail_get_chat_messages", {"instance_uuid": INSTANCE, "chat_id": ""}),
                ("ail_list_chat_instances", {"page": 0}),
                ("ail_list_chat_instances", {"page_size": 101}),
                ("ail_get_crawler_stats", {"domain_type": "unknown"}),
            ]:
                result = await client.call_tool(name, args, raise_on_error=False)
                assert result.is_error, name
            assert api.calls == []

            for status in (302, 400, 401, 403, 404, 429, 500):
                api.reply = (status, {"reason": f"internal details {KEY}"})
                result = await client.call_tool("ail_ping", {}, raise_on_error=False)
                assert result.is_error
                assert KEY not in str(result) and "internal details" not in str(result)
                assert api.calls == [("/ail/api/v1/ping", {}, KEY)]
                api.calls.clear()

    asyncio.run(run())
