"""ViceCut command line: ``vicecut <command>``."""

from __future__ import annotations

import argparse
import logging
import os
import queue
import secrets
import sys
import threading
import webbrowser
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlparse

from vicecut import __version__
from vicecut.adapters.tiktok.oauth_callback import code_from_redirect_url, wait_for_code
from vicecut.adapters.tiktok.official import PkcePair
from vicecut.bootstrap.config import load_config
from vicecut.bootstrap.container import Container
from vicecut.bootstrap.hook_eval import clip_cases, evaluate, fixture_cases, render_report
from vicecut.bootstrap.init_config import ensure_config
from vicecut.bootstrap.runtime import (
    AutonomousRunner,
    ThreadSessionStarter,
    install_stop_signals,
)
from vicecut.bootstrap.serve import add_commands as add_serve_commands
from vicecut.domain.errors import ViceCutError
from vicecut.domain.models import MomentCandidate, PublicationStatus

log = logging.getLogger("vicecut")
Handler = Callable[[argparse.Namespace], int]


def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.config)
    if ensure_config(target, os.environ):
        print(
            f"Created {target}. Add GTA 6 channels and TikTok accounts in Studio (vicecut serve)."
        )
    else:
        print(f"{target} already exists, keeping it.")
    container = _container(args)
    for path in container.ensure_dirs():
        print(f"  folder: {path}")
    container.store  # noqa: B018 - creates the database schema
    return 0


def cmd_discover(args: argparse.Namespace) -> int:
    streams = _container(args).collector.live_streams()
    for s in streams:
        source = "tự tìm" if s.channel.auto_discovered else "watchlist"
        print(f"{s.concurrent_viewers:>7} 👀  {s.channel.name} — {s.title}  [{source}]  {s.url}")
    print(f"{len(streams)} livestream đang phát.")
    return 0


