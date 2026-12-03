"""Assign a fixed kiosk to a numbered point in the current walking graph."""

import click
from flask import current_app
from flask.cli import with_appcontext

from .config_edit import edit_config
from .data import KIOSK_ID_PATTERN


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

    with edit_config(campus) as config:
        kiosks = config.setdefault("kiosks", [])
        kiosk = next((item for item in kiosks if item["id"] == kiosk_id), None)
        if kiosk is None:
            kiosk = {"id": kiosk_id}
            kiosks.append(kiosk)
        kiosk.update(name=name, nodeId=node_id)
        kiosk.pop("location", None)

    click.echo(f"{kiosk_id}: point {node_id} ({campus.version}). Restart the backend to apply.")
