# scuti_tts_piper

Piper text-to-speech as a library: load Piper voice weights from a folder and synthesize mono
16-bit WAV audio on the CPU. No web server, no tokens, no settings — other projects install it
and call it. Weights are never downloaded at runtime; call `download()` once to fetch them from
Hugging Face (`rhasspy/piper-voices`).

## Install

```bash
uv add "scuti-tts-piper @ git+https://github.com/ScutiModelLibraries/scuti_tts_piper.git"
```

## Example

```python
import asyncio

from scuti_tts_piper import DEFAULT_BUILD, download, Piper

async def main() -> None:
    await download("voices", DEFAULT_BUILD)
    piper = await Piper.load("voices", DEFAULT_BUILD)
    wav = await piper.synthesize("Hello, world.", speed=1.0)
    print(len(wav), "bytes of mono 16-bit WAV audio")

asyncio.run(main())
```

## Interface

`BUILDS = ("en_US-lessac-medium", "en_US-amy-low", "en_US-hfc_female-medium", "en_US-danny-low",
"en_US-ryan-low")` and `DEFAULT_BUILD = "en_US-lessac-medium"`.

```python
await download(folder, build=DEFAULT_BUILD, *, client=None)
```
Fetch `<build>.onnx` and `<build>.onnx.json` from
https://huggingface.co/rhasspy/piper-voices/resolve/main/ into `folder`, keeping the same
relative path as in the repository. Files already present are skipped; each is streamed to a
`.part` file and moved into place on success. `build` must be one of `BUILDS` (else
`ValueError`). Returns `Path(folder)`.

```python
piper = await Piper.load(folder, build=DEFAULT_BUILD)
piper.voices  # -> (build,)
wav = await piper.synthesize(text, *, voice=None, speed=1.0)
```
`load()` accepts any voice name matching `en_XX-<speaker>-<quality>` whose files are already in
`folder` (raises `FileNotFoundError` otherwise). `synthesize()` returns mono 16-bit WAV bytes:
`voice` is `None`, `"default"` or the loaded build name (else `ValueError`); `text` must be
1 to 5000 non-blank characters; `speed` is 0.5 to 2 with booleans refused (else `ValueError`);
no audio produced raises `ValueError`. Calls on one instance run one at a time.
