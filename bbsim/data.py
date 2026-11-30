"""Loads the extracted game data (run tools/extract_game_data.py to regenerate)."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_cache = {}


def _load(name):
    if name not in _cache:
        with open(os.path.join(ROOT, "data", name + ".json"), encoding="utf-8") as f:
            _cache[name] = json.load(f)
    return _cache[name]


def item(key):
    """Item data by script path below scripts/items, e.g. 'weapons/two_handed_hammer'."""
    items = _load("items")
    if key not in items:
        raise KeyError(f"Unknown item '{key}' (see data/items.json)")
    return items[key]


def actor_stats(key):
    """Const.Tactical.Actor table, e.g. 'OrcWarrior'."""
    return _load("actors")[key]


def perk_group(pg_id):
    return _load("perk_groups")[pg_id]["tree"]


def all_items():
    return _load("items")
