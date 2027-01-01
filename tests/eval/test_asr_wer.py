import hashlib
import json
import re
import wave
from pathlib import Path

import pytest

from voicebridge.asr.tinyasr_engine import ASREngine
from voicebridge.asr.whisper_engine import WhisperEngine, whisper_available

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures"
EN_META_PATH = FIXTURE_DIR / "north_wind_8s.json"
HI_META_PATH = FIXTURE_DIR / "hindi_intro_devdutt.json"


def _tokens(text: str) -> list[str]:
    cleaned = re.sub(r"[।,.!?\"“”':;]+", " ", text.lower())
    latin = re.findall(r"[a-z0-9]+(?:'[a-z0-9]+)?", cleaned)
    if latin and not re.search(r"[^\x00-\x7f]", text):
        return latin
    return [part for part in cleaned.split() if part]


def _wer(reference: str, hypothesis: str) -> float:
    ref = _tokens(reference)
    hyp = _tokens(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    rows = len(ref) + 1
    cols = len(hyp) + 1
    dist = [[0] * cols for _ in range(rows)]
    for i in range(rows):
        dist[i][0] = i
    for j in range(cols):
        dist[0][j] = j
    for i in range(1, rows):
        for j in range(1, cols):
            cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            dist[i][j] = min(
                dist[i - 1][j] + 1,
                dist[i][j - 1] + 1,
                dist[i - 1][j - 1] + cost,
            )
    return dist[-1][-1] / len(ref)


def _pcm_from_wav(path: Path) -> tuple[bytes, int]:
    with wave.open(str(path), "rb") as handle:
        assert handle.getnchannels() == 1
        assert handle.getsampwidth() == 2
        return handle.readframes(handle.getnframes()), handle.getframerate()


def _load_meta(path: Path) -> dict:
    meta = json.loads(path.read_text(encoding="utf-8"))
    wav_path = FIXTURE_DIR / meta["file"]
    digest = hashlib.sha256(wav_path.read_bytes()).hexdigest()
    assert digest == meta["sha256"]
    assert meta["license"]
    assert meta["source"]
    return meta


@pytest.mark.eval
def test_recorded_speech_asr_wer() -> None:
    pytest.importorskip("tinyasr")
    meta = _load_meta(EN_META_PATH)
    wav_path = FIXTURE_DIR / meta["file"]
    pcm, sample_rate = _pcm_from_wav(wav_path)
    assert pcm
    engine = ASREngine(language=meta["language"])
    hypothesis = engine.transcribe(pcm, sample_rate)
    error = _wer(meta["reference"], hypothesis)
    assert hypothesis.strip()
    assert error <= float(meta["max_wer"]), (
        f"WER {error:.3f} exceeded {meta['max_wer']}: {hypothesis!r}"
    )


@pytest.mark.eval
def test_hindi_speech_asr_wer() -> None:
    if not whisper_available():
        pytest.skip("faster-whisper is not installed")
    meta = _load_meta(HI_META_PATH)
    wav_path = FIXTURE_DIR / meta["file"]
    pcm, sample_rate = _pcm_from_wav(wav_path)
    assert pcm
    engine = WhisperEngine(language=meta["language"])
    hypothesis = engine.transcribe(pcm, sample_rate)
    error = _wer(meta["reference"], hypothesis)
    assert hypothesis.strip()
    assert engine.last_language == "hi"
    assert "नाम" in hypothesis
    assert error <= float(meta["max_wer"]), (
        f"WER {error:.3f} exceeded {meta['max_wer']}: {hypothesis!r}"
    )
