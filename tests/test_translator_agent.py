import importlib.util
import pathlib


def test_translator_agent(monkeypatch):
    monkeypatch.setenv("AZURE_AI_PROJECT_ENDPOINT", "https://example.test")
    monkeypatch.setenv("AZURE_AI_MODEL_DEPLOYMENT_NAME", "test")
    path = pathlib.Path(__file__).resolve().parents[1] / "agents" / "translator" / "main.py"
    spec = importlib.util.spec_from_file_location("translator_main", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.agent.name == "translator-agent"
    for keyword in ("language_a", "language_b", "Either person can speak first", "<agent_settings>", "<skills>", "emit_language_tag", "pinyin", "Tagalog", "Mandarin", "between only the two languages", "never say which language\n  was detected"):
        assert keyword in module.INSTRUCTIONS, keyword


def test_translator_settings_manifest():
    import json

    path = pathlib.Path(__file__).resolve().parents[1] / "agents" / "translator" / "settings.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    settings = {s["key"]: s for s in manifest["settings"]}
    assert {"language_a", "language_b", "tone", "emit_language_tag", "pinyin"} <= set(settings)
    for s in settings.values():
        assert s["type"] in ("select", "multiselect", "toggle")
        if s["type"] == "toggle":
            assert isinstance(s["default"], bool)
            continue
        values = {o["value"] for o in s["options"]}
        defaults = s["default"] if isinstance(s["default"], list) else [s["default"]]
        assert set(defaults) <= values


def test_settings_published_as_metadata():
    import json

    from shared.agent_settings import settings_metadata

    root = pathlib.Path(__file__).resolve().parents[1]

    meta = settings_metadata("translator")
    count = int(meta["settings.count"])
    assert all(len(v) <= 512 for v in meta.values()) and len(meta) <= 16
    manifest = json.loads("".join(meta[f"settings.{i}"] for i in range(count)))
    assert manifest == json.loads((root / "agents" / "translator" / "settings.json").read_text(encoding="utf-8"))
    assert settings_metadata("markdown") == {}
