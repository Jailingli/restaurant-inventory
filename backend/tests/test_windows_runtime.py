import json
import os

from start_windows import configure_runtime


def test_windows_runtime_persists_sqlite_config_and_uses_setup_password(tmp_path, monkeypatch):
    data_dir = tmp_path / "app-data"
    monkeypatch.setenv("APP_DATA_DIR", str(data_dir))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    password_file = data_dir / "initial-admin-password.txt"
    data_dir.mkdir()
    password_file.write_text("a-secure-password-123", encoding="utf-8")

    configured_dir, returned_password_file = configure_runtime()
    saved_runtime = json.loads((data_dir / "runtime.json").read_text(encoding="utf-8"))
    first_secret = saved_runtime["secret_key"]

    assert configured_dir == data_dir
    assert returned_password_file == password_file
    assert os.environ["DATABASE_URL"].startswith("sqlite:///")
    assert os.environ["SECRET_KEY"] == first_secret
    assert os.environ["ADMIN_PASSWORD"] == "a-secure-password-123"

    configure_runtime()
    assert json.loads((data_dir / "runtime.json").read_text(encoding="utf-8"))["secret_key"] == first_secret
