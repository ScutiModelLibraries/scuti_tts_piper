"""Piper text-to-speech: load local voice weights and synthesize WAV on the CPU."""

from __future__ import annotations

import asyncio
import io
import os
import re
import wave
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx

BUILDS = (
    "en_US-lessac-medium",
    "en_US-amy-low",
    "en_US-hfc_female-medium",
    "en_US-danny-low",
    "en_US-ryan-low",
)
DEFAULT_BUILD = "en_US-lessac-medium"

VOICE_PATTERN = re.compile(r"([a-z]{2,3})_([A-Z]{2})-([a-z0-9_]+)-(x_low|low|medium|high)")

_REPO = "rhasspy/piper-voices"


def _voice_path(build: str) -> str:
    """`en_US-lessac-medium` -> `en/en_US/lessac/medium/en_US-lessac-medium`."""
    match = VOICE_PATTERN.fullmatch(build)
    if match is None:
        raise ValueError("Invalid Piper voice name; expected a name such as en_US-lessac-medium")
    language, country, speaker, quality = match.groups()
    return f"{language}/{language}_{country}/{speaker}/{quality}/{build}"


async def download(
    folder: str | os.PathLike,
    build: str = DEFAULT_BUILD,
    *,
    client: httpx.AsyncClient | None = None,
) -> Path:
    """Download `<build>.onnx` and `<build>.onnx.json` from the Hugging Face Hub.

    Files are kept at the same relative path under `folder` as in the
    `rhasspy/piper-voices` repository. `build` must be one of `BUILDS`.
    Returns `Path(folder)`.
    """
    if build not in BUILDS:
        raise ValueError(f"build must be one of {BUILDS!r}")
    root = Path(folder)
    owned = client is None
    if owned:
        client = httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=30.0))
    try:
        for suffix in (".onnx", ".onnx.json"):
            name = f"{build}{suffix}"
            rel = f"{_voice_path(build)}{suffix}"
            target = root / rel
            if await asyncio.to_thread(target.is_file):
                continue

            await asyncio.to_thread(target.parent.mkdir, parents=True, exist_ok=True)
            # Each download owns its partial file. An interrupted or concurrent
            # download cannot append bytes to another attempt's weights.
            part: Path | None = None
            try:
                async with client.stream(
                    "GET", f"https://huggingface.co/{_REPO}/resolve/main/{rel}",
                    follow_redirects=True,
                ) as response:
                    response.raise_for_status()
                    # Allocate the name before the next cancellable wait.
                    part = target.with_name(f"{target.name}.{uuid4().hex}.part")

                    def _write(chunk: bytes) -> None:
                        with part.open("ab") as handle:
                            handle.write(chunk)

                    async for chunk in response.aiter_bytes():
                        await _finish_thread(_write, chunk)
                await _finish_thread(os.replace, part, target)
            except (httpx.HTTPError, OSError) as exc:
                raise RuntimeError(f"failed to download {name}") from exc
            finally:
                if part is not None:
                    await asyncio.to_thread(part.unlink, missing_ok=True)
    finally:
        if owned:
            await client.aclose()
    return root


async def _finish_thread(fn, *args):
    """On cancellation, let the current file write or inference exit first."""
    task = asyncio.create_task(asyncio.to_thread(fn, *args))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.gather(task, return_exceptions=True)
        raise


class Piper:
    """One loaded Piper voice; synthesizes mono 16-bit WAV audio on the CPU.

    Calls on an instance run one at a time, guarded by one asyncio lock.
    """

    def __init__(self, folder: str | os.PathLike, build: str, voice: Any) -> None:
        self._folder = Path(folder)
        self._build = build
        self._voice = voice
        self._lock = asyncio.Lock()

    @classmethod
    async def load(
        cls, folder: str | os.PathLike, build: str = DEFAULT_BUILD
    ) -> "Piper":
        """Load a voice whose files are already in `folder`.

        Accepts any voice name matching the Piper voice pattern; raises
        `FileNotFoundError` when its weights are not in `folder`.
        """
        model_path = Path(folder) / f"{_voice_path(build)}.onnx"
        config_path = model_path.with_suffix(".onnx.json")
        if not await asyncio.to_thread(lambda: model_path.is_file() and config_path.is_file()):
            raise FileNotFoundError("Piper voice weights are missing")
        from piper import PiperVoice

        try:
            voice = await asyncio.to_thread(
                PiperVoice.load, model_path, config_path=config_path, use_cuda=False
            )
        except Exception as exc:
            raise RuntimeError("piper failed to load the voice") from exc
        return cls(folder, build, voice)

    @property
    def voices(self) -> tuple[str, ...]:
        """The voices this instance can synthesize: the one build it loaded."""
        return (self._build,)

    async def synthesize(
        self, text: str, *, voice: str | None = None, speed: float = 1.0
    ) -> bytes:
        """Synthesize `text` to mono 16-bit WAV bytes.

        `voice` is `None`, `"default"` or the loaded build name. `text` must be
        1 to 5000 non-blank characters; `speed` must be 0.5 to 2 (booleans refused).
        """
        name = self._build if voice is None or voice == "default" else voice
        if name != self._build:
            raise ValueError(
                f"voice must be None, 'default' or {self._build!r}"
            )
        if not isinstance(text, str) or len(text) > 5000 or not text.strip():
            raise ValueError("text must be a non-blank string with 1 to 5000 characters")
        if (
            isinstance(speed, bool)
            or not isinstance(speed, (int, float))
            or not 0.5 <= float(speed) <= 2
        ):
            raise ValueError("speed must be a number between 0.5 and 2")

        async with self._lock:
            try:
                audio = await _finish_thread(self._synthesize, text, float(speed))
            except ValueError:
                raise
            except Exception as exc:
                raise RuntimeError("piper could not synthesize speech") from exc
        if len(audio) == 0:
            raise ValueError("no speech could be made from that text")
        return audio

    def _synthesize(self, text: str, speed: float) -> bytes:
        from piper import SynthesisConfig

        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(self._voice.config.sample_rate)
            self._voice.synthesize_wav(
                text,
                wav,
                syn_config=SynthesisConfig(length_scale=1 / speed),
                set_wav_format=False,
            )
            if wav.getnframes() == 0:
                raise ValueError("no speech could be made from that text")
        return buffer.getvalue()
