"""Serialize CLI edits to the shared backend configuration."""

import json
from contextlib import contextmanager

import click

from .data import read_json


@contextmanager
def edit_config(campus):
    path = campus.config_path
    pending = path.with_suffix(".json.tmp")
    try:
        writer = pending.open("x", encoding="utf-8", newline="\n")
    except FileExistsError as exc:
        raise click.ClickException(f"Another configuration write is pending: {pending.name}") from exc
    except OSError as exc:
        raise click.ClickException(str(exc)) from exc

    try:
        with writer:
            config = read_json(path)
            if not isinstance(config, dict) or config.get("mapVersion") != campus.version:
                raise click.ClickException("The map version changed. Run the command again.")
            yield config
            json.dump(config, writer, ensure_ascii=False, indent=2)
            writer.write("\n")
        pending.replace(path)
    except BaseException as exc:
        pending.unlink(missing_ok=True)
        if isinstance(exc, (OSError, ValueError)):
            raise click.ClickException(str(exc)) from exc
        raise
