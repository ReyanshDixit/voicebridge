import pytest

from voicebridge.translation.argos_provider import ArgosProvider


class FakePkg:
    def __init__(self, source: str, target: str) -> None:
        self.from_code = source
        self.to_code = target
        self.downloaded = False

    def download(self) -> str:
        self.downloaded = True
        return "/tmp/pkg"


class FakePackages:
    def __init__(self) -> None:
        self.available = [FakePkg("en", "hi")]
        self.installed: list[FakePkg] = []

    def get_installed_packages(self):
        return self.installed

    def get_available_packages(self):
        return self.available

    def install_from_path(self, path: str) -> None:
        self.installed.append(self.available[0])


def test_argos_download_requires_consent() -> None:
    provider = ArgosProvider(allow_download=False)
    provider._loaded = True
    provider._packages = FakePackages()
    provider._argos = type("T", (), {"translate": staticmethod(lambda *args: "ok")})()
    with pytest.raises(RuntimeError, match="download"):
        provider.translate("hello", "en", "hi")
    assert provider._packages.available[0].downloaded is False


def test_argos_download_runs_after_consent(monkeypatch) -> None:
    provider = ArgosProvider(allow_download=True)
    provider._loaded = True
    packages = FakePackages()
    provider._packages = packages
    provider._argos = type("T", (), {"translate": staticmethod(lambda *args: "namaste")})()
    monkeypatch.setattr(
        "voicebridge.translation.argos_provider.install_argosmodel",
        lambda path: packages.installed.append(packages.available[0]),
    )
    assert provider.translate("hello", "en", "hi") == "namaste"
    assert packages.available[0].downloaded is True
    assert packages.installed
