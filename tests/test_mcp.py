"""Exercise real MCP requests with disposable local files and no provider."""

import asyncio
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx2
import pytest
from mcp.client import Client
from mcp.client.stdio import StdioServerParameters

import main
from common.mcp_client import TOOL_NAMES, call_tool
from mcp_filesystem import MAX_CHARS, create_server, snapshot

SERVER = str(Path(__file__).parents[1] / "mcp_filesystem.py")


@pytest.fixture
def bundle(tmp_path):
    root = tmp_path / "knowledge"
    (root / "missions").mkdir(parents=True)
    (root / "index.md").write_text("Welcome\nSee missions\n")
    (root / "missions/artemis.md").write_text("Orion")
    (root / ".env").write_text("secret")
    (root / ".private").mkdir()
    (root / ".private/foo.md").write_text("secret")
    (root / "private.key").write_text("secret")
    outside = tmp_path / "outside.md"
    outside.write_text("secret")
    (root / "linked.md").symlink_to(outside)
    (root / "linked_dir").symlink_to(tmp_path)
    (root / "hard.md").hardlink_to(outside)
    return root


def test_stdio_tool_contract_and_boundaries(bundle):
    params = StdioServerParameters(
        command=sys.executable,
        args=[SERVER, "--root", str(bundle), "--transport", "stdio"],
    )

    async def exercise():
        async with asyncio.timeout(20), Client(params) as client:
            tools = (await client.list_tools()).tools
            assert {t.name for t in tools} == set(TOOL_NAMES)
            assert all(t.annotations.read_only_hint for t in tools)
            listing = await client.call_tool("list_directory")
            assert [i["name"] for i in listing.structured_content["contents"]] == [
                "index.md",
                "missions",
            ]
            result = await client.call_tool("search_files", {"directory": ".", "pattern": "ART"})
            assert result.structured_content["matches"] == ["missions/artemis.md"]
            info = await client.call_tool("get_file_info", {"file_path": "missions/artemis.md"})
            assert info.structured_content["size"] == 5
            for name in (
                "../outside.md",
                str(bundle / "index.md"),
                ".env",
                "linked.md",
                "linked_dir/outside.md",
                ".private/foo.md",
                "hard.md",
                "private.key",
            ):
                result = await client.call_tool("read_file", {"file_path": name})
                assert result.is_error and "secret" not in str(result)
            for tool, args in [
                ("list_directory", {"path": ".."}),
                ("search_files", {"directory": "..", "pattern": "outside"}),
                ("get_file_info", {"file_path": "linked.md"}),
                ("read_file", {"file_path": "index.md", "max_lines": 101}),
            ]:
                assert (await client.call_tool(tool, args)).is_error

    asyncio.run(exercise())


def test_snapshot_and_result_limits(bundle):
    with pytest.raises(ValueError):
        snapshot(bundle / "linked_dir")
    for i in range(51):
        (bundle / f"page{i}.md").touch()
    (bundle / "long.md").write_text("a" * (MAX_CHARS + 1))
    server = create_server(bundle)
    (bundle / "index.md").unlink()
    (bundle / "index.md").symlink_to(bundle.parent / "outside.md")

    async def exercise():
        async with Client(server) as client:
            for path, expected, limit, truncated in [
                ("index.md", "Welcome\n", 1, True),
                ("index.md", "Welcome\nSee missions\n", 2, False),
                ("long.md", "a" * MAX_CHARS, 1, True),
            ]:
                result = await client.call_tool(
                    "read_file", {"file_path": path, "max_lines": limit}
                )
                assert result.structured_content == {
                    "path": path,
                    "content": expected,
                    "truncated": truncated,
                }
            for tool, args, key in [
                ("search_files", {"directory": ".", "pattern": "page"}, "matches"),
                ("list_directory", {}, "contents"),
            ]:
                output = (await client.call_tool(tool, args)).structured_content
                assert len(output[key]) == 50 and output["truncated"]

    asyncio.run(exercise())


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost.invalid:8000",
        "http://localhost@127.0.0.1:8000",
        "http://127.0.0.1:99999/mcp",
        "http://localhost:8000/mcp?redir=x",
        "file:///x",
    ],
)
def test_only_known_loopback_endpoints(url):
    with pytest.raises(ValueError, match="loopback"):
        call_tool(url, "list_directory", {})


def test_unknown_tool_and_server_unavailable():
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{reserved.getsockname()[1]}/mcp"
        with pytest.raises(ValueError, match="known MCP tool"):
            call_tool(url, "write_file", {})
        with pytest.raises(RuntimeError, match="local server"):
            call_tool(url, "list_directory", {})


def test_streamable_http(bundle, monkeypatch, capfd):
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
    url = f"http://127.0.0.1:{port}/mcp"
    args = [
        sys.executable,
        SERVER,
        "--root",
        str(bundle),
        "--transport",
        "http",
        "--port",
        str(port),
    ]
    with subprocess.Popen(args) as server:
        try:
            deadline = time.monotonic() + 15
            while server.poll() is None and time.monotonic() < deadline:
                with socket.socket() as probe:
                    if probe.connect_ex(("127.0.0.1", port)) == 0:
                        break
                time.sleep(0.05)
            else:
                pytest.fail("MCP server did not start")
            monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
            monkeypatch.setenv("NO_PROXY", "")
            monkeypatch.setenv("MCP_SERVER_URL", url)
            assert main.main(["--mcp", "search_files", '{"directory":".","pattern":"art"}']) == 0
            assert "missions/artemis.md" in capfd.readouterr().out
            for topic, expected in [("art", "Orion"), (".md", "Narrow"), ("zzz", "shorter")]:
                assert main.main(["--agent", topic]) == 0
                assert expected in capfd.readouterr().out
            page = call_tool(url + "/", "read_file", {"file_path": "missions/artemis.md"})
            assert page["content"] == "Orion"
            with pytest.raises(RuntimeError, match="bundle path"):
                call_tool(url, "read_file", {"file_path": "../outside.md"})
            with httpx2.Client(trust_env=False) as http:
                resp = http.post(url, json={}, headers={"Origin": "https://example.org"})
                assert resp.status_code == 403
            # The tutorial ends the HTTP session with Ctrl+C in terminal A.
            capfd.readouterr()  # Discard diagnostics from the rejected requests above.
            server.send_signal(signal.SIGINT)
            assert server.wait(timeout=10) == 0
            stopped = capfd.readouterr().err
            assert "MCP server stopped." in stopped and "Traceback" not in stopped
        finally:
            if server.poll() is None:
                server.terminate()
