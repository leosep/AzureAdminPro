import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

CONFIG_DIR = Path.home() / ".azureadmin"
CONFIG_FILE = CONFIG_DIR / "config.json"
HISTORY_FILE = CONFIG_DIR / "history.json"
FAVORITES_FILE = CONFIG_DIR / "favorites.json"

MAX_HISTORY = 100

DEFAULT_CONFIG = {
    "output_format": "json",
    "subscription": None,
    "default_location": "eastus",
    "theme": "default",
}


def _load(path, expected_type):
    """Read a JSON file; None if it is missing, unreadable or not the expected type."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return None
    except ValueError:
        data = None
    if isinstance(data, expected_type):
        return data
    # Keep the damaged file so nothing is lost when a new one is written.
    try:
        os.replace(path, path.with_name(path.name + ".corrupt"))
    except OSError:
        pass
    return None


def _save(path, data):
    """Write atomically, so an interruption never leaves a half-written file.

    Returns False if it can't be written: losing a preference or a history entry
    must not bring the application down.
    """
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except OSError:
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
        return False


def load_config():
    return {**DEFAULT_CONFIG, **(_load(CONFIG_FILE, dict) or {})}


def save_config(config):
    return _save(CONFIG_FILE, config)


def load_history():
    items = _load(HISTORY_FILE, list) or []
    return [i for i in items if isinstance(i, dict) and isinstance(i.get("cmd"), str)]


def save_history(cmd):
    history = load_history()
    history.insert(0, {"cmd": cmd, "timestamp": datetime.now().isoformat()})
    return _save(HISTORY_FILE, history[:MAX_HISTORY])


def load_favorites():
    return [f for f in (_load(FAVORITES_FILE, list) or []) if isinstance(f, str)]


def save_favorites(favorites):
    return _save(FAVORITES_FILE, favorites)


def toggle_favorite(cmd_label):
    favs = load_favorites()
    added = cmd_label not in favs
    if added:
        favs.append(cmd_label)
    else:
        favs.remove(cmd_label)
    save_favorites(favs)
    return added
