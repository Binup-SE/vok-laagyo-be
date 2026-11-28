import click
from flask import Flask
from flask.cli import with_appcontext

from seeds.client_seed import seed_dev_client
from seeds.superadmin_seed import SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD, seed_superadmin
from seeds.user_seed import DEV_USER_EMAIL, DEV_USER_PASSWORD, seed_dev_user


@click.command("seed")
@with_appcontext
def seed_command():
    """Load development seed data."""
    superadmin = seed_superadmin()
    click.echo(f"Seeded superadmin: {superadmin.email} ({superadmin.id})")
    click.echo(f"Superadmin login: {SUPERADMIN_EMAIL} / {SUPERADMIN_PASSWORD}")

    client = seed_dev_client()
    click.echo(f"Seeded client: {client.name} ({client.id})")

    user = seed_dev_user()
    click.echo(f"Seeded user: {user.email} ({user.id})")
    click.echo(f"Client login: {DEV_USER_EMAIL} / {DEV_USER_PASSWORD}")


def register_seed_commands(app: Flask) -> None:
    app.cli.add_command(seed_command)
