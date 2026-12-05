import json
import pathlib

# Foundry metadata allows 16 keys with values up to 512 chars, so the manifest is split into chunks.
CHUNK = 500
MAX_CHUNKS = 15


def settings_metadata(name: str) -> dict[str, str]:
    """Publish agents/<name>/settings.json as metadata `settings.0..n` (compact JSON, concatenate in order)."""
    path = pathlib.Path(__file__).resolve().parents[1] / "agents" / name / "settings.json"
    if not path.exists():
        return {}
    text = json.dumps(json.loads(path.read_text(encoding="utf-8")), separators=(",", ":"), ensure_ascii=False)
    chunks = [text[i : i + CHUNK] for i in range(0, len(text), CHUNK)]
    if len(chunks) > MAX_CHUNKS:
        raise ValueError(f"{name} settings manifest is too large for Foundry metadata ({len(text)} chars)")
    return {"settings.count": str(len(chunks)), **{f"settings.{i}": c for i, c in enumerate(chunks)}}
