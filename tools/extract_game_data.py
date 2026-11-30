"""Extracts item and enemy stat data for the simulator from the game and mod scripts.

Sources (applied in this order, like the game's hook order):
  1. game_scripts/scripts/...   decompiled vanilla (current data_001.dat, see tools/decompile_game.md)
  2. Reforged 0.9.3 hooks       installed_mods/unpacked/mod_reforged_core-0.9.3/mod_reforged/hooks/...
  3. NWM hooks                  mod_reforged_new_weapon_masteries/nwm/**/hooks/...

Output:
  data/items.json   one entry per item script (weapons, armor, helmets, shields)
  data/actors.json  Const.Tactical.Actor stat tables (vanilla + Reforged editEntity/addEntity/addActor)

Only simple statements are understood (this.m.X = / += / -= literal, setCategories, setWeaponType). Anything else
in a create() hook is listed under "unparsed" so it can be checked by hand.

Run:  python tools/extract_game_data.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.path.join(ROOT, "game_scripts", "scripts")
BB = os.path.dirname(ROOT)
REFORGED = os.path.join(BB, "installed_mods", "unpacked", "mod_reforged_core-0.9.3", "mod_reforged")
REFORGED_SCRIPTS = os.path.join(BB, "installed_mods", "unpacked", "mod_reforged_core-0.9.3", "scripts")
NWM = os.path.join(BB, "mod_reforged_new_weapon_masteries", "nwm")

WEAPON_TYPE_DEFAULT_REACH = {  # Reforged config/reach.nut WeaponTypeDefault
    "Axe": 3, "Bow": 0, "Cleaver": 4, "Crossbow": 0, "Dagger": 1, "Firearm": 0, "Flail": 4, "Hammer": 3,
    "Mace": 3, "Polearm": 7, "Spear": 5, "Sword": 4, "Throwing": 0,
}
# MSU Const.Items.WeaponType names (msu/config/items.nut); Categories words map onto these
WEAPON_TYPES = ["Axe", "Bow", "Cleaver", "Crossbow", "Dagger", "Firearm", "Flail", "Hammer", "Mace", "Polearm",
                "Sling", "Spear", "Sword", "Staff", "Throwing", "Musical"]


def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def strip_comments(s):
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return re.sub(r"//[^\n]*", "", s)


def parse_literal(v):
    v = v.strip().rstrip(";").strip()
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d*\.\d+(e-?\d+)?|-?\d+\.\d*", v):
        return float(v)
    if v in ("true", "false"):
        return v == "true"
    m = re.fullmatch(r'"((?:[^"\\]|\\.)*)"', v)
    if m:
        return m.group(1).replace("\\'", "'")
    if "ItemType." in v:
        return {"flags": re.findall(r"ItemType\.(\w+)", v)}
    if "WeaponType." in v:
        return {"weapon_types": re.findall(r"WeaponType\.(\w+)", v)}
    return {"raw": v}


def block_after(src, start):
    """Returns the text of the {...} block whose opening brace is at or after start."""
    i = src.index("{", start)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[i + 1:j]
    return src[i + 1:]


def function_body(src, name):
    m = re.search(r"function\s+" + name + r"\s*\(", src)
    return block_after(src, m.end()) if m else None


def apply_statements(item, body, unparsed, origin):
    for stmt in re.split(r";\s*\n|;\s*$|\n", body):
        st = stmt.strip()
        if not st or st.startswith("__original") or st.startswith("this.") is False and st in ("{", "}"):
            continue
        m = re.fullmatch(r"this\.m\.(\w+)\s*([-+*]?=)\s*(.+?);?", st)
        if m:
            key, op, val = m.group(1), m.group(2), parse_literal(m.group(3))
            if op == "=" and isinstance(val, dict) and "flags" in val and f"this.m.{key}" in m.group(3) \
                    and isinstance(item.get(key), dict):
                # e.g. Reforged: this.m.ItemType = this.m.ItemType | ::Const.Items.ItemType.RF_Southern (add, not replace)
                item[key] = {"flags": item[key].get("flags", []) + [f for f in val["flags"]
                                                                    if f not in item[key].get("flags", [])]}
            elif op == "=":
                item[key] = val
            elif isinstance(val, (int, float)) and isinstance(item.get(key), (int, float)):
                item[key] = item[key] + val if op == "+=" else item[key] - val if op == "-=" else item[key] * val
            elif op == "+=" and isinstance(val, str) and isinstance(item.get(key), str):
                item[key] = item[key] + val
            else:
                unparsed.append(f"{origin}: {st}")
            continue
        m = re.fullmatch(r"this\.setCategories\(\s*\"([^\"]*)\".*\);?", st)
        if m:
            item["Categories"] = m.group(1)
            item.pop("_weapon_types_set", None)
            continue
        m = re.fullmatch(r"this\.setWeaponType\((.+)\);?", st)
        if m:
            item["_weapon_types_set"] = re.findall(r"WeaponType\.(\w+)", m.group(1))
            continue
        m = re.fullmatch(r"this\.addWeaponType\((.+)\);?", st)
        if m:
            item.setdefault("_weapon_types_add", []).extend(re.findall(r"WeaponType\.(\w+)", m.group(1)))
            continue
        if re.fullmatch(r"this\.(\w+\.create|updateVariant|setVariant|assignRandom\w*)\(.*\);?", st) \
                or st.startswith("this.m.ImpactSound"):
            continue   # base-class create / cosmetics
        if st.startswith("this.randomizeValues("):
            item["named_randomized"] = True   # named item: stats rolled per instance (named_*.randomizeValues)
            continue
        if st.startswith(("this.", "::")) and not st.startswith(("this.m.Icon", "this.m.Sprite")):
            unparsed.append(f"{origin}: {st}")


def parse_skills(onequip_body):
    """Skills added in onEquip: [{script, mods}] (vanilla `this.new(...)` or Reforged `::Reforged.new(..., fn)`)."""
    out = []
    if not onequip_body:
        return out
    for m in re.finditer(r'(?:this\.new|::new|::Reforged\.new)\(\s*"scripts/skills/([\w/]+)"', onequip_body):
        script = m.group(1)
        # modifications inside an optional function(o) {...} right after
        rest = onequip_body[m.end():m.end() + 600]
        mods = {}
        fm = re.match(r"\s*,\s*function\s*\(\s*o\s*\)\s*\{", rest)
        if fm:
            body = block_after(rest, fm.end() - 1)
            for mm in re.finditer(r"o\.m\.(\w+)\s*([-+*]?=)\s*([^;]+);", body):
                mods[mm.group(1)] = [mm.group(2), parse_literal(mm.group(3))]
            if re.search(r"o\.setApplyAxeMastery\(\s*true", body):
                mods["ApplyAxeMastery"] = ["=", True]
        out.append({"script": script, "mods": mods})
    return out


def item_files(base):
    for sub in ("weapons", "armor", "helmets", "shields"):
        d = os.path.join(base, "items", sub)
        for dp, _, fs in os.walk(d):
            for f in fs:
                if f.endswith(".nut"):
                    p = os.path.join(dp, f)
                    yield os.path.relpath(p, os.path.join(base, "items")).replace("\\", "/")[:-4], p


def hook_files(root):
    """Maps item script path ('weapons/x') -> list of hook files under root (Reforged or NWM) that hook it."""
    res = {}
    for dp, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith(".nut"):
                continue
            p = os.path.join(dp, f)
            src = strip_comments(read(p))
            for m in re.finditer(r'\.hook(?:Tree)?\(\s*"scripts/items/([\w/]+)"', src):
                res.setdefault(m.group(1), []).append((p, m.start()))
    return res


def hook_section(src, pos):
    """The hook body starting at a .hook( call: up to the matching close of its function(q) {...}."""
    return block_after(src, pos)


def build_items():
    vanilla = dict(item_files(GAME))
    rf_hooks = hook_files(os.path.join(REFORGED, "hooks", "items"))
    rf_new = dict(item_files(REFORGED_SCRIPTS)) if os.path.isdir(os.path.join(REFORGED_SCRIPTS, "items")) else {}
    nwm_hooks = {}
    if os.path.isdir(NWM):
        nwm_hooks = hook_files(NWM)
    items = {}
    cache = {}

    def load(key, path, stack=()):
        if key in cache:
            return dict(cache[key][0]), list(cache[key][1])
        src = strip_comments(read(path))
        item, unparsed = {}, []
        pm = re.search(r'inherit\(\s*"scripts/items/([\w/]+)"', src)
        if pm and pm.group(1) not in ("weapons/weapon", "armor/armor", "helmets/helmet", "shields/shield", "item") \
                and pm.group(1) in vanilla and pm.group(1) not in stack:
            item, unparsed = load(pm.group(1), vanilla[pm.group(1)], stack + (key,))
            item["_parent"] = pm.group(1)
        body = function_body(src, "create")
        if body:
            apply_statements(item, body, unparsed, "vanilla")
        oe = function_body(src, "onEquip")
        if oe is not None:
            item["skills"] = parse_skills(oe)
        cache[key] = (dict(item), list(unparsed))
        return item, unparsed

    for key, path in list(vanilla.items()) + [(k, p) for k, p in rf_new.items() if k not in vanilla]:
        if key.split("/")[-1] in ("weapon", "armor", "helmet", "shield"):
            continue
        item, unparsed = load(key, path)
        item["_source"] = "reforged" if key not in vanilla else "vanilla"
        for origin, hooks in (("reforged", rf_hooks), ("nwm", nwm_hooks)):
            for hp, pos in hooks.get(key, []):
                src = strip_comments(read(hp))
                sec = hook_section(src, pos)
                cm = re.search(r"q\.create\s*=", sec)
                if cm:
                    body = block_after(sec, sec.index("function", cm.end()))
                    apply_statements(item, body, unparsed, origin)
                om = re.search(r"q\.onEquip\s*=", sec)
                if om:
                    oe = block_after(sec, sec.index("function", om.end()))
                    skills = parse_skills(oe)
                    if "__original" in oe:
                        item["skills"] = item.get("skills", []) + skills
                    else:
                        item["skills"] = skills
                item.setdefault("_hooks", []).append(os.path.relpath(hp, BB).replace("\\", "/"))
        finalize(key, item)
        if unparsed:
            item["unparsed"] = unparsed
        items[key] = item
    return items


def finalize(key, item):
    kind = key.split("/")[0]
    item["kind"] = {"weapons": "weapon", "armor": "armor", "helmets": "helmet", "shields": "shield"}[kind]
    flags = item.get("ItemType", {}).get("flags", []) if isinstance(item.get("ItemType"), dict) else []
    item["flags"] = flags
    if item["kind"] != "weapon":
        if item["kind"] == "shield":
            item.setdefault("ReachIgnore", 2)       # Reforged shield.nut default
        return
    cats = item.get("Categories", "")
    wt = item.pop("_weapon_types_set", None)
    if wt is None:
        wt = [t for t in WEAPON_TYPES if re.search(r"\b" + t + r"s?\b", cats)]   # MSU buildWeaponTypeFromCategories
    wt = wt + [t for t in item.pop("_weapon_types_add", []) if t not in wt]
    item["weapon_types"] = wt
    item["two_handed"] = "TwoHanded" in flags
    melee = "MeleeWeapon" in flags
    reach = item.get("Reach")
    if not isinstance(reach, int):                  # Reforged weapon.create: Reach = getDefaultReach()
        vals = [WEAPON_TYPE_DEFAULT_REACH[t] for t in wt if t in WEAPON_TYPE_DEFAULT_REACH]
        if vals:
            r = int(sum(vals) / len(vals) + 0.5)
        else:
            r = (5 if item["two_handed"] else 4) if melee else 0
        if melee:
            if r < 5 and item["two_handed"]:
                r = 5
            if item.get("IsAoE") or (item.get("RangeMax", 1) > 1 and r < 6):
                r += 1
        item["Reach"] = r
        item["_reach_default"] = True
    item["melee"] = melee


# ------------------------------------------------------------------ actors
def tokenize_squirrel_value(s, i):
    """Parses a squirrel literal (table/array/number/string/bool/expression) at s[i]; returns (value, new_i)."""
    n = len(s)
    while i < n and s[i] in " \t\r\n":
        i += 1
    if s[i] == "{":
        tbl = {}
        i += 1
        while True:
            while i < n and s[i] in " \t\r\n,":
                i += 1
            if s[i] == "}":
                return tbl, i + 1
            m = re.match(r"(\w+)\s*(=|<-)\s*", s[i:])
            if not m:   # function or something else: skip to matching brace
                depth = 1
                while depth:
                    i += 1
                    depth += {"{": 1, "}": -1}.get(s[i], 0)
                return tbl, i + 1
            i += m.end()
            val, i = tokenize_squirrel_value(s, i)
            tbl[m.group(1)] = val
    if s[i] == "[":
        arr = []
        i += 1
        while True:
            while i < n and s[i] in " \t\r\n,":
                i += 1
            if s[i] == "]":
                return arr, i + 1
            val, i = tokenize_squirrel_value(s, i)
            arr.append(val)
    if s[i] == '"':
        j = i + 1
        while s[j] != '"':
            j += 2 if s[j] == "\\" else 1
        return s[i + 1:j], j + 1
    # expression up to , } ] ) or newline at depth 0
    j, depth = i, 0
    while j < n:
        c = s[j]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                break
            depth -= 1
        elif c in ",\n" and depth == 0:
            break
        j += 1
    return parse_literal(s[i:j]), j


def split_args(s, i):
    """Parses call arguments starting after '(' at s[i]; returns list of values."""
    args = []
    n = len(s)
    while i < n:
        while s[i] in " \t\r\n,":
            i += 1
        if s[i] == ")":
            break
        if s.startswith("function", i):
            j = s.index("{", i)
            depth = 0
            for k in range(j, n):
                depth += {"{": 1, "}": -1}.get(s[k], 0)
                if depth == 0:
                    break
            args.append({"raw": "function"})
            i = k + 1
            continue
        v, i = tokenize_squirrel_value(s, i)
        args.append(v)
    return args


def build_actors():
    actors = {}
    cfg = os.path.join(GAME, "config")
    for f in sorted(os.listdir(cfg)):
        if not f.endswith(".nut"):
            continue
        src = strip_comments(read(os.path.join(cfg, f)))
        for m in re.finditer(r"gt\.Const\.Tactical\.Actor\.(\w+)\s*<-\s*", src):
            val, _ = tokenize_squirrel_value(src, m.end())
            if isinstance(val, dict):
                val["_source"] = f"vanilla config/{f}"
                actors[m.group(1)] = val
    hooks = os.path.join(REFORGED, "hooks", "config")
    for f in sorted(os.listdir(hooks)):
        if not f.endswith(".nut") or f.startswith("!"):
            continue
        src = strip_comments(read(os.path.join(hooks, f)))
        for m in re.finditer(r"::Reforged\.Entities\.(editEntity|addEntity|addActor|addTroopAndActor)\(", src):
            args = split_args(src, m.end())
            fn = m.group(1)
            key = args[0] if args else None
            actor = {"editEntity": 2, "addEntity": 6, "addActor": 1, "addTroopAndActor": 2}[fn]
            actor_def = args[actor] if len(args) > actor else None
            if not isinstance(key, str) or not isinstance(actor_def, dict):
                continue
            if fn == "editEntity" and key in actors:
                actors[key].update(actor_def)
                actors[key].setdefault("_reforged", []).append(f"hooks/config/{f}")
            else:
                actor_def["_source"] = f"reforged hooks/config/{f} ({fn})"
                actors[key] = actor_def
    return actors


def build_perk_groups():
    """Reforged perk groups (scripts/mods/mod_reforged/perk_groups/pg_*.nut): id -> tree of perk ids per tier."""
    out = {}
    d = os.path.join(REFORGED_SCRIPTS, "mods", "mod_reforged", "perk_groups")
    files = sorted(os.path.relpath(os.path.join(dp, f), d) for dp, _, fs in os.walk(d) for f in fs if f.endswith(".nut"))
    for f in files:
        src = strip_comments(read(os.path.join(d, f)))
        mid = re.search(r'this\.m\.ID\s*=\s*"([^"]+)"', src)
        mt = re.search(r"this\.m\.Tree\s*=\s*", src)
        if not mid or not mt:
            continue
        tree, _ = tokenize_squirrel_value(src, mt.end())
        out[mid.group(1)] = {"tree": tree, "file": f}
    return out


def main():
    if not os.path.isdir(GAME):
        sys.exit(f"Missing decompiled game scripts: {GAME}")
    items = build_items()
    actors = build_actors()
    pgs = build_perk_groups()
    with open(os.path.join(ROOT, "data", "perk_groups.json"), "w", encoding="utf-8") as f:
        json.dump(pgs, f, indent=1, sort_keys=True)
    print(f"perk groups: {len(pgs)}")
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "items.json"), "w", encoding="utf-8") as f:
        json.dump(items, f, indent=1, sort_keys=True)
    with open(os.path.join(ROOT, "data", "actors.json"), "w", encoding="utf-8") as f:
        json.dump(actors, f, indent=1, sort_keys=True)
    unp = sum(1 for v in items.values() if v.get("unparsed"))
    print(f"items: {len(items)} ({unp} with unparsed hook lines), actors: {len(actors)}")


if __name__ == "__main__":
    main()
