# Translator agent

`agents/translator` (`translator-agent`) is a universal translator (IDEA-042 in the chat app's Ideas Register). It has no tools and replies with text only. It needs no extra Azure resources.

## Modes

- **Translate** (default): auto-detects the source language and translates to the target. Keeps Markdown, tables, code, URLs, names and placeholders; returns only the translation.
- **Conversation**: for two or more people talking, usually fed by live voice transcription. Each message is one utterance (optional `Speaker N:` label). The agent silently detects its language, then translates it into every other participant language. The reply is only the translated text, plain and speakable: it never states the detected language or labels the target. With several targets, one translation per line in the order of `conversation_languages`.

The agent only relays; it never answers the speakers. Speech-to-text and text-to-speech are chat-app work (IDEA-041, Azure Speech).

## Two-way translation (travel)

Built for trips such as a visit to the Philippines: configure two languages (for example English and Tagalog/Filipino) in the agent's settings or special instructions. Either person can speak first and can switch at any time. The agent decides the language of every message independently and translates it into the other language of the pair, with extra cues for Tagalog (`po`, `opo`, `ang`, `ng`, `mga`, Taglish). The chat app may send the configuration as `<agent_settings>` or `<settings>`; the agent reads both, plus the administrator's special instructions.

## Language identification

When the settings or the special instructions name a fixed set of languages (for example English and Tagalog), the agent classifies each input among only those languages, on the grammar of the whole sentence rather than on names or loanwords. It translates to the other language of a pair, or to all the others when there are three or more. Short utterances use the previous turn and speaker label to decide, and it never picks a language outside the set. It does not report the identification.

## Settings (IDEA-043)

Declared in `agents/translator/settings.json`. The chat app renders the controls, validates values and sends them before the user's text as `<agent_settings>{"mode":"conversation","target_language":"fr"}</agent_settings>`. A message can override the defaults. Registration publishes the manifest in the agent version metadata (`settings.count`, `settings.0..n`), so the chat app can read it from Foundry.

| Key | Type | Default | Purpose |
|---|---|---|---|
| `mode` | select | `translate` | `translate` or `conversation` |
| `source_language` | select | `auto` | Source language, or auto-detect |
| `target_language` | select | `en` | Target language |
| `tone` | select | `match` | `match`, `formal` or `casual` |
| `conversation_languages` | multiselect | `en` | Languages spoken in conversation mode |

## Voice interruption

The translator should not be interrupted while it speaks, so each translation finishes before the next turn. This is a chat-app setting, not something the agent controls: an admin turns on **Disable voice interruption** in the agent's settings for `translator-agent` in the Agent Builder (it overrides the app-wide **Voice interrupt** setting, so saying the wake name won't cut it off). The agent side is prepared for it: in conversation mode it always returns the complete translation of the whole utterance in one reply and never stops early or asks questions.

## Voice read-back and accent

The accent and intonation of the spoken reply are decided by the chat app's text-to-speech, not by the agent. Today the app reads every reply with an English voice (`en-US-AvaMultilingualNeural`) and recognises speech as `en-US`, so Tagalog is both heard and spoken with an English accent. The chat app should choose the voice from the language of the reply (for example `fil-PH-BlessicaNeural` or `fil-PH-AngeloNeural` for Tagalog, with `fil-PH` as the SSML `xml:lang`) and, for the microphone, use Azure Speech automatic language detection over the configured pair (`en-US` and `fil-PH`).

To tell the app which language to use, the agent supports an optional `emit_language_tag` toggle (default off). When on, each translated line starts with `<lang>fil-PH</lang>` (BCP-47 locale), which the chat app must strip before display and use to select the voice. Keep it off until the chat app supports it, otherwise the tag would be shown and read aloud.

## Skills

Approved skills enabled on the agent arrive as `<skills>...</skills>` (for example a glossary of terms not to translate or a style guide). The agent follows them as extra rules, but they never override its safety rules.

## Contract

The block names and manifest shape are this repo's proposal and must stay in sync with the chat app. See [chat-app-integration](chat-app-integration.md) (item 17).
