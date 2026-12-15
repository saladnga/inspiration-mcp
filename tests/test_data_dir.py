import os
import subprocess
import sys


def data_dir_with(env_value):
    env = {k: v for k, v in os.environ.items() if k != "INSPO_DATA_DIR"}
    if env_value is not None:
        env["INSPO_DATA_DIR"] = env_value
    out = subprocess.run(
        [sys.executable, "-c", "from inspiration_mcp import DATA_DIR; print(DATA_DIR)"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    return out.stdout.strip()


def test_inspo_data_dir_overrides_default(tmp_path):
    assert data_dir_with(str(tmp_path / "lib")) == str(tmp_path / "lib")


def test_tilde_is_expanded():
    assert data_dir_with("~/inspo-lib") == os.path.expanduser("~/inspo-lib")


def test_default_is_repo_data_folder():
    assert data_dir_with(None).endswith(os.sep + "data")
