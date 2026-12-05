"""``vicecut serve`` (web UI + API) and ``vicecut openapi`` (dump the contract)."""

from __future__ import annotations

import argparse
import getpass
import json
import os
from pathlib import Path

import uvicorn

from vicecut.adapters.auth.credentials import OsRandom, credential_store
from vicecut.adapters.system import SystemClock
from vicecut.application.use_cases.auth import AuthDeps, AuthService
from vicecut.bootstrap.config import load_config
from vicecut.bootstrap.container import Container
from vicecut.bootstrap.factories import StudioAdapters
from vicecut.bootstrap.factories.demo import DemoStudioAdapters
from vicecut.bootstrap.factories.demo_replayable import ReplayableDemoAdapters
from vicecut.bootstrap.factories.real import RealStudioAdapters
from vicecut.bootstrap.init_config import ensure_config
from vicecut.bootstrap.studio import Studio, build_studio, check_bind
from vicecut.domain.errors import ConfigError

DEFAULT_PORT = 8080


def cmd_serve(args: argparse.Namespace) -> int:
    studio = _studio(args)
    try:
        check_bind(args.host, studio.auth.enabled)
    except ConfigError:
        studio.shutdown()
        raise
    mode = "DEMO (simulated data)" if args.demo else "live data"
    print(f"ViceCut ({mode}): http://{args.host}:{args.port}  — press Ctrl+C to stop")
    try:
        uvicorn.run(studio.app, host=args.host, port=args.port, log_level="info")
    finally:
        studio.shutdown()
    return 0


def cmd_set_password(args: argparse.Namespace) -> int:
    """Set (or change) the Studio password from a terminal, so it never appears in a URL or log."""
    store = credential_store(load_config(Path(args.config)).app.data_dir)
    service = AuthService(AuthDeps(store, OsRandom(), SystemClock()))
    current = getpass.getpass("Current password: ") if service.enabled else ""
    new = getpass.getpass("New password (8+ characters): ")
    if getpass.getpass("Repeat the new password: ") != new:
        print("The two passwords differ; nothing was changed.")
        return 1
    service.set_password(current, new)
    print("Password saved. Studio will ask for it at the next sign-in.")
    return 0


def cmd_openapi(args: argparse.Namespace) -> int:
    studio = build_studio(DemoStudioAdapters(), demo=True)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    schema = studio.app.openapi()
    out.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    studio.shutdown()
    print(f"OpenAPI → {out}")
    return 0


def add_commands(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    serve = sub.add_parser("serve", help="open ViceCut (web UI)")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=DEFAULT_PORT)
    serve.add_argument(
        "--demo", action="store_true", help="simulated data, no real services are called"
    )
    serve.add_argument(
        "--first-run",
        action="store_true",
        help="with --demo: behave like a new installation, so the setup wizard can be tried",
    )
    serve.add_argument(
        "--replayable",
        action="store_true",
        help="with --demo: a stopped clock and counting IDs, the same answers on every start",
    )
    serve.set_defaults(handler=cmd_serve)
    password = sub.add_parser("set-password", help="protect Studio with a password")
    password.set_defaults(handler=cmd_set_password)
    openapi = sub.add_parser("openapi", help="export the OpenAPI contract")
    openapi.add_argument("--out", default="web/openapi.json")
    openapi.set_defaults(handler=cmd_openapi)


def _studio(args: argparse.Namespace) -> Studio:
    if not args.demo and ensure_config(Path(args.config), os.environ):
        print(f"Created {args.config} with the default settings (change them in Studio).")
    adapters: StudioAdapters = (
        demo_adapters(args)
        if args.demo
        else RealStudioAdapters(Container(load_config(Path(args.config))))
    )
    return build_studio(adapters, demo=args.demo, bind=f"{args.host}:{args.port}")


def demo_adapters(args: argparse.Namespace) -> DemoStudioAdapters:
    if args.replayable:
        return ReplayableDemoAdapters()
    return DemoStudioAdapters(first_run=args.first_run, with_media=True)
