import queue
from typing import Any

from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

_sd: Any = None


def sounddevice_backend() -> Any:
    global _sd
    if _sd is None:
        import sounddevice as backend

        _sd = backend
    return _sd


class AudioCapture:
    def __init__(
        self,
        sample_rate: int = 16000,
        block_size: int = 512,
        device: int | None = None,
    ) -> None:
        self.sample_rate = sample_rate
        self.block_size = block_size
        self.device = device
        self._stream: Any = None
        self._queue: queue.Queue[bytes] = queue.Queue(maxsize=64)

    @property
    def active(self) -> bool:
        return self._stream is not None

    def drain(self) -> None:
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break

    def start(self) -> None:
        if self._stream is not None:
            return
        self.drain()
        backend = sounddevice_backend()
        self._stream = backend.InputStream(
            samplerate=self.sample_rate,
            blocksize=self.block_size,
            channels=1,
            dtype="int16",
            device=self.device,
            callback=self._callback,
        )
        self._stream.start()

    def stop(self) -> None:
        if self._stream is None:
            self.drain()
            return
        self._stream.stop()
        self._stream.close()
        self._stream = None
        self.drain()

    def read_frame(self, timeout: float = 0.5) -> bytes | None:
        if self._stream is None and self._queue.empty():
            return None
        try:
            return self._queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def _callback(self, indata, frames, time_info, status) -> None:
        if status:
            log.warning("portaudio_status", status=str(status))
        payload = bytes(indata)
        if not payload:
            return
        try:
            self._queue.put_nowait(payload)
        except queue.Full:
            log.warning("audio_queue_full", maxsize=self._queue.maxsize)

    def list_devices(self) -> list[dict]:
        result = []
        for idx, dev in enumerate(sounddevice_backend().query_devices()):
            if dev.get("max_input_channels", 0) > 0:
                result.append(
                    {
                        "index": idx,
                        "name": dev["name"],
                        "channels": dev["max_input_channels"],
                    }
                )
        return result
