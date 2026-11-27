from typing import Any

import typer

from asn.auth import client
from asn.http import AsanaClient
from asn.output import emit, fail, hint
from asn.reorder import Move, apply_moves, plan_moves, target_order

subtask_app = typer.Typer(no_args_is_help=True, help="List, move and reorder subtasks.")


def fetch_subtasks(c: AsanaClient, parent: str, opt_fields: str = "name") -> list[dict[str, Any]]:
    fields = ",".join(dict.fromkeys(["name", *opt_fields.split(",")]))
    return c.paginate(f"/tasks/{parent}/subtasks", {"opt_fields": fields})


def set_parent(c: AsanaClient, task: str, parent: str, move: Move | None) -> None:
    data: dict[str, Any] = {"parent": parent}
    if move is not None and move.insert_after is not None:
        data["insert_after"] = move.insert_after
    elif move is not None and move.insert_before is not None:
        data["insert_before"] = move.insert_before
    c.post(f"/tasks/{task}/setParent", {"data": data}, params={"opt_fields": "gid"})


@subtask_app.command("list")
def list_(
    parent: str = typer.Argument(..., help="Parent task gid"),
    opt_fields: str = typer.Option("name", "--opt-fields", "-q", help="Extra opt_fields"),
    text: bool = typer.Option(False, "--text", help="One 'N. gid name' line per subtask"),
) -> None:
    """Subtasks of PARENT in their Asana order (JSON array of {gid, name})."""
    with client() as c:
        subs = fetch_subtasks(c, parent, opt_fields)
    if text:
        for i, s in enumerate(subs, 1):
            typer.echo(f"{i}. {s.get('gid')}  {s.get('name', '')}")
        return
    emit(subs)


@subtask_app.command("move")
def move(
    task: str = typer.Argument(..., help="Subtask gid to place"),
    parent: str = typer.Option(..., "--parent", help="Parent task gid"),
    after: str | None = typer.Option(None, "--after", help="Place right after this subtask"),
    before: str | None = typer.Option(None, "--before", help="Place right before this subtask"),
    top: bool = typer.Option(False, "--top", help="Place first"),
    bottom: bool = typer.Option(False, "--bottom", help="Place last"),
) -> None:
    """Place TASK under PARENT at one exact position with a single setParent call."""
    chosen = [x for x in (after, before) if x] + [f for f in (top, bottom) if f]
    if len(chosen) != 1:
        fail("pass exactly one of --after GID, --before GID, --top, --bottom", 2)
    if task in (after, before):
        fail("a task cannot be placed relative to itself", 2)

    with client() as c:
        placement: Move | None
        if after:
            placement = Move(task, insert_after=after)
        elif before:
            placement = Move(task, insert_before=before)
        else:
            others = [s["gid"] for s in fetch_subtasks(c, parent) if s["gid"] != task]
            if not others:
                placement = None
            elif top:
                placement = Move(task, insert_before=others[0])
            else:
                placement = Move(task, insert_after=others[-1])
        set_parent(c, task, parent, placement)
    out: dict[str, Any] = {"task": task, "parent": parent}
    if placement is not None:
        out |= placement.as_dict()
    emit(out)


@subtask_app.command("reorder")
def reorder(
    parent: str = typer.Argument(..., help="Parent task gid"),
    gids: list[str] = typer.Argument(..., help="Subtask gids in the wanted order"),
    unlisted: str = typer.Option(
        "after", "--unlisted", help="Where subtasks you did not list go: after | before"
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print the plan, change nothing"),
) -> None:
    """Make GIDs appear in this order under PARENT with the fewest moves, then verify."""
    if unlisted not in ("after", "before"):
        fail("--unlisted must be 'after' or 'before'", 2)
    if len(set(gids)) != len(gids):
        fail("a gid is listed twice", 2)

    with client() as c:
        subs = fetch_subtasks(c, parent)
        names = {s["gid"]: s.get("name", "") for s in subs}
        current = [s["gid"] for s in subs]
        unknown = [g for g in gids if g not in names]
        if unknown:
            fail(f"not subtasks of {parent}: {', '.join(unknown)}", 2)
        target = target_order(current, gids, unlisted)
        kept, moves = plan_moves(current, target)
        if apply_moves(current, moves) != target:  # pragma: no cover - planner invariant
            fail("internal error: plan does not reach the target order", 1)
        plan = {
            "parent": parent,
            "current": current,
            "target": target,
            "kept": kept,
            "moves": [m.as_dict() | {"name": names[m.task]} for m in moves],
        }
        if dry_run:
            emit(plan | {"dry_run": True})
            return
        for i, m in enumerate(moves, 1):
            hint(f"move {i}/{len(moves)}: {m.task}")
            set_parent(c, m.task, parent, m)
        final = [s["gid"] for s in fetch_subtasks(c, parent)] if moves else current

    result = plan | {"final": final, "verified": final == target}
    emit(result)
    if final != target:
        fail("final subtask order differs from the target; see `final` vs `target`", 1)
