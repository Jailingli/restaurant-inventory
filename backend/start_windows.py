import argparse
import json
import logging
import os
import secrets
import sys
from pathlib import Path


def configure_runtime() -> tuple[Path, Path]:
    default_data_dir = Path(os.environ.get("PROGRAMDATA", Path.home())) / "RestaurantInventory"
    data_dir = Path(os.environ.get("APP_DATA_DIR", default_data_dir))
    data_dir.mkdir(parents=True, exist_ok=True)

    database_path = data_dir / "restaurant_inventory.sqlite3"
    runtime_path = data_dir / "runtime.json"
    if runtime_path.exists():
        runtime = json.loads(runtime_path.read_text(encoding="utf-8"))
    else:
        runtime = {"secret_key": secrets.token_urlsafe(48)}
        temporary_path = runtime_path.with_suffix(".tmp")
        temporary_path.write_text(json.dumps(runtime), encoding="utf-8")
        temporary_path.replace(runtime_path)

    os.environ["APP_DATA_DIR"] = str(data_dir)
    os.environ["DATABASE_URL"] = f"sqlite:///{database_path.as_posix()}"
    os.environ["SECRET_KEY"] = runtime["secret_key"]
    os.environ["ENVIRONMENT"] = "production"

    password_path = data_dir / "initial-admin-password.txt"
    if password_path.exists():
        password = password_path.read_text(encoding="utf-8").strip()
        if len(password) < 12:
            raise ValueError(f"Initial administrator password is invalid: {password_path}")
        os.environ["ADMIN_PASSWORD"] = password
    else:
        os.environ.setdefault("ADMIN_PASSWORD", "admin123")
    return data_dir, password_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Restaurant inventory server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()

    data_dir, password_path = configure_runtime()
    logs_dir = data_dir / "logs"
    logs_dir.mkdir(exist_ok=True)
    log_file = (logs_dir / "server.log").open("a", encoding="utf-8", buffering=1)
    sys.stdout = log_file
    sys.stderr = log_file
    logging.basicConfig(stream=log_file, level=logging.INFO)

    from seed import seed_database

    seed_database(include_demo_product=False)
    password_path.unlink(missing_ok=True)

    from app.main import app
    import uvicorn

    uvicorn.run(app, host=args.host, port=args.port, log_config=None)


if __name__ == "__main__":
    main()
