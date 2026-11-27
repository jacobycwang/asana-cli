# Subtasks: list, move, reorder

The subtask order you see in Asana is the order of `GET /tasks/{parent}/subtasks`.
Ordering is changed with `POST /tasks/{task}/setParent`:

```json
{"data": {"parent": "PARENT", "insert_after": "SIBLING"}}
{"data": {"parent": "PARENT", "insert_before": "SIBLING"}}
```

- `parent` is required (use the current parent to reorder in place; another task's gid moves it).
- Pass at most one of `insert_after` / `insert_before`; the sibling must already be a subtask
  of `parent`. Asana documents `insert_after: null` as "first" and `insert_before: null` as
  "last"; this CLI anchors on real siblings instead.
- One call places one subtask exactly. The Asana MCP `update_tasks` tool cannot pass these
  fields, which is why ordering goes through this CLI.

## Commands

```
asana subtask list PARENT [--text] [-q extra,opt_fields]
asana subtask move TASK --parent PARENT (--after GID | --before GID | --top | --bottom)
asana subtask reorder PARENT GID [GID ...] [--unlisted after|before] [--dry-run]
```

`list` prints a JSON array of `{gid, name}` in Asana order (`--text`: `N. gid  name`).

`move` makes exactly one `setParent` call. `--after`/`--before` send it directly. `--top`
sends `insert_before` = the current first subtask and `--bottom` sends `insert_after` = the
current last subtask (one extra read; TASK itself is ignored). With no other subtasks it
sends only `parent`.

`reorder` makes the listed gids appear in that order:

1. Reads the subtasks. Every listed gid must already be a subtask of PARENT (else exit 2).
2. Target = listed gids in your order, then every unlisted subtask in its current relative
   order (`--unlisted before` puts the unlisted ones first instead).
3. Keeps the longest run of subtasks already in target order and moves each of the others
   with one `setParent` (the first target slot uses `insert_before`, everything else
   `insert_after` its target predecessor). That is the fewest possible moves.
4. Reads the subtasks again and compares with the target. Different: prints JSON with
   `verified: false`, `target` and `final`, and exits 1 (often someone edited the list
   meanwhile; rerun the same command).

`--dry-run` prints the plan (`current`, `target`, `kept`, `moves`) and writes nothing.
Moves are sent one after another, never in parallel.

To reorder the whole list, pass every gid in the wanted order.
