"""Publish and withdraw a prepared notice without restarting the server."""

from datetime import datetime, timezone

import click
from flask import current_app
from flask.cli import with_appcontext

from .config_edit import edit_config
from .data import read_json


@click.command("set-notice")
@click.argument("notice_id")
@click.argument("state", type=click.Choice(["on", "off"], case_sensitive=False))
@with_appcontext
def set_notice(notice_id, state):
    """Turn a prepared notice ON or OFF by NOTICE_ID."""
    campus = current_app.extensions["campus"]
    try:
        presets = read_json(campus.config_path.with_name("notice_presets.json"))
    except (OSError, ValueError) as exc:
        raise click.ClickException(f"Could not read notice_presets.json: {exc}") from exc
    if not isinstance(presets, dict):
        raise click.ClickException("notice_presets.json must contain an object keyed by notice ID.")
    if notice_id not in presets:
        raise click.ClickException(f"Unknown notice preset: {notice_id}")
    preset = presets[notice_id]

    with edit_config(campus) as config:
        notices = config.get("notices", [])
        campus.validate_notices(notices)
        notices = [notice for notice in notices if notice["id"] != notice_id]
        if state == "on":
            if not isinstance(preset, dict):
                raise click.ClickException(f"Notice preset {notice_id} must be an object.")
            now = datetime.now(timezone.utc).isoformat()
            notices.append({**preset, "id": notice_id, "startsAt": now, "endsAt": None, "updatedAt": now})
            campus.validate_notices(notices)
        config["notices"] = notices

    click.echo(f"{notice_id}: {state.upper()}")
