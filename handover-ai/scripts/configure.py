"""Create a local .env once. Never print a password or overwrite an existing file."""
from __future__ import annotations

import argparse
import getpass
import json
import os
from pathlib import Path
import secrets
import sys
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"


def prompt(label: str, default: str) -> str:
    return input(f"{label} [{default}]: ").strip() or default


def postgres_url() -> str:
    import psycopg
    from psycopg import sql

    print("PostgreSQL setup. Use a NEW database; do not point this rebuild at the old project schema.")
    host = prompt("Server", "127.0.0.1")
    port = int(prompt("Port", "5432"))
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535.")
    username = prompt("Database username", "postgres")
    database = prompt("New database name", "handover_ai_v2")
    password = getpass.getpass("Database password (not displayed): ")
    kwargs = {"host": host, "port": port, "user": username, "password": password, "connect_timeout": 8}
    try:
        with psycopg.connect(dbname=database, **kwargs) as connection:
            connection.execute("SELECT 1")
    except psycopg.errors.InvalidCatalogName:
        answer = input(f"Database {database!r} does not exist. Create it with this account? [y/N]: ").strip().lower()
        if answer not in {"y", "yes"}:
            raise RuntimeError("Create the database in pgAdmin, then run setup again.")
        with psycopg.connect(dbname="postgres", autocommit=True, **kwargs) as connection:
            connection.execute(sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0").format(sql.Identifier(database), sql.Identifier(username)))
        with psycopg.connect(dbname=database, **kwargs) as connection:
            connection.execute("SELECT 1")
    host_component = f"[{host}]" if ":" in host and not host.startswith("[") else host
    return f"postgresql+psycopg://{quote(username, safe='')}:{quote(password, safe='')}@{host_component}:{port}/{quote(database, safe='')}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqlite", action="store_true", help="Use the explicit local quick-start database instead of PostgreSQL.")
    args = parser.parse_args()
    env_path = BACKEND / ".env"
    (BACKEND / "data").mkdir(parents=True, exist_ok=True)
    if env_path.exists():
        print("Using existing backend/.env; no configuration or secret was changed.")
        if args.sqlite:
            print("--sqlite only affects initial configuration. Existing database settings take precedence.")
        return 0

    url = "sqlite:///data/handover.db" if args.sqlite else postgres_url()
    values = {
        "DATABASE_URL": url,
        "SECRET_KEY": secrets.token_urlsafe(48),
        "DATA_DIR": "data",
        "CHAT_PROVIDER": "trained",
        "OLLAMA_FALLBACK": "false",
        "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
        "OLLAMA_MODEL": "qwen2.5:3b",
        "EMBEDDING_MODEL": "BAAI/bge-small-en-v1.5",
        "WHISPER_MODEL": "base",
        "CORS_ORIGINS": "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8000,http://localhost:8000",
    }
    # x mode fails instead of overwriting if another setup process created it.
    descriptor = os.open(env_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as file:
        file.write("# Local configuration. Keep private; do not commit.\n")
        file.write("# Created by scripts/configure.py. Existing data is never reset by setup.\n")
        for key, value in values.items():
            file.write(f"{key}={json.dumps(value)}\n")
    print("Created backend/.env with a new random signing key.")
    print("Database mode: " + ("SQLite quick start" if args.sqlite else "PostgreSQL"))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nConfiguration cancelled; no existing data was changed.", file=sys.stderr)
        raise SystemExit(1)
    except Exception as exc:
        # psycopg errors identify connection failures but do not contain the password.
        print(f"Configuration failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
