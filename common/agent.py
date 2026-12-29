"""A rule-based agent with one goal and a budget of two MCP calls."""

from common.mcp_client import call_tool


def find_note(url: str, topic: str) -> str:
    if not topic.strip() or len(topic) > 100:
        raise ValueError("Give a filename fragment of 1 to 100 characters.")
    result = call_tool(url, "search_files", {"directory": ".", "pattern": topic})
    names = result.get("matches")
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise RuntimeError("Invalid MCP search result.")
    trace = f"search_files returned {len(names)} file(s).\n"
    if result.get("truncated") or len(names) > 1:
        return trace + "Narrow your topic and try again.\n" + "\n".join(names)
    if not names:
        return trace + "Try a shorter filename fragment."
    page = call_tool(url, "read_file", {"file_path": names[0]})
    if page.get("path") != names[0] or not isinstance(page.get("content"), str):
        raise RuntimeError("Invalid MCP page.")
    suffix = "\n[File truncated]" if page.get("truncated") else ""
    return trace + f"read_file opened {names[0]}\n" + page["content"] + suffix
