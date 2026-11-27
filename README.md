# asana-cli (`asana`)

A thin Asana REST command-line tool built for coding agents (Claude Code, Codex, ...) and the
humans who supervise them. Modelled on [testrail-cli](https://github.com/jacobycwang/testrail-cli).

Why it exists: the Asana MCP server's `update_tasks` tool cannot pass
`insert_before`/`insert_after`, so putting subtasks in order takes two calls per task and
batches land in random order. The REST call `POST /tasks/{gid}/setParent` takes those fields,
so one call places one subtask exactly. `asana` wraps that, plus a `gh api`-style escape hatch
for everything else.

- **Talk to Asana REST.** `asana api` adds the `data` envelope, pagination and 429/Retry-After
  handling.
- **Order subtasks exactly.** `asana subtask move` (one call) and `asana subtask reorder`
  (fewest moves, then read back and verify).
- **Keep the token out of sight.** It comes from `ASANA_ACCESS_TOKEN` only: never a flag,
  never printed, never logged, never written to disk.
- **Teach the agent.** `skills/asana-cli/SKILL.md` is an installable agent skill, and
  `asana docs` ships notes on Asana's quirks.

## Install

Python 3.12+ and [uv](https://docs.astral.sh/uv/):

```bash
uv tool install git+https://github.com/jacobycwang/asana-cli@v0.1.0
export ASANA_ACCESS_TOKEN=...    # API-app OAuth access token or personal access token
asana auth status
```

The package directory is `asn/` so it never shadows the official `asana` Python SDK.

## Commands

| Goal | Command |
|---|---|
| Who am I, where the token comes from | `asana auth status` |
| Any REST call | `asana api GET /tasks/123 -q name,notes` |
| Write with fields (wrapped in `data` for you) | `asana api PUT /tasks/123 -f name="New name" -F completed=true` |
| Write with a JSON body | `asana api POST /tasks --data @task.json` (or `-` for stdin, or a JSON literal) |
| All pages as one array | `asana api GET /projects/456/tasks -q name --paginate` |
| Workspace from env | `asana api GET /workspaces/{workspace}/projects` |
| Read a task | `asana task get 123` |
| Subtasks in order | `asana subtask list 123` (`--text` for lines) |
| Place one subtask | `asana subtask move 789 --parent 123 --after 456` (`--before`, `--top`, `--bottom`) |
| Put subtasks in an order | `asana subtask reorder 123 789 456 111` (`--dry-run` for the plan) |
| Read the notes | `asana docs`, `asana docs quirks`, `asana docs search pagination` |

stdout is JSON (except `docs TOPIC` and `subtask list --text`); progress and errors go to
stderr, so piping into `jq` just works. Writes are normal Asana writes; only
`subtask reorder --dry-run` previews.

## Environment

| Variable | Purpose |
|---|---|
| `ASANA_ACCESS_TOKEN` | The credential (Bearer). Required for every network command. |
| `ASANA_WORKSPACE` | Default workspace gid, expanded from `{workspace}` in `asana api` paths. |
| `ASANA_BASE_URL` | API root (default `https://app.asana.com/api/1.0`). |
| `ASANA_USER_AUTH_URL` | Optional re-authorization link quoted in exit-3 messages. |
| `ASANA_DOCS_DIR` | Override the bundled docs directory. |

## Exit codes

`0` ok, `1` Asana/network error or failed reorder verification, `2` usage, `3` no REST
credential in this environment, or the token is an Asana MCP-app token (works only through the
MCP).

## Development

```bash
git clone https://github.com/jacobycwang/asana-cli && cd asana-cli
uv sync
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run asana --help
```

Tests never hit the network (respx mocks).
