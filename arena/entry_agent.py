"""Lean Windows participant client: HTTP and MCP only, without a grader."""
import sys

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 1 and sys.argv[1] == "mcp":
        from arena.mcp import main
        main(sys.argv[2:])
    else:
        from arena.agent_client import main
        main()
