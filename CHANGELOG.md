# Changelog

## 0.1.0

The `TTS_Piper_Model` service became the `scuti_tts_piper` library: no web server, tokens or
settings; just `Piper.load()` and `Piper.synthesize()` plus `download()` for the voice weights.
The service lives on at git tag `service-final`; this repo keeps only the library,
`pyproject.toml`, `README.md`, `AGENTS.md`, `CLAUDE.md`, `LICENSE` and `.gitignore`.
