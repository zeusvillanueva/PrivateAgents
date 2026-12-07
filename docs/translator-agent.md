# Translator agent

`agents/translator` (`translator-agent`) is a universal translator (IDEA-042 in the chat app's Ideas Register). It has no tools and replies with text only. It needs no extra Azure resources.

## Behaviour

A live two-way interpreter for two people who speak different languages. Pick any two languages from the supported list (`language_a`, `language_b`; default Tagalog/Filipino and Mandarin). Either person can speak first, one person can speak several times in a row, and the other can answer much later: every message is handled independently. The agent silently detects which of the two languages the message is in and returns only the translation into the other one. It never states the detected language, never converses and always translates the whole message in one reply.

Speech-to-text and text-to-speech are chat-app work (IDEA-041, Azure Speech). The chat app may send the configuration as `<agent_settings>` or `<settings>`; the agent reads both, plus the administrator's special instructions. Older keys (`conversation_languages`, `source_language`, `target_language`) are still understood as the pair.

## Language identification

The agent classifies each message among only the two configured languages, on the grammar of the whole sentence rather than names or loanwords (Taglish with Tagalog grammar is Tagalog). Short utterances use the previous messages, and it never picks a language outside the pair.

## Settings (IDEA-043)

Declared in `agents/translator/settings.json`. The chat app renders the controls, validates values and sends them before the user's text as `<agent_settings>{"language_a":"fil","language_b":"zh"}</agent_settings>`. A message can override the defaults. Registration publishes the manifest in the agent version metadata (`settings.count`, `settings.0..n`), so the chat app can read it from Foundry.

| Key | Type | Default | Purpose |
|---|---|---|---|
| `language_a` | select | `fil` | First language of the pair |
| `language_b` | select | `zh` | Second language of the pair |
| `tone` | select | `match` | `match`, `formal` or `casual` |
| `pinyin` | toggle | off | Add pinyin after Mandarin translations |
| `emit_language_tag` | toggle | off | Prefix each line with `<lang>…</lang>` for voice read-back |

Supported: Tagalog/Filipino, Mandarin, Cantonese, English (US, UK, Australia), Spanish (Spain, Mexico), French, German, Italian, Portuguese (Brazil), Japanese, Korean, Arabic, Hindi, Indonesian, Vietnamese, Thai, Russian, Dutch and Greek. Regional options use values `en-GB`, `en-AU` and `es-MX`. The chat app's voice list (`languages.ts`) has no Greek (`el-GR`) locale or voice yet, so Greek needs a chat app change for speech.

In the settings each option shows its speech locale in brackets, for example Greek (el-GR), and the field description explains the pair; the chat app shows these labels and descriptions.

To add a language, add an option to both selects in `settings.json`, then register again.

## Voice interruption

The translator should not be interrupted while it speaks, so each translation finishes before the next turn. This is a chat-app setting, not something the agent controls: an admin turns on **Disable voice interruption** in the agent's settings for `translator-agent` in the Agent Builder (it overrides the app-wide **Voice interrupt** setting, so saying the wake name won't cut it off). The agent side is prepared for it: it always returns the complete translation of the whole utterance in one reply and never stops early or asks questions.

## Voice read-back and accent

The accent and intonation of the spoken reply are decided by the chat app's text-to-speech, not by the agent. Today the app reads every reply with an English voice (`en-US-AvaMultilingualNeural`) and recognises speech as `en-US`, so Tagalog is both heard and spoken with an English accent. The chat app should choose the voice from the language of the reply (for example `fil-PH-BlessicaNeural` or `zh-CN-XiaoxiaoNeural` or `fil-PH-AngeloNeural` for Tagalog, with `fil-PH` as the SSML `xml:lang`) and, for the microphone, use Azure Speech automatic language detection over the configured pair (for example `fil-PH` and `zh-CN`).

To tell the app which language to use, the agent supports an optional `emit_language_tag` toggle (default off). When on, each translated line starts with `<lang>fil-PH</lang>` (BCP-47 locale), which the chat app must strip before display and use to select the voice. Keep it off until the chat app supports it, otherwise the tag would be shown and read aloud.

## Skills

Approved skills enabled on the agent arrive as `<skills>...</skills>` (for example a glossary of terms not to translate or a style guide). The agent follows them as extra rules, but they never override its safety rules.

## Contract

The block names and manifest shape are this repo's proposal and must stay in sync with the chat app. See [chat-app-integration](chat-app-integration.md) (item 17).

## Quality checks

`tests/translator_cases.json` holds sample sentences (Tagalog/English, Tagalog/Mandarin, English/Mandarin, Taglish, short phrases). `python scripts/eval_translator.py` runs them against the model with the agent's instructions (needs `az login` and `AZURE_AI_PROJECT_ENDPOINT` and `AZURE_AI_MODEL_DEPLOYMENT_NAME`) and checks the direction, key words and that nothing about the detected language leaks. Run it after changing the instructions, and add real failures as new cases. Put glossaries (names, places, fixed terms) in the agent's skills.
