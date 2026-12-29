# AIL-MCP

AIL-MCP is a standalone [Model Context Protocol](https://modelcontextprotocol.io/)
server for the [AIL Framework](https://github.com/ail-project/ail-framework).
It uses [FastMCP](https://gofastmcp.com/) and runs over standard input and output
(stdio).

**Development status** — The server supports MCP initialization, ping and
discovery. The tool, resource and prompt lists are empty. You can run the
server and tests without an AIL instance or API key. The first integration
will provide read-only access to the AIL REST API through PyAIL and Requests.

## Get started

Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
The project requires Python 3.11 or newer. uv can install a compatible Python
interpreter and creates a virtual environment in `.venv`.

```sh
git clone https://github.com/ail-project/ail-mcp.git
cd ail-mcp
uv sync --locked
uv run --locked ail-mcp --version
```

## Connect an MCP client

Set the client to launch the following command, replacing
`/absolute/path/to/ail-mcp` with the checkout directory. Use the full path
to `uv` if your client cannot find it on its search path.

```json
{
  "mcpServers": {
    "ail-mcp": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/ail-mcp", "run", "--locked", "ail-mcp"]
    }
  }
}
```

When run directly with `uv run --locked ail-mcp`, the server waits for MCP
messages on stdin. The client normally starts and stops the server.

## Development

```sh
uv run --locked pytest -q
uv build
```

The tests launch the installed command and check the MCP handshake, ping and
discovery over stdio. The build writes a wheel and source distribution to
`dist/`.

The package lives in `ail_mcp/`. The entry point is in `server.py`. The
remaining modules reserve places for the AIL client (`ail.py`), tools grouped
by domain (`skills/`), resources (`resources.py`) and prompts (`prompts.py`).

Use `uv add` for runtime dependencies and `uv add --dev` for development
dependencies. Commit `pyproject.toml` and `uv.lock` together.

## License

[GNU Affero General Public License, version 3](LICENSE).
