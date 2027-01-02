# Languages

VoiceBridge keeps source speech recognition, language identification, and translation as separate capabilities. A language can be available in one stage and missing in another.

## Speech recognition

| Backend | Languages | Notes |
| --- | --- | --- |
| TinyASR `en-es-it-pt` | English, Spanish, Italian, Portuguese | Default when the `whisper` extra is not installed. Hindi and Hinglish are not supported. |
| faster-whisper small | Whisper's multilingual set, including Hindi | Optional `whisper` extra. Model `Systran/faster-whisper-small` revision `536b0662742c02347bc0e980a01041f333bce120`. Files are hash-checked before load. |

Hinglish speech is handled by the Whisper backend as Hindi or English depending on the utterance. Mixed sentences can be detected as either language.

## Language identification

| Backend | Languages |
| --- | --- |
| TinyLID / TinyASR `en-es-it-pt` | English, Spanish, Italian, Portuguese |
| Whisper language ID | Same set as Whisper ASR, including Hindi |

When the source language is set to Auto-detect, VoiceBridge uses the active ASR backend's language ID. A fixed source language skips detection.

## Translation

Argos Translate is the offline translator. Direct packages are mostly to and from English. Other pairs pivot through English when both packages are installed. Package downloads stay off until you enable them in settings.

Output languages offered in settings:

Arabic, Azerbaijani, Bulgarian, Bengali, Catalan, Czech, Danish, German, Greek, English, Esperanto, Spanish, Estonian, Basque, Persian, Finnish, French, Irish, Galician, Hebrew, Hindi, Hungarian, Indonesian, Italian, Japanese, Korean, Kyrgyz, Lithuanian, Latvian, Malay, Norwegian Bokmål, Dutch, Portuguese (Brazil), Polish, Portuguese, Romanian, Russian, Slovak, Slovenian, Albanian, Swedish, Swahili, Thai, Tagalog, Turkish, Ukrainian, Urdu, Vietnamese, Chinese, Chinese (Traditional).

NLLB and the HTTPS API provider can cover additional pairs when those extras or endpoints are configured.

## Verified pairs

These paths were checked in this repository's automated tests or local eval runs:

- English recorded speech through TinyASR (`tests/fixtures/north_wind_8s.wav`)
- Hindi recorded speech through faster-whisper small (`tests/fixtures/hindi_intro_devdutt.wav`, CC-BY-SA-3.0)
- Pipeline translation wiring with stub translators
- Argos MiniSBD runtime configuration

Other Argos pairs are listed because the package index publishes them. They are not each verified here. Install the needed Argos packages before relying on a pair in production.

For the tested Intel macOS Python 3.12 configuration, the translation extra selects Argos 1.11.0 and CTranslate2 4.9.5, the wheel pair verified by the hosted Intel en-hi smoke test. Install with `pip install -e ".[asr,whisper,translate,macos]"` and then `voicebridge download-models`. Without Whisper, Hindi speech is unsupported; with Whisper, mixed-language recognition is not a guarantee of word-for-word Hinglish accuracy.
