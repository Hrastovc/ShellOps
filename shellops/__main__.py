"""ShellOps CLI — sync, validate, attach, logs."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from backend.config import load_config
from backend.engine import ManifestValidationError, TmuxEngine
from backend.layers import load_users, resolve_layer_root
from shellops.sync import sync_user_layers
from shellops.validate import validate_all, validate_manifest_file

REPO_ROOT = Path(__file__).resolve().parents[1]


def _engine() -> TmuxEngine:
    config = load_config(root=REPO_ROOT)
    return TmuxEngine(config=config)


def cmd_sync(args: argparse.Namespace) -> int:
    config = load_config(root=REPO_ROOT)
    users = load_users(config.users_dir)
    if args.user:
        users = [u for u in users if u.user == args.user]
        if not users:
            print(f"Unknown user: {args.user}", file=sys.stderr)
            return 1

    engine = TmuxEngine(config=config)
    for user in users:
        running = engine.running_manifests_for_user(user.user)
        if running and not args.force:
            names = ", ".join(m.namespace_id for m in running)
            print(
                f"Refusing sync for {user.user}: running workflows: {names}",
                file=sys.stderr,
            )
            return 2

    status_path = config.sync_status_path
    status_path.parent.mkdir(parents=True, exist_ok=True)
    if status_path.is_file():
        all_status = json.loads(status_path.read_text(encoding="utf-8"))
    else:
        all_status = {"users": {}}

    for user in users:
        result = sync_user_layers(user, config=config, dry_run=args.dry_run)
        all_status.setdefault("users", {})[user.user] = {
            "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "layers": result,
        }
        for layer_result in result:
            if layer_result.get("local_override"):
                print(f"[{user.user}] layer {layer_result['name']}: using local override")
            elif layer_result.get("dry_run"):
                print(f"[{user.user}] layer {layer_result['name']}: dry run")
            else:
                print(
                    f"[{user.user}] layer {layer_result['name']}: "
                    f"ref={layer_result.get('ref')} sha={layer_result.get('sha', 'n/a')}"
                )

    if not args.dry_run:
        status_path.write_text(json.dumps(all_status, indent=2) + "\n", encoding="utf-8")
    return 0


def cmd_layers_list(args: argparse.Namespace) -> int:
    config = load_config(root=REPO_ROOT)
    for user in load_users(config.users_dir):
        print(f"user={user.user} unix_user={user.unix_user}")
        for layer in user.layers:
            root = resolve_layer_root(layer)
            override = " (local override)" if layer.local_path and layer.local_path.is_dir() else ""
            print(f"  - {layer.name}: {root}{override}")
    return 0


def cmd_workflows_list(args: argparse.Namespace) -> int:
    engine = _engine()
    try:
        manifests = engine.list_manifests(refresh=True)
    except ManifestValidationError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    for manifest in manifests:
        origin = "core" if manifest.is_core else manifest.layer_name
        print(f"{manifest.namespace_id}\t{manifest.title}\t({origin})")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    config = load_config(root=REPO_ROOT)
    engine = _engine()
    errors = validate_all(engine, user=args.user, config=config)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("All manifests valid.")
    return 0


def cmd_attach(args: argparse.Namespace) -> int:
    engine = _engine()
    manifest = engine.get_manifest(args.workflow_id)
    if manifest is None:
        print(f"Unknown workflow: {args.workflow_id}", file=sys.stderr)
        return 1
    return subprocess.call(["tmux", "attach", "-t", manifest.tmux_session])


def cmd_logs(args: argparse.Namespace) -> int:
    engine = _engine()
    manifest = engine.get_manifest(args.workflow_id)
    if manifest is None:
        print(f"Unknown workflow: {args.workflow_id}", file=sys.stderr)
        return 1
    log_path = Path(manifest.log_path)
    if not log_path.is_file():
        print(f"Log not found: {log_path}", file=sys.stderr)
        return 1
    tail_args = ["tail", "-f", str(log_path)] if args.follow else ["tail", "-n", str(args.lines), str(log_path)]
    return subprocess.call(tail_args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="shellops", description="ShellOps operator CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sync = sub.add_parser("sync", help="Clone or update user layer repositories")
    sync.add_argument("--user", help="Sync a single ShellOps user")
    sync.add_argument("--dry-run", action="store_true")
    sync.add_argument("--force", action="store_true", help="Sync even if workflows are running")
    sync.set_defaults(func=cmd_sync)

    layers = sub.add_parser("layers", help="Layer commands")
    layers_sub = layers.add_subparsers(dest="layers_cmd", required=True)
    layers_list = layers_sub.add_parser("list", help="List configured layers")
    layers_list.set_defaults(func=cmd_layers_list)

    workflows = sub.add_parser("workflows", help="Workflow commands")
    workflows_sub = workflows.add_subparsers(dest="workflows_cmd", required=True)
    workflows_list = workflows_sub.add_parser("list", help="List discovered workflows")
    workflows_list.set_defaults(func=cmd_workflows_list)

    validate = sub.add_parser("validate", help="Validate manifests and scripts")
    validate.add_argument("--user", help="Validate layers for one user only")
    validate.set_defaults(func=cmd_validate)

    attach = sub.add_parser("attach", help="Attach to workflow tmux session")
    attach.add_argument("workflow_id")
    attach.set_defaults(func=cmd_attach)

    logs = sub.add_parser("logs", help="Show workflow status log")
    logs.add_argument("workflow_id")
    logs.add_argument("-f", "--follow", action="store_true")
    logs.add_argument("-n", "--lines", type=int, default=40)
    logs.set_defaults(func=cmd_logs)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
