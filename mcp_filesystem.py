"""Expose a read-only snapshot of a small, public Markdown bundle over MCP."""

import argparse
import os
import stat
import sys
from dataclasses import dataclass
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

MAX_CHARS = 16_384
MAX_RESULTS = 50
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)


@dataclass(frozen=True)
class Entry:
    info: os.stat_result
    text: str | None = None


def snapshot(root: Path) -> dict[Path, Entry]:
    """Read the bundle once. A tool argument is never passed to the filesystem."""
    if not hasattr(os, "fwalk"):
        raise ValueError("The filesystem server requires a POSIX host such as macOS or Linux")
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected an existing knowledge directory, not a symlink")
    entries = {}

    def add(path: Path, entry: Entry) -> None:
        if len(entries) >= 1000:
            raise ValueError("Bundle exceeds the 1,000 entry limit")
        entries[path] = entry

    for directory, dirs, files, fd in os.fwalk(root, follow_symlinks=False):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        parent = Path(directory).relative_to(root)
        add(parent, Entry(os.fstat(fd)))
        for name in files:
            if name.startswith(".") or not name.endswith(".md"):
                continue
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                continue
            # Open relative to the pinned directory and reject links at open time, too.
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open(name, flags, dir_fd=fd), encoding="utf-8") as page:
                if os.path.samestat(info, os.fstat(page.fileno())):
                    add(parent / name, Entry(info, page.read(MAX_CHARS + 1)))
    return dict(sorted(entries.items()))


def create_server(root: Path) -> MCPServer:
    pages = snapshot(root)
    server = MCPServer("NASA knowledge", log_level="WARNING")

    def lookup(name: str, *, directory: bool | None = None) -> Path:
        path = Path(name)
        if path not in pages or (directory is not None and (pages[path].text is None) != directory):
            raise ValueError("Unknown bundle path. List the directory with path '.' first.")
        return path

    @server.tool(annotations=READ_ONLY)
    def list_directory(path: str = ".") -> dict[str, object]:
        """List up to 50 visible entries in a bundle directory."""
        folder = lookup(path, directory=True)
        items = [
            {
                "name": p.name,
                "type": "directory" if entry.text is None else "file",
                "size": None if entry.text is None else entry.info.st_size,
            }
            for p, entry in pages.items()
            if p != folder and p.parent == folder
        ]
        return {
            "path": str(folder),
            "contents": items[:MAX_RESULTS],
            "truncated": len(items) > MAX_RESULTS,
        }

    @server.tool(annotations=READ_ONLY)
    def read_file(file_path: str, max_lines: int = 100) -> dict[str, object]:
        """Read a Markdown page, up to 100 lines or 16,384 characters."""
        if not 1 <= max_lines <= 100:
            raise ValueError("max_lines must be between 1 and 100")
        path = lookup(file_path, directory=False)
        text = pages[path].text or ""
        content = "".join(text.splitlines(keepends=True)[:max_lines])[:MAX_CHARS]
        return {"path": str(path), "content": content, "truncated": content != text}

    @server.tool(annotations=READ_ONLY)
    def search_files(directory: str, pattern: str, file_type: str = "") -> dict[str, object]:
        """Search page names recursively by literal substring and optional suffix."""
        folder = lookup(directory, directory=True)
        needle = pattern.casefold()
        matches = [
            str(p)
            for p, entry in pages.items()
            if entry.text is not None
            and folder in p.parents
            and needle in p.name.casefold()
            and p.name.endswith(file_type)
        ]
        return {"matches": matches[:MAX_RESULTS], "truncated": len(matches) > MAX_RESULTS}

    @server.tool(annotations=READ_ONLY)
    def get_file_info(file_path: str) -> dict[str, object]:
        """Return size and modification time for a bundle file or directory."""
        path = lookup(file_path)
        entry = pages[path]
        return {
            "path": str(path),
            "size": entry.info.st_size,
            "modified": entry.info.st_mtime,
            "is_directory": entry.text is None,
            "extension": path.suffix,
        }

    return server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).parent / "knowledge",
        help="Public Markdown folder to snapshot at startup (default knowledge/)",
    )
    parser.add_argument(
        "--transport",
        default=os.getenv("FASTMCP_TRANSPORT", "stdio"),
        help="Choose stdio (default), http or streamable-http. HTTP binds to 127.0.0.1.",
    )
    parser.add_argument("--port", type=int, default=os.getenv("FASTMCP_PORT", "8000"))
    args = parser.parse_args()
    if args.transport not in {"stdio", "http", "streamable-http"} or not 1 <= args.port <= 65535:
        parser.error("Expected stdio, http or streamable-http and a port between 1 and 65535")
    try:
        server = create_server(args.root)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    if args.transport == "stdio":
        server.run()
        return
    try:
        server.run(
            transport="streamable-http",
            host="127.0.0.1",
            port=args.port,
            stateless_http=True,
            json_response=True,
            max_request_body_size=65_536,
            transport_security=TransportSecuritySettings(
                allowed_hosts=[f"127.0.0.1:{args.port}", f"localhost:{args.port}"],
                allowed_origins=[],
            ),
        )
    except KeyboardInterrupt:
        print("MCP server stopped.", file=sys.stderr)


if __name__ == "__main__":
    main()
