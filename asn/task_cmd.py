import typer

from asn.auth import client
from asn.output import emit

DEFAULT_TASK_FIELDS = (
    "name,completed,assignee.name,due_on,parent.name,memberships.project.name,"
    "memberships.section.name,permalink_url,notes"
)

task_app = typer.Typer(no_args_is_help=True, help="Read tasks.")


@task_app.command("get")
def get(
    gid: str = typer.Argument(..., help="Task gid"),
    opt_fields: str | None = typer.Option(
        None,
        "--opt-fields",
        "-q",
        help="Comma-separated opt_fields (default: name, assignee, due_on, notes, ...)",
    ),
) -> None:
    """Print one task's `data` object as JSON."""
    with client() as c:
        task = c.get_data(f"/tasks/{gid}", {"opt_fields": opt_fields or DEFAULT_TASK_FIELDS})
    emit(task)
