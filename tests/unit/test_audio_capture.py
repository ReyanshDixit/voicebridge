from types import SimpleNamespace

from voicebridge.audio.capture import AudioCapture


class DummyStream:
    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs
        self.started = False
        self.closed = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.started = False

    def close(self) -> None:
        self.closed = True


def _install_backend(monkeypatch) -> None:
    monkeypatch.setattr(
        "voicebridge.audio.capture.sounddevice_backend",
        lambda: SimpleNamespace(InputStream=DummyStream, query_devices=lambda: []),
    )


def test_start_drains_stale_frames(monkeypatch) -> None:
    _install_backend(monkeypatch)
    capture = AudioCapture()
    capture._queue.put_nowait(b"stale")
    capture.start()
    assert capture._queue.empty()
    assert capture.active is True
    capture.stop()
    assert capture.active is False


def test_callback_keeps_frame_when_portaudio_status_set(monkeypatch) -> None:
    _install_backend(monkeypatch)
    capture = AudioCapture()
    capture.start()
    capture._callback(b"\x01\x00" * 4, 4, None, "input overflow")
    frame = capture.read_frame(timeout=0.1)
    assert frame == b"\x01\x00" * 4
    capture.stop()


def test_read_frame_timeout_does_not_look_like_stop_while_active(monkeypatch) -> None:
    _install_backend(monkeypatch)
    capture = AudioCapture()
    capture.start()
    assert capture.read_frame(timeout=0.01) is None
    assert capture.active is True
    capture.stop()
    assert capture.read_frame(timeout=0.01) is None
    assert capture.active is False
