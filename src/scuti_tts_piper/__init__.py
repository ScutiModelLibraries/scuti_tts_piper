"""scuti_tts_piper — Piper text-to-speech as a library.

Load Piper voice weights from a folder and synthesize mono 16-bit WAV on the CPU.
No web server; other projects install it and call it.
"""

from .piper import BUILDS, DEFAULT_BUILD, Piper, download

__all__ = ["BUILDS", "DEFAULT_BUILD", "Piper", "download"]
__version__ = "0.1.0"
