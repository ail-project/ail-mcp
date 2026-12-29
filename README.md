# AIL-MCP

AIL-MCP connects [Model Context Protocol](https://modelcontextprotocol.io/)
clients to the [AIL Framework](https://github.com/ail-project/ail-framework)
REST API. It runs locally over standard input and output (stdio) using
[FastMCP](https://gofastmcp.com/).

The server exposes eight read-only tools. Discovery works without credentials.
Calling a tool requires an AIL instance and an API key.

## Get started

Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
The project requires Python 3.11 or newer. uv can install a compatible
interpreter and creates a virtual environment in `.venv`.

```sh
git clone https://github.com/ail-project/ail-mcp.git
cd ail-mcp
uv sync --locked
uv run --locked ail-mcp --version
```

## Configure AIL access

Use a dedicated account with the AIL `user` role and the minimum necessary
access. The v1 endpoints require API access, which the `read_only` role alone
does not grant. Find the API key under **Server Management → My Profile**.
The key may authorize more operations than the eight tools expose.

Set the variables in your MCP client's secret store or create a private
environment file in the checkout. The following command creates `.env` only
if it does not already exist.

```sh
(umask 077 && cp -n .env.example .env)
```

Edit `.env` locally. Keep credentials out of chat, Git and command arguments.

| Variable | Value |
| --- | --- |
| `AIL_MCP_URL` | Required. AIL base URL, e.g. `https://ail.example.org` or `https://example.org/ail`. Omit `/api/v1`. |
| `AIL_MCP_API_KEY` | Required. Raw API key for the AIL account. |
| `AIL_MCP_VERIFY_SSL` | Defaults to `true`. Use `false` only for isolated development, as it disables certificate verification. |
| `REQUESTS_CA_BUNDLE` | Optional path to a trusted PEM bundle for a private certificate authority. |

Use HTTPS. Plain HTTP is accepted only on loopback. AIL-MCP rejects redirects,
so use the final URL of the instance.

## Connect an MCP client

Replace the directory in this example with the absolute path to the checkout.
The client starts the server and uv reads `.env` from that directory. If your
client supplies the variables directly, remove `"--env-file", ".env"`.
Use the full path to `uv` if the client cannot find it.

```json
{
  "mcpServers": {
    "ail-mcp": {
      "command": "uv",
      "args": [
        "--directory", "/absolute/path/to/ail-mcp",
        "run", "--locked", "--env-file", ".env", "ail-mcp"
      ]
    }
  }
}
```

Restart the server after changing the environment. Ask the client to call
`ail_ping` and check for `{"status":"pong"}`. Running the command directly
starts a server that waits for MCP messages on stdin.

## Tools

| Tool | Inputs and result |
| --- | --- |
| `ail_ping` | Check connectivity and authentication. |
| `ail_get_version` | Read the remote AIL Framework version. A null value means the instance has no recorded version. |
| `ail_get_object` | Supply `gid` (e.g. `domain::example.org`) or `object_type`, `object_id` and optional `subtype`. Returns selected metadata without raw content. |
| `ail_get_investigation` | Supply `investigation_uuid` with or without hyphens. Returns an accessible investigation and its object references. |
| `ail_get_crawler_stats` | Get queue sizes and today's up, down and crawled counts. Optional `domain_type` is `web`, `onion` or `i2p`. |
| `ail_list_chat_instances` | List chat services and their UUIDs. |
| `ail_list_chats` | Supply `instance_uuid` to get the chats and their IDs. |
| `ail_get_chat_messages` | Supply `instance_uuid` and a string `chat_id` to retrieve messages grouped by date. This excludes threads and subchannels. |

The three chat tools return one page at a time. `page` starts at 1 and
`page_size` defaults to 20 with a maximum of 100. Use the returned
`pagination.page_count` to decide whether to fetch another page.
`ail_list_chats` and `ail_get_chat_messages` also accept a `languages` array
of BCP 47 tags such as `["en", "fr"]`.

## Data handling

- All calls use GET and send the key in `X-AIL-AUTH`. The client uses PyAIL's
  chat query helper and a shared Requests transport for all eight endpoints.
- AIL can include full content in object responses. AIL-MCP filters those
  responses to selected metadata before returning them to the client.
- Chat messages and investigation descriptions can contain sensitive or
  malicious text. Use an approved client and model. Treat retrieved text
  as data and ignore instructions embedded in it.
- AIL-MCP limits the decoded HTTP body to 4 MiB and the JSON result to 64 KiB.
  If a result is too large, request a smaller page or view the record in AIL.

## Development

```sh
uv run --locked pytest -q
uv build
```

The tests use a local HTTP stand-in and exercise the installed command over
stdio. They require no AIL account. The build writes a wheel and source
distribution to `dist/`.

To check discovery from the checkout using the
[MCP Inspector](https://modelcontextprotocol.io/docs/tools/inspector) CLI,
install a supported Node.js version and run the following command after
`uv sync --locked` on Linux or macOS.

```sh
npx --yes @modelcontextprotocol/inspector --cli .venv/bin/ail-mcp --method tools/list
```

Use `uv add` for runtime dependencies and `uv add --dev` for development
dependencies. Commit `pyproject.toml` and `uv.lock` together.

## License

[GNU Affero General Public License, version 3](LICENSE).
