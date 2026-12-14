# Changelog

## 0.2.0

Added three more US English voices to `BUILDS` so `download()` can fetch them:
`en_US-hfc_female-medium`, `en_US-danny-low` and `en_US-ryan-low`. The default
build stays `en_US-lessac-medium`; the existing two voices are unchanged.

## 0.1.0

The `TTS_Piper_Model` service became the `scuti_tts_piper` library: no web server, tokens or
settings; just `Piper.load()` and `Piper.synthesize()` plus `download()` for the voice weights.
The service lives on at git tag `service-final`; this repo keeps only the library,
`pyproject.toml`, `README.md`, `AGENTS.md`, `CLAUDE.md`, `LICENSE` and `.gitignore`.
