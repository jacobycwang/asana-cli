import json
import sys
from typing import Any, NoReturn


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def emit(obj: Any) -> None:
    sys.stdout.write(dumps(obj) + "\n")


def hint(msg: str) -> None:
    sys.stderr.write(msg.rstrip("\n") + "\n")


def fail(msg: str, code: int = 1) -> NoReturn:
    sys.stderr.write(f"error: {msg}\n")
    raise SystemExit(code)


_state = {"json": False}


def set_json(value: bool) -> None:
    _state["json"] = value


def json_mode() -> bool:
    return _state["json"]
