"""AIL-MCP server and console entry point."""

import argparse
from importlib.metadata import version

from fastmcp import FastMCP


SERVER_VERSION = version("ail-mcp")
mcp = FastMCP("AIL-MCP", version=SERVER_VERSION)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run AIL-MCP over standard input and output.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {SERVER_VERSION}")
    parser.parse_args()
    mcp.run(transport="stdio", show_banner=False)
