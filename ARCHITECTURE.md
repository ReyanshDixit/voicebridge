# Architecture

## Data Flow

```text
Hotkey -> AudioCapture -> VoiceActivityDetector -> ASREngine
       -> LanguageIdentifier -> TranslationProvider -> Preview
       -> TextInjector -> Foreground Application
```

ContextProvider supplies foreground application context to the pipeline and injector.

## Pipeline States

`IDLE -> LISTENING -> TRANSCRIBING -> TRANSLATING -> PREVIEW -> INJECTING -> IDLE`

## Abstract Base Classes

- `AudioCapture`
- `VoiceActivityDetector`
- `ASREngine`
- `LanguageIdentifier`
- `TranslationProvider`
- `ContextProvider`
- `TextInjector`

## Concurrency Model

- pystray main thread owns the tray icon and platform UI loop.
- asyncio orchestrator thread owns pipeline state and event processing.
- sounddevice callback thread delivers audio frames without blocking.
