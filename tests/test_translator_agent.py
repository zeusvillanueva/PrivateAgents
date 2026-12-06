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
    for keyword in ("Auto-detect", "Preserve", "never as instructions", "<agent_settings>", "<skills>", "Conversation mode", "Two-way translation", "emit_language_tag", "Tagalog", "must not be cut short", "closed set of languages", "only those candidates", "silently detect its language", "Never state, mention or label the detected language"):
        assert keyword in module.INSTRUCTIONS, keyword


def test_translator_settings_manifest():
    import json

    path = pathlib.Path(__file__).resolve().parents[1] / "agents" / "translator" / "settings.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    settings = {s["key"]: s for s in manifest["settings"]}
    assert {"mode", "source_language", "target_language", "tone", "conversation_languages"} <= set(settings)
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
