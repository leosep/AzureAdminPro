import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".azureadmin"
CONFIG_FILE = CONFIG_DIR / "config.json"
HISTORY_FILE = CONFIG_DIR / "history.json"
FAVORITES_FILE = CONFIG_DIR / "favorites.json"


def _ensure_dir():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def load_config():
    _ensure_dir()
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            return json.load(f)
    return {
        "output_format": "json",
        "subscription": None,
        "default_location": "eastus",
        "theme": "default",
    }


def save_config(config):
    _ensure_dir()
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def load_history():
    _ensure_dir()
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE) as f:
            return json.load(f)
    return []


def save_history(cmd):
    history = load_history()
    history.insert(0, {"cmd": cmd, "timestamp": __import__("datetime").datetime.now().isoformat()})
    if len(history) > 100:
        history = history[:100]
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)


def load_favorites():
    _ensure_dir()
    if FAVORITES_FILE.exists():
        with open(FAVORITES_FILE) as f:
            return json.load(f)
    return []


def save_favorites(favorites):
    _ensure_dir()
    with open(FAVORITES_FILE, "w") as f:
        json.dump(favorites, f, indent=2)


def toggle_favorite(cmd_label):
    favs = load_favorites()
    if cmd_label in favs:
        favs.remove(cmd_label)
        save_favorites(favs)
        return False
    favs.append(cmd_label)
    save_favorites(favs)
    return True
