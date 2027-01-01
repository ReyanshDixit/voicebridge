from setuptools import setup

APP = ["../../src/voicebridge/__main__.py"]
OPTIONS = {
    "argv_emulation": False,
    "plist": "Info.plist",
    "packages": ["voicebridge"],
    "includes": [
        "AppKit",
        "Foundation",
        "Quartz",
        "ApplicationServices",
        "AVFoundation",
    ],
    "excludes": ["tkinter", "Tkinter", "_tkinter"],
}

setup(
    app=APP,
    name="VoiceBridge",
    options={"py2app": OPTIONS},
    setup_requires=["py2app"],
)
