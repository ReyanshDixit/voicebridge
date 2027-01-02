import asyncio
import sys
from types import SimpleNamespace

import pytest

from voicebridge.audio.vad import VoiceActivityDetector
from voicebridge.core.events import Event, EventType
from voicebridge.core.orchestrator import Orchestrator, OrchestratorConfig
from voicebridge.core.pipeline import PipelineResult
from voicebridge.core.state_machine import State
from voicebridge.settings.schema import Settings
from voicebridge.ui import preview_window
from voicebridge.ui.live_preview import (
    LivePreview,
    format_live_preview,
    normalize_stage,
)

SPEECH = b"\x00\x40" * 512
SILENCE = b"\x00\x00" * 512


def test_live_preview_stage_labels_and_formatting() -> None:
    assert normalize_stage("") == "Listening"
    assert normalize_stage("detecting") == "Detecting"
    assert normalize_stage("Custom") == "Custom"
    assert format_live_preview("Listening", "") == "Listening..."
    assert format_live_preview("Translating", "नमस्ते") == "Translating: नमस्ते"

    preview = LivePreview(language="hi", stage="Transcribing")
    assert preview.stage == "Transcribing"
    preview.update("नमस्ते")
    assert preview.stage == "Transcribing"
    preview.set_stage("translating")
    assert preview.stage == "Translating"
    preview.set_stage("Detecting")
    assert preview.stage == "Detecting"


class FakeWidget:
    captured: list["FakeWidget"] = []

    def __init__(self, master=None, **kwargs):
        self.master = master
        self.kwargs = kwargs
        self.inserted = ""
        FakeWidget.captured.append(self)

    def pack(self, **_kwargs) -> None:
        return None

    def insert(self, _index, text) -> None:
        self.inserted += text

    def get(self, _start, _end) -> str:
        return self.inserted


class FakeRoot:
    def title(self, _value) -> None:
        return None

    def geometry(self, _value) -> None:
        return None

    def attributes(self, *_args) -> None:
        return None

    def mainloop(self) -> None:
        return None

    def destroy(self) -> None:
        return None


def test_preview_label_rendering_is_headless(monkeypatch) -> None:
    result = SimpleNamespace(
        source_text="नमस्ते",
        source_language="hi",
        translated_text="hello",
        target_language="en",
        translation_applied=True,
        language_fallback=False,
        timings={"asr": 0.12, "lid": 0.03, "translate": 0.2},
        language_confidence=0.875,
        language_reason="detected",
    )
    lines = preview_window.preview_detail_lines(result)
    assert any("Detected language: Hindi" in line for line in lines)
    assert any("88% confidence" in line for line in lines)
    timing = preview_window.timing_summary(result)
    assert "ASR (speech recognition): 120 ms" in timing
    assert "LID (language detection): 30 ms" in timing
    assert "Translate: 200 ms" in timing

    fallback = PipelineResult(
        source_text="hello",
        source_language="en",
        translated_text="hello",
        target_language="en",
        translation_applied=False,
        language_fallback=True,
    )
    assert "auto-detect fallback" in preview_window.language_summary(fallback)
    assert preview_window.timing_summary(fallback) == ""

    FakeWidget.captured = []
    ttk = SimpleNamespace(Frame=FakeWidget, Label=FakeWidget, Button=FakeWidget)
    tk_module = SimpleNamespace(Tk=FakeRoot, Text=FakeWidget, ttk=ttk)
    monkeypatch.setitem(sys.modules, "tkinter", tk_module)
    monkeypatch.setattr(preview_window, "apply_script_font", lambda *args, **kwargs: None)
    monkeypatch.setattr(preview_window, "_purge_legacy_preview_files", lambda: None)
    assert preview_window._run_preview(result) is None
    labels = [widget.kwargs.get("text", "") for widget in FakeWidget.captured]
    assert any("Detected language: Hindi" in text for text in labels)
    assert any("ASR" in text and "LID" in text and "Translate" in text for text in labels)


@pytest.mark.asyncio
async def test_orchestrator_stage_callbacks_update_live_preview(monkeypatch) -> None:
    settings = Settings(preview_enabled=True, auto_inject=False, target_language="en")
    monkeypatch.setattr("voicebridge.core.orchestrator.load_settings", lambda: settings)
    monkeypatch.setattr(
        "voicebridge.core.orchestrator.confirm_preview",
        lambda result: result.translated_text,
    )

    class FakeCapture:
        sample_rate = 16000
        block_size = 512
        active = False

        def __init__(self) -> None:
            self.frames = [SPEECH] * 4 + [SILENCE] * 40

        def start(self) -> None:
            self.active = True

        def stop(self) -> None:
            self.active = False

        def read_frame(self, timeout: float = 0.5):
            import time

            time.sleep(0.01)
            if self.frames:
                return self.frames.pop(0)
            return SILENCE if self.active else None

    class FakePipeline:
        def run(self, **kwargs):
            return PipelineResult("src", "hi", "hello", "en", True)

    class FakeInjector:
        def inject(self, text, context) -> None:
            return None

    class FakeContext:
        def current(self):
            return None

    instances = []

    class FakeLivePreview:
        def __init__(self, language="en", stage="Listening"):
            self.language = language
            self.stage = stage
            self.stages = []
            self.closed = False
            instances.append(self)

        def start(self) -> None:
            return None

        def update(self, text) -> None:
            return None

        def set_stage(self, stage: str) -> None:
            self.stage = stage
            self.stages.append(stage)

        def close(self) -> None:
            self.closed = True

    monkeypatch.setattr("voicebridge.ui.live_preview.LivePreview", FakeLivePreview)
    external: list[str] = []
    orchestrator = Orchestrator(
        capture=FakeCapture(),
        vad=VoiceActivityDetector(silence_seconds=0.1),
        pipeline=FakePipeline(),
        injector=FakeInjector(),
        context=FakeContext(),
        config=OrchestratorConfig(preview_enabled=True, auto_inject=False),
        on_stage=external.append,
    )
    history: list[State] = []
    orchestrator.state.on_change(lambda _prev, nxt: history.append(nxt))
    task = asyncio.create_task(orchestrator.start())
    await orchestrator.submit(Event(type=EventType.TRIGGER))
    await orchestrator.wait_until_idle(timeout=5)
    await orchestrator.stop()
    try:
        await asyncio.wait_for(task, timeout=1)
    except (TimeoutError, asyncio.CancelledError):
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert external[:3] == ["Listening", "Transcribing", "Translating"]
    assert instances and instances[0].stages == ["Transcribing", "Translating"]
    assert instances[0].closed is True
    assert State.TRANSLATING in history


def test_orchestrator_stage_callback_errors_are_ignored() -> None:
    orchestrator = Orchestrator(
        capture=SimpleNamespace(sample_rate=16000, block_size=512, start=lambda: None),
        vad=VoiceActivityDetector(),
        pipeline=SimpleNamespace(),
        injector=SimpleNamespace(inject=lambda *args: None),
        context=SimpleNamespace(current=lambda: None),
        on_stage=lambda _label: (_ for _ in ()).throw(RuntimeError("bad stage")),
    )
    orchestrator._notify_stage("Listening")
