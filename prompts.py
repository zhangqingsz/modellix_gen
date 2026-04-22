from settings import load_settings, save_settings

BUILTIN_TEMPLATES: dict[str, list[dict]] = {
    "t2i": [
        {"name": "Cinematic landscape", "text": "Cinematic landscape at golden hour, dramatic lighting"},
        {"name": "Watercolor portrait", "text": "Watercolor portrait, soft pastel colors"},
        {"name": "Cyberpunk city",      "text": "Neon city street at night, cyberpunk style"},
        {"name": "Aerial mountains",    "text": "Aerial mountain range, epic scale"},
    ],
    "i2v": [
        {"name": "Pan left",       "text": "Camera slowly pans left, revealing the scene"},
        {"name": "Subject smiles", "text": "Subject turns head and smiles"},
        {"name": "Gentle zoom",    "text": "Gentle zoom in, shallow depth of field"},
    ],
    "t2v": [
        {"name": "Fantasy battle",  "text": "Epic fantasy battle in a medieval castle, cinematic"},
        {"name": "City time-lapse", "text": "Time-lapse of a city waking up at dawn"},
        {"name": "Ocean waves",     "text": "Ocean waves crashing on rocks, slow motion"},
    ],
    "i2i": [
        {"name": "Oil painting",      "text": "Transform into oil painting style, rich textures"},
        {"name": "Anime style",       "text": "Convert to anime illustration, vibrant colors"},
        {"name": "Watercolor sketch", "text": "Make it look like a watercolor sketch, soft edges"},
    ],
}


def add_history(tab: str, text: str, max_items: int = 20) -> None:
    s = load_settings()
    items: list[str] = s.get("history", {}).get(tab, [])
    if text in items:
        items.remove(text)
    items.insert(0, text)
    save_settings({"history": {tab: items[:max_items]}})


def get_history(tab: str) -> list[str]:
    return load_settings().get("history", {}).get(tab, [])


def add_favorite(tab: str, text: str) -> None:
    items = get_favorites(tab)
    if text not in items:
        items.insert(0, text)
        save_settings({"favorites": {tab: items}})


def get_favorites(tab: str) -> list[str]:
    return load_settings().get("favorites", {}).get(tab, [])


def remove_favorite(tab: str, text: str) -> None:
    items = get_favorites(tab)
    if text in items:
        items.remove(text)
        save_settings({"favorites": {tab: items}})


def add_template(tab: str, name: str, text: str) -> None:
    items = load_settings().get("templates", {}).get(tab, [])
    items = [i for i in items if i["name"] != name]
    items.append({"name": name, "text": text})
    save_settings({"templates": {tab: items}})


def remove_template(tab: str, name: str) -> None:
    items = load_settings().get("templates", {}).get(tab, [])
    items = [i for i in items if i["name"] != name]
    save_settings({"templates": {tab: items}})


def get_templates(tab: str) -> list[dict]:
    builtin = [{"name": t["name"], "text": t["text"], "builtin": True}
               for t in BUILTIN_TEMPLATES.get(tab, [])]
    user = [{"name": t["name"], "text": t["text"], "builtin": False}
            for t in load_settings().get("templates", {}).get(tab, [])]
    return builtin + user
