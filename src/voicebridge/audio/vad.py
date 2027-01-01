import numpy as np


class VoiceActivityDetector:
    def __init__(
        self,
        sample_rate: int = 16000,
        energy_threshold: float = 0.01,
        silence_seconds: float = 0.65,
    ) -> None:
        self.sample_rate = sample_rate
        self.energy_threshold = energy_threshold
        self.silence_seconds = silence_seconds

    def is_speech(self, frame: bytes) -> bool:
        if not frame:
            return False
        usable = frame if len(frame) % 2 == 0 else frame[:-1]
        if not usable:
            return False
        samples = np.frombuffer(usable, dtype=np.int16).astype(np.float32) / 32768.0
        if samples.size == 0:
            return False
        energy = float(np.sqrt(np.mean(samples**2)))
        return energy >= self.energy_threshold

    def frame_duration(self, block_size: int) -> float:
        return block_size / self.sample_rate
