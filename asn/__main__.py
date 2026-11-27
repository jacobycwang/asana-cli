import typer

from asn import __version__, api_cmd, auth, docs_cmd
from asn.output import set_json
from asn.subtask_cmd import subtask_app
from asn.task_cmd import task_app

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help=(
        "Thin Asana REST CLI for coding agents. stdout is JSON; hints go to stderr. "
        "Token: ASANA_ACCESS_TOKEN. Exit codes: 0 ok, 1 error, 2 usage, 3 auth."
    ),
)


def _version(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def root(
    json_output: bool = typer.Option(
        False, "--json", help="Force JSON output (already the default)"
    ),
    version: bool = typer.Option(
        False, "--version", callback=_version, is_eager=True, help="Print the version"
    ),
) -> None:
    set_json(json_output)


app.add_typer(auth.app, name="auth")
app.command("api")(api_cmd.api)
app.command("docs")(docs_cmd.docs)
app.add_typer(task_app, name="task")
app.add_typer(subtask_app, name="subtask")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
