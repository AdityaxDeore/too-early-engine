"""Create an API key: `python -m app.keys create <name>`. Prints the raw key once; only its hash is stored."""

from __future__ import annotations

import argparse

from too_early_engine import Settings
from too_early_engine.store import Store


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.keys")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create", help="create a user and API key")
    create.add_argument("name")
    args = parser.parse_args(argv)
    store = Store(Settings.from_env().database_url)
    store.init()
    print(store.create_api_key(args.name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
