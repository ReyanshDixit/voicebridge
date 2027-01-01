import time
import wave
from pathlib import Path

from voicebridge.asr.language_id import LanguageIdentifier
from voicebridge.asr.tinyasr_engine import ASREngine
from voicebridge.core.pipeline import Pipeline
from voicebridge.translation.argos_provider import ArgosProvider


def _pcm(path: Path) -> tuple[bytes, int]:
    with wave.open(str(path), "rb") as handle:
        return handle.readframes(handle.getnframes()), handle.getframerate()


def main() -> None:
    fixture = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "north_wind_8s.wav"
    pcm, sample_rate = _pcm(fixture)
    asr = ASREngine(language="en")
    lid = LanguageIdentifier()
    translator = ArgosProvider(allow_download=False)
    pipeline = Pipeline(asr=asr, lid=lid, translator=translator)

    started = time.perf_counter()
    pipeline.warmup()
    warmup_s = time.perf_counter() - started

    started = time.perf_counter()
    auto = pipeline.run(pcm=pcm, sample_rate=sample_rate, target_language="hi")
    auto_s = time.perf_counter() - started

    started = time.perf_counter()
    fixed = pipeline.run(
        pcm=pcm,
        sample_rate=sample_rate,
        target_language="hi",
        source_language_override="en",
    )
    fixed_s = time.perf_counter() - started

    print(f"warmup_s={warmup_s:.3f}")
    print(f"auto_total_s={auto_s:.3f} timings={auto.timings}")
    print(f"fixed_total_s={fixed_s:.3f} timings={fixed.timings}")
    print(f"auto_text={auto.translated_text}")
    print(f"fixed_text={fixed.translated_text}")


if __name__ == "__main__":
    main()
