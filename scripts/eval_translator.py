"""Live check of the translator against tests/translator_cases.json (needs az login and the env of the agent).

Usage: python scripts/eval_translator.py [--agent-endpoint URL]  (defaults to calling the model directly with the
agent instructions; env AZURE_AI_PROJECT_ENDPOINT and AZURE_AI_MODEL_DEPLOYMENT_NAME)
Each case is {"pair": ["fil","en"], "input": "...", "expect_lang": "en", "contains": ["optional", "words"]}.
The reply must not contain the input language's text, so the check is a language-script test plus keywords.
"""
import asyncio
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

HAN = re.compile(r"[\u4e00-\u9fff]")


def is_han(text: str) -> bool:
    return len(HAN.findall(text)) > len(text) / 4


async def main() -> int:
    from agents.translator.main import agent

    cases = json.loads((pathlib.Path(__file__).resolve().parents[1] / "tests" / "translator_cases.json").read_text(encoding="utf-8"))
    failed = 0
    for case in cases:
        a, b = case["pair"]
        prompt = f'<settings>{json.dumps({"language_a": a, "language_b": b})}</settings>\n{case["input"]}'
        out = (await agent.run(prompt)).text.strip()
        ok = bool(out)
        if case["expect_lang"] == "zh":
            ok = ok and is_han(out)
        elif case.get("source_is_zh"):
            ok = ok and not is_han(out)
        ok = ok and all(w.lower() in out.lower() for w in case.get("contains", []))
        ok = ok and "detect" not in out.lower() and "<lang>" not in out
        failed += not ok
        print(("PASS" if ok else "FAIL"), case["input"], "->", out)
    print(f"{len(cases) - failed}/{len(cases)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
