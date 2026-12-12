import asyncio
import sys
import types

import httpx
import pytest


def _handler(request):
    if request.url.host != "cdn.test":
        return httpx.Response(302, headers={"location": "https://cdn.test" + request.url.path})
    return httpx.Response(200, content=b"weights")


@pytest.fixture
def hub(monkeypatch):
    """Every AsyncClient, the library's own or the caller's, talks to the fake hub."""
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient",
                        lambda *a, **kw: real(*a, transport=httpx.MockTransport(_handler), **kw))


def check_download(download, build, expected, folder):
    async def go():
        await download(folder / "own", build)
        async with httpx.AsyncClient() as client:
            await download(folder / "passed", build, client=client)

    asyncio.run(go())
    for root in ("own", "passed"):
        for name in expected:
            assert (folder / root / name).read_bytes() == b"weights"
    assert not list(folder.rglob("*.part"))
    with pytest.raises(ValueError):
        asyncio.run(download(folder, "../nope"))


from scuti_tts_piper import Piper, download


def test_download(hub, tmp_path):
    base = "en/en_US/lessac/medium/en_US-lessac-medium"
    check_download(download, "en_US-lessac-medium", [base + ".onnx", base + ".onnx.json"], tmp_path)


def test_synthesize_and_limits(monkeypatch, hub, tmp_path):
    class Voice:
        config = types.SimpleNamespace(sample_rate=16000)

        @classmethod
        def load(cls, *a, **kw):
            return cls()

        def synthesize_wav(self, text, wav, **kw):
            if text == "boom":
                raise KeyError("engine")
            if text != "silent":
                wav.writeframes(b"\x01\x00" * 10)

    monkeypatch.setitem(sys.modules, "piper", types.SimpleNamespace(
        PiperVoice=Voice, SynthesisConfig=lambda **kw: None))

    async def go():
        with pytest.raises(FileNotFoundError):
            await Piper.load(tmp_path)
        await download(tmp_path)
        voice = await Piper.load(tmp_path)
        assert (await voice.synthesize("hello", voice="default"))[:4] == b"RIFF"
        for kwargs in ({"text": " "}, {"text": "a", "speed": 3}, {"text": "a", "speed": True},
                       {"text": "a", "voice": "other"}, {"text": "silent"}):
            with pytest.raises(ValueError):
                await voice.synthesize(kwargs.pop("text"), **kwargs)
        with pytest.raises(RuntimeError):
            await voice.synthesize("boom")

    asyncio.run(go())
