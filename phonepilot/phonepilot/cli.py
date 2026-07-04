"""CLI for PhonePilot."""

import asyncio
import json
import logging

import click
import uvicorn

from .api import create_app
from .exceptions import PhonePilotError, PlannerError
from .manager import MobileDeviceManager


@click.group()
@click.option("-v", "--verbose", is_flag=True)
def main(verbose: bool) -> None:
    logging.basicConfig(level=logging.DEBUG if verbose else logging.WARNING)


@main.command()
@click.option("--host", default="0.0.0.0")
@click.option("--port", default=8080, type=int)
@click.option("--no-demo", is_flag=True, help="Hide demo device")
def serve(host: str, port: int, no_demo: bool) -> None:
    """Start the PhonePilot web server."""
    mgr = MobileDeviceManager(include_demo=not no_demo)
    app = create_app(mgr)
    click.echo(f"PhonePilot → http://{host}:{port}")
    uvicorn.run(app, host=host, port=port)


@main.command("discover")
def discover_cmd() -> None:
    """List available devices."""

    async def _run() -> None:
        devices = await MobileDeviceManager().discover_devices()
        click.echo(json.dumps(devices, indent=2))

    asyncio.run(_run())


@main.command("connect")
@click.argument("device_id")
@click.option("--platform", default="demo", type=click.Choice(["demo", "android"]))
def connect_cmd(device_id: str, platform: str) -> None:
    """Connect to a device."""

    async def _run() -> None:
        mgr = MobileDeviceManager()
        info = await mgr.connect_device(device_id, platform)
        click.echo(json.dumps(info, indent=2))

    asyncio.run(_run())


@main.command("run")
@click.argument("device_id")
@click.argument("instruction")
@click.option("--platform", default="demo")
@click.option("--no-llm", is_flag=True)
def run_cmd(device_id: str, instruction: str, platform: str, no_llm: bool) -> None:
    """Execute a natural-language command."""

    async def _run() -> None:
        mgr = MobileDeviceManager()
        await mgr.connect_device(device_id, platform)
        try:
            result = await mgr.execute_ai_command(device_id, instruction, use_llm=not no_llm)
            click.echo(json.dumps(result, indent=2))
        except PlannerError as exc:
            raise click.ClickException(str(exc)) from exc
        except PhonePilotError as exc:
            raise click.ClickException(str(exc)) from exc

    asyncio.run(_run())


if __name__ == "__main__":
    main()
