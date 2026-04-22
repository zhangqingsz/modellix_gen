import prompts as p
import settings as s


def test_add_history_prepends(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    p.add_history("t2i", "first")
    p.add_history("t2i", "second")
    assert p.get_history("t2i") == ["second", "first"]


def test_add_history_deduplicates(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    p.add_history("t2i", "prompt a")
    p.add_history("t2i", "prompt b")
    p.add_history("t2i", "prompt a")
    assert p.get_history("t2i") == ["prompt a", "prompt b"]


def test_add_history_caps_at_max(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    for i in range(25):
        p.add_history("t2i", f"prompt {i}", max_items=20)
    assert len(p.get_history("t2i")) == 20


def test_get_history_returns_empty_when_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    assert p.get_history("t2i") == []


def test_add_favorite_no_duplicate(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    p.add_favorite("t2i", "my prompt")
    p.add_favorite("t2i", "my prompt")
    assert p.get_favorites("t2i").count("my prompt") == 1


def test_remove_favorite(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    p.add_favorite("t2i", "my prompt")
    p.remove_favorite("t2i", "my prompt")
    assert "my prompt" not in p.get_favorites("t2i")


def test_get_templates_includes_builtins(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    names = [t["name"] for t in p.get_templates("t2i")]
    assert "Cinematic landscape" in names


def test_get_templates_builtin_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    builtins = [t for t in p.get_templates("t2i") if t["builtin"]]
    assert len(builtins) == 4


def test_add_and_get_user_template(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    p.add_template("t2i", "My Style", "beautiful painting of a sunset")
    user = [t for t in p.get_templates("t2i") if not t["builtin"]]
    assert len(user) == 1
    assert user[0]["name"] == "My Style"
    assert user[0]["text"] == "beautiful painting of a sunset"


def test_remove_template(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    p.add_template("t2i", "My Style", "some text")
    p.remove_template("t2i", "My Style")
    user = [t for t in p.get_templates("t2i") if not t["builtin"]]
    assert user == []


def test_history_is_per_tab(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    p.add_history("t2i", "image prompt")
    p.add_history("i2v", "video prompt")
    assert p.get_history("t2i") == ["image prompt"]
    assert p.get_history("i2v") == ["video prompt"]


def test_builtins_always_first_in_get_templates(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_SETTINGS_FILE", tmp_path / "settings.json")
    p.add_template("t2i", "User Template", "user text")
    templates = p.get_templates("t2i")
    assert templates[0]["builtin"] is True
    assert templates[-1]["builtin"] is False
