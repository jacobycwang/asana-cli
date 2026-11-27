# Quirks

Facts about Asana's REST API that agents trip over.

1. **`data` envelope.** Request bodies are `{"data": {...}}`; responses are `{"data": ...}`.
   `asana api` wraps POST/PUT bodies for you unless your `--data` already has a top-level
   `data` key, and it prints Asana's response unchanged. `task get` prints just `data`.
2. **Errors** come back as `{"errors": [{"message": "...", "help": "..."}]}`. The CLI prints
   the messages on stderr and exits 1.
3. **opt_fields.** Responses are compact (`gid`, `name`, `resource_type`) unless you ask:
   `-q name,notes,assignee.name,memberships.section.name`. Dotted paths reach into
   related objects. Fetch only what you need; big opt_fields lists are slow.
4. **Pagination.** `limit` must be 1-100. When more remain, the response has
   `next_page: {offset, path, uri}`; pass `offset` to get the next page. Offsets are opaque
   and expire. Some list endpoints refuse to answer without `limit` when the result is
   large. `asana api GET PATH --paginate` sets `limit=100`, follows offsets (up to 100 pages)
   and prints one merged JSON array of the `data` items.
5. **Rate limits.** Roughly 150 requests/min per token on free plans and 1500 on paid ones,
   plus caps on concurrent requests (about 50 reads / 15 writes in flight) and a cost limit
   for expensive queries. Over the limit Asana answers 429 with `Retry-After` (seconds). The
   CLI waits that long (at most 120 s) and retries, up to 4 attempts; 5xx responses retry
   with 1, 2, 4 s backoff.
6. **gids are strings.** Always quote them in JSON (`"1209999999999999"`).
7. **GET parameters** go in the query string: `asana api GET /tasks -f project=123`.
   Booleans and null passed with `-F` become `true` / `false` / `null` text.
8. **Workspace-scoped calls** (`GET /tasks?assignee=me`, `/workspaces/{gid}/tasks/search`,
   typeahead) need a workspace gid: use `{workspace}` in the path with `ASANA_WORKSPACE`
   set, or `-f workspace=GID`. Task search is a premium feature.
9. **Rich text** (`html_notes`, `html_text`) must be wrapped in `<body>...</body>` and
   valid XML: no `<p>` or `<br>` (use a literal newline `\n`), only the tags `h1 h2 ul ol li
   strong em u s code pre blockquote a hr`, and `&`, `<`, `>` in text escaped as `&amp;`,
   `&lt;`, `&gt;`. Invalid markup is rejected with 400 "XML is invalid".
10. **Subtask order** only changes through `setParent` with `insert_after`/`insert_before`;
    see `asana docs subtasks`. Updating a task with PUT never moves it.
11. **MCP-app tokens** fail every REST call with 401 "This endpoint requires an API app";
    the CLI exits 3 and points back to the MCP.
