"""Explicit local MCP commands. No model receives tool permissions or results."""

import asyncio
import re

import httpx2
from mcp.client import Client
from mcp.client.streamable_http import streamable_http_client

TOOL_NAMES = ("list_directory", "read_file", "search_files", "get_file_info")


async def _request(url: str, name: str, arguments: dict) -> dict:
    async with (
        asyncio.timeout(10),
        httpx2.AsyncClient(trust_env=False, timeout=httpx2.Timeout(5, connect=1)) as http,
        Client(streamable_http_client(url, http_client=http)) as client,
    ):
        result = await client.call_tool(name, arguments)
    if result.is_error or not isinstance(result.structured_content, dict):
        raise RuntimeError("MCP tool failed. Check the bundle path and arguments.")
    return result.structured_content


def call_tool(url: str, name: str, arguments: dict) -> dict:
    """Run one approved tool on the bundled loopback server."""
    match = re.fullmatch(r"http://(?:127\.0\.0\.1|localhost):([0-9]{1,5})(?:/mcp)?/?", url)
    if not match or not 1 <= int(match[1]) <= 65535:
        raise ValueError("Use a loopback MCP URL such as http://127.0.0.1:8000/mcp")
    if name not in TOOL_NAMES or not isinstance(arguments, dict):
        raise ValueError("Expected a known MCP tool and a JSON object")
    endpoint = f"http://127.0.0.1:{int(match[1])}/mcp"
    try:
        return asyncio.run(_request(endpoint, name, arguments))
    except RuntimeError:
        raise
    except Exception as error:
        raise RuntimeError("MCP request failed. Check that the local server is running.") from error
