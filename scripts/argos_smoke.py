import sys

from voicebridge.translation.argos_provider import ArgosProvider, configure_argos_runtime


def main() -> None:
    configure_argos_runtime()
    provider = ArgosProvider(allow_download=True)
    hindi = provider.translate("hello", "en", "hi")
    english = provider.translate("नमस्कार मेरा नाम देवदत्त पटनायक है", "hi", "en")
    print(f"en_hi={hindi}")
    print(f"hi_en={english}")
    print(f"numpy={__import__('numpy').__version__}")
    print(f"torch_imported={'torch' in sys.modules}")
    stanza_mod = sys.modules.get("stanza")
    stanza_loaded = stanza_mod is not None and getattr(stanza_mod, "__file__", None) is not None
    print(f"stanza_imported={stanza_loaded}")
    if not hindi.strip() or hindi.strip() == "hello":
        raise SystemExit("en->hi translation failed")
    if "my name is" not in english.lower():
        raise SystemExit(f"hi->en translation failed: {english}")
    if "torch" in sys.modules:
        raise SystemExit("translation path imported torch")
    try:
        import numpy as np

        np.zeros(1)
        import ctranslate2

        ctranslate2.get_cuda_device_count()
    except Exception as exc:
        message = str(exc)
        if "_ARRAY_API not found" in message:
            raise SystemExit(message) from exc
        raise
    print("argos_smoke_ok")


if __name__ == "__main__":
    main()
