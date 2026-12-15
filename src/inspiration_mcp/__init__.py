import os
from pathlib import Path

# The library: images, DB, models. Default is the repo's gitignored data/ folder;
# INSPO_DATA_DIR moves it anywhere (iCloud, Dropbox, an external drive).
DATA_DIR = Path(
    os.environ.get("INSPO_DATA_DIR") or Path(__file__).resolve().parents[2] / "data"
).expanduser()
DB_NAME = "inspo.db"