def cmd_scan_vod(args: argparse.Namespace) -> int:
    container = _container(args)
    publisher = None if args.no_publish else container.publish_service
    result = container.vod_scanner(publisher).scan(args.url, args.max_clips)
    print(f"{result.candidates} khoảnh khắc phát hiện, {len(result.produced)} clip đã render:")
    for item in result.produced:
        print(f"  [{item.verdict.viral_score}/10] {item.clip.path}  — {item.verdict.hook}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    container = _container(args)
    container.ensure_dirs()
    candidates: queue.Queue[MomentCandidate] = queue.Queue()
    session = container.live_session(candidates.put)
    supervisor = container.supervisor(ThreadSessionStarter(session))
    runner = AutonomousRunner(
        candidates,
        container.producer,
        container.publish_service,
        container.recorder.maintain,  # watchdog (restart dead ffmpeg) + prune
        container.runner_settings,
    )
    stop = threading.Event()
    install_stop_signals(stop)  # SIGINT, SIGTERM, SIGBREAK (Windows) where available
    print("ViceCut đang chạy tự động. Ctrl+C để dừng.")
    runner.run(supervisor, stop)
    return 0


def cmd_publish(args: argparse.Namespace) -> int:
    done = _container(args).publish_service.publish_due()
    for p in done:
        print(f"{p.status}: {p.account} {p.remote_ref or p.error}")
    print(f"{len(done)} bài đã xử lý.")
    return 0


def cmd_queue(args: argparse.Namespace) -> int:
    store = _container(args).store
    for status in (PublicationStatus.HELD, PublicationStatus.QUEUED, PublicationStatus.FAILED):
        for p in store.publications_with_status(status):
            print(f"{status:<9} {p.id}  {p.account:<12} {p.clip_path.name}  {p.error or ''}")
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    publication = _container(args).publish_service.approve(args.publication_id)
    print(f"Đã duyệt {publication.id} → hàng đợi đăng của {publication.account}.")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    for table, counts in _container(args).store.counts().items():
        print(f"{table}: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    return 0


def cmd_tiktok_login(args: argparse.Namespace) -> int:
    _container(args).browser_publisher.login(args.account)
    print(f"Đã lưu phiên đăng nhập cho {args.account}.")
    return 0


def cmd_tiktok_auth(args: argparse.Namespace) -> int:
    container = _container(args)
    oauth, redirect = container.tiktok_oauth, container.tiktok_app.redirect_uri
    state, pkce = secrets.token_urlsafe(24), PkcePair.generate()
    url = oauth.authorize_url(state, pkce)
    print(f"Mở link sau để cấp quyền cho '{args.account}':\n{url}\n")
    webbrowser.open(url)
    if urlparse(redirect).hostname in {"localhost", "127.0.0.1"}:
        code = wait_for_code(redirect, state)
    else:
        code = code_from_redirect_url(input("Dán URL sau khi TikTok chuyển hướng: ").strip(), state)
    container.token_store.save(args.account, oauth.exchange_code(code, pkce))
    print(f"Đã lưu token TikTok cho {args.account}.")
    return 0


def cmd_rehook(args: argparse.Namespace) -> int:
    service = _container(args).rehook_service
    ids = service.pending() if args.all_pending else [args.clip_id]
    if not ids or ids == [None]:
        print("Cần <clip_id> hoặc --all-pending.", file=sys.stderr)
        return 2
    for moment_id in ids:
        try:
            decision = service.rehook(moment_id)
        except ViceCutError as exc:
            print(f"  {moment_id}: bỏ qua ({exc})")
            continue
        print(f"  {moment_id}: {decision.chosen.text}  [{decision.chosen.kind}]")
    return 0


def cmd_hooks_eval(args: argparse.Namespace) -> int:
    container = _container(args)
    cases = fixture_cases(Path(args.fixtures)) if args.fixtures else []
    cases += clip_cases(container.rehook_service, container.store, args.clips)
    results = evaluate(container.hook_writer, cases)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_report(results), encoding="utf-8")
    print(f"{len(results)} trường hợp → {out.resolve()}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=Path(sys.argv[0]).stem or "vicecut", description=__doc__)
    parser.add_argument("-c", "--config", default="config.toml", help="đường dẫn file config")
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    _add(sub, "init", cmd_init, "tạo config.toml, thư mục dữ liệu và database")
    _add(sub, "discover", cmd_discover, "liệt kê livestream GTA 6 đang phát")
    scan = _add(sub, "scan-vod", cmd_scan_vod, "cắt clip từ một buổi live đã kết thúc")
    scan.add_argument("url")
    scan.add_argument("--max-clips", type=int, default=5)
    scan.add_argument("--no-publish", action="store_true", help="chỉ render, không xếp hàng đăng")
    _add(sub, "run", cmd_run, "chạy tự động: tìm live → cắt → đăng")
    _add(sub, "publish", cmd_publish, "đăng các clip đến lượt (một lần)")
    _add(sub, "queue", cmd_queue, "xem hàng đợi đăng")
    approve = _add(sub, "approve", cmd_approve, "duyệt clip từ kênh tự tìm thấy")
    approve.add_argument("publication_id")
    _add(sub, "status", cmd_status, "thống kê")
    add_serve_commands(sub)
    rehook = _add(sub, "rehook", cmd_rehook, "viết lại hook + render lại clip chưa đăng")
    rehook.add_argument("clip_id", nargs="?")
    rehook.add_argument("--all-pending", action="store_true", help="mọi clip chưa đăng")
    hooks_eval = _add(sub, "hooks-eval", cmd_hooks_eval, "đánh giá hook, xuất báo cáo HTML")
    hooks_eval.add_argument(
        "--fixtures", default="python/tests/fixtures/hooks", help="'' để bỏ qua"
    )
    hooks_eval.add_argument("--clips", type=int, default=5, help="số clip gần nhất trong data/")
    hooks_eval.add_argument("--out", default="out/hook_eval.html")
    login = _add(sub, "tiktok-login", cmd_tiktok_login, "đăng nhập TikTok bằng trình duyệt")
    login.add_argument("account")
    auth = _add(sub, "tiktok-auth", cmd_tiktok_auth, "kết nối API TikTok chính thức (OAuth)")
    auth.add_argument("account")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(threadName)s %(name)s: %(message)s",
    )
    handler: Handler = args.handler
    try:
        return handler(args)
    except ViceCutError as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1


def _add(
    sub: argparse._SubParsersAction[argparse.ArgumentParser],
    name: str,
    handler: Handler,
    help_text: str,
) -> argparse.ArgumentParser:
    parser = sub.add_parser(name, help=help_text)
    parser.set_defaults(handler=handler)
    return parser


def _container(args: argparse.Namespace) -> Container:
    return Container(load_config(Path(args.config)))
