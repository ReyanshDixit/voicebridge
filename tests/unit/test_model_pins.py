from pathlib import Path

import pytest

from voicebridge.asr.tinyasr_engine import ASRError, verify_download_dir


def test_empty_model_dir_is_incomplete(tmp_path: Path) -> None:
    with pytest.raises(ASRError, match="incomplete"):
        verify_download_dir(tmp_path)


def test_nonempty_model_dir_passes_without_hash(tmp_path: Path) -> None:
    (tmp_path / "model.bin").write_bytes(b"abc")
    verify_download_dir(tmp_path)
