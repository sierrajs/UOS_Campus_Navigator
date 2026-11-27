"""Refresh the WISE snapshot once or at a fixed interval."""

import time

import click
from flask import current_app
from flask.cli import with_appcontext

from .errors import ApiError


@click.command("refresh-wise-cache")
@click.option("--watch", is_flag=True, help="Refresh immediately and repeat on the configured interval.")
@with_appcontext
def refresh_wise_cache(watch):
    """Fetch the configured term and update its shared search cache."""
    cache = current_app.extensions["wise_cache"]
    service = current_app.extensions["wise"]
    interval = current_app.config["WISE_CACHE_REFRESH_INTERVAL_SECONDS"]
    while True:
        try:
            stamp, courses, rooms = cache.refresh(service)
            click.echo(f"{cache.year}/{cache.term} updated at {stamp} ({courses} timetable rows, {rooms} rooms).")
        except (ApiError, OSError, ValueError) as exc:
            message = exc.detail if isinstance(exc, ApiError) else "Could not save the WISE cache."
            if not watch:
                raise click.ClickException(message) from None
            click.echo(message, err=True)
        if not watch:
            return
        time.sleep(interval)
