---
name: asana-cli
description: Use the `asana` CLI for Asana REST calls, above all to put subtasks in an exact order (move one subtask after/before another, or reorder a whole list), which the Asana MCP cannot do. Use whenever a task needs subtask ordering, an Asana endpoint the MCP lacks, or paginated raw Asana data.
---

## CLI or MCP?
- **Subtask order -> always this CLI.** The MCP `update_tasks` tool cannot pass
  `insert_before`/`insert_after`; it needs two calls per task and applies batches in parallel,
  so the final order is random. `asana subtask move` places one subtask with one call;
  `asana subtask reorder` does a whole list with the fewest moves and verifies the result.
- Everything else (create/update/search tasks, comments, projects) -> the `asana` MCP
  (`mcpx call asana ...`) is fine. Use `asana api` when the MCP lacks an endpoint or a
  parameter, or when you need every page of a list.
- Do not mix both for the same ordering job: create/update with the MCP, then order with the CLI.

## Setup check (run first)
```bash
asana auth status || uv tool install git+https://github.com/jacobycwang/asana-cli@v0.1.0
```
- Exit 0 -> JSON with `user`, `token_kind`, `default_workspace`.
- Exit 3 -> no usable REST credential here. Read the stderr message: it says whether the
  token is missing or is an MCP-app token, and may give a re-authorization link. Keep working
  through the MCP, and if ordering is required, send the user that link. Never ask anyone to
  paste a token into chat, and never pass a token as an argument.

## Subtask ordering
```bash
asana subtask list PARENT --text                     # see current order: "N. gid  name"
asana subtask move TASK --parent PARENT --after GID  # or --before GID | --top | --bottom
asana subtask reorder PARENT GID1 GID2 GID3 --dry-run   # show the plan
asana subtask reorder PARENT GID1 GID2 GID3             # apply, then read back and verify
```
- `reorder` puts the listed gids first in that order; unlisted subtasks follow in their
  current relative order (`--unlisted before` puts them first). To fix a whole list, pass
  every gid. Every gid must already be a subtask of PARENT (exit 2 otherwise).
- Exit 1 with `verified: false` means the read-back differs (someone edited meanwhile);
  check `final` vs `target` and rerun.
- `move TASK --parent OTHER` also re-parents a task.
- New subtasks: create them (MCP or `asana api POST /tasks/PARENT/subtasks -f name=...`),
  then run one `reorder` at the end instead of positioning each as you go.

## Raw API (`asana api`)
```bash
asana api GET /tasks/123 -q name,notes,assignee.name
asana api PUT /tasks/123 -f name="New title" -F completed=true
asana api POST /tasks/123/stories --data '{"html_text": "<body>Done</body>"}'
asana api GET /projects/456/tasks -q name,completed --paginate
asana api GET /workspaces/{workspace}/users        # {workspace} = $ASANA_WORKSPACE
```
- POST/PUT bodies are wrapped in `{"data": ...}` for you (unless you already wrapped them).
- GET `-f/-F` go to the query string. `-F` parses JSON (`true`, `3`, `null`, `[...]`).
- `--data`: `@file`, `-` (stdin) or a JSON literal.
- Output is Asana's raw JSON (`--paginate`: one merged array of items).
- Asana errors: exit 1, message on stderr. 429s are retried after `Retry-After`.
- Writes take effect immediately; there is no dry run except `reorder --dry-run`.

## Rich text (html_notes, html_text)
- Wrap in `<body>...</body>`. It must be valid XML.
- No `<p>`, no `<br>`: use a literal newline `\n` for line breaks.
- Allowed tags: `h1 h2 ul ol li strong em u s code pre blockquote a hr`
  (`<a href="https://...">text</a>`).
- Escape `&` `<` `>` in text as `&amp;` `&lt;` `&gt;`.
- Plain text? Use `notes` / `text` instead and skip the markup.

## Reference
- `asana docs quirks` (envelope, opt_fields, pagination 1-100, rate limits, rich text),
  `asana docs subtasks`, `asana docs auth`, `asana docs search QUERY`. All offline.

## Command contract
```
asana auth status
asana api METHOD PATH [-f k=v ...] [-F k=json ...] [--data @file|-|JSON] [-q opt_fields] [--paginate]
asana task get GID [-q opt_fields]
asana subtask list PARENT [--text] [-q opt_fields]
asana subtask move TASK --parent PARENT (--after GID | --before GID | --top | --bottom)
asana subtask reorder PARENT GID [GID ...] [--unlisted after|before] [--dry-run]
asana docs [TOPIC] | asana docs search QUERY
```

## Exit codes
0 ok, 1 Asana/network error or failed reorder verification, 2 usage, 3 no REST credential
here or MCP-app token (use the MCP).
