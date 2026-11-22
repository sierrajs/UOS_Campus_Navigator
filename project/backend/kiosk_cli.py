"""Assign a fixed kiosk to a numbered point in the current walking graph."""

import json

import click
from flask import current_app
from flask.cli import with_appcontext

from .data import KIOSK_ID_PATTERN, read_json


@click.command("set-kiosk")
@click.argument("kiosk_id")
@click.argument("node_id", type=click.IntRange(min=1))
@click.option("--name", required=True, help="Name displayed for the kiosk.")
@with_appcontext
def set_kiosk(kiosk_id, node_id, name):
    """Register or move KIOSK_ID to a walking-graph NODE_ID."""
    campus = current_app.extensions["campus"]
    if not KIOSK_ID_PATTERN.fullmatch(kiosk_id):
        raise click.BadParameter("Use 1–40 lowercase letters, digits, or hyphens.", param_hint="KIOSK_ID")
    if node_id not in campus.nodes:
        raise click.BadParameter(f"Point is not in map {campus.version}.", param_hint="NODE_ID")
    name = name.strip()
    if not name:
        raise click.BadParameter("Enter a display name.", param_hint="--name")

    path = campus.root / "project/data/backend_config.json"
    pending = path.with_suffix(".json.tmp")
    try:
        # Exclusively reserve the temporary file before reading the config.
        writer = pending.open("x", encoding="utf-8", newline="\n")
    except FileExistsError as exc:
        raise click.ClickException(f"Another configuration write is pending: {pending.name}") from exc
    except OSError as exc:
        raise click.ClickException(str(exc)) from exc

    try:
        with writer:
            config = read_json(path)
            if config["mapVersion"] != campus.version:
                raise click.ClickException("The map version changed. Run the command again.")
            kiosks = config.setdefault("kiosks", [])
            kiosk = next((item for item in kiosks if item["id"] == kiosk_id), None)
            if kiosk is None:
                kiosk = {"id": kiosk_id}
                kiosks.append(kiosk)
            kiosk.update(name=name, nodeId=node_id)
            kiosk.pop("location", None)
            json.dump(config, writer, ensure_ascii=False, indent=2)
            writer.write("\n")
        pending.replace(path)
    except (OSError, ValueError, click.ClickException, KeyboardInterrupt) as exc:
        pending.unlink(missing_ok=True)
        if isinstance(exc, (OSError, ValueError)):
            raise click.ClickException(str(exc)) from exc
        raise

    click.echo(f"{kiosk_id}: point {node_id} ({campus.version}). Restart the backend to apply.")
