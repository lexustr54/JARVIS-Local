# JARVIS Local

**A local-first, voice-enabled AI desktop assistant for Windows.**

[![Version](https://img.shields.io/badge/version-3.0.2-40c9dc)](#release-status)
[![Platform](https://img.shields.io/badge/platform-Windows-536d9b)](#getting-started)
[![Python](https://img.shields.io/badge/Python-3.12%20%2F%203.13-3776AB)](#getting-started)
[![Language](https://img.shields.io/badge/UI-Türkçe-324e69)](README.tr.md)

[**Türkçe dokümantasyon**](README.tr.md) · [Getting started](#getting-started) · [Features](#features) · [Safety & privacy](#safety--privacy)

JARVIS Local is a personal desktop assistant designed to listen, understand, respond, and perform computer tasks without relying on a cloud AI service. Its local AI backend is Ollama, with Qwen as the default model family, Faster Whisper for speech recognition, and Piper for speech synthesis. Optional Gemini and OpenAI-compatible APIs extend the experience when internet access is available.

The project includes a Turkish desktop interface, a state-responsive animated holographic core, an always-on-top click-through HUD, and a visible activity feed for agent actions. It is intended as an experimental personal assistant and a foundation for learning about local AI agents.

## Features

| Capability | What it does |
| --- | --- |
| Local AI | Uses an installed Ollama model, defaulting to the development configuration `qwen3.5:4b-64k`. |
| Hands-free voice | Displays provisional Whisper transcripts and submits an utterance automatically after a configurable silence interval. |
| Offline speech | Speaks with a local Turkish Piper voice, with adjustable playback speed. |
| Animated desktop HUD | A floating, click-through display changes appearance with listening, thinking, speaking and approval states. |
| Screen understanding | Captures a foreground window or monitor on demand for a vision-capable model; displays accessibility labels when available. |
| Computer use | Requests mouse, keyboard and scrolling actions using fresh screen observations. |
| Agent tools | Scoped file operations, document search, application launching and approval-gated PowerShell commands. |
| Optional cloud models | Gemini Hydrogen/Helium presets, model discovery, OpenAI-compatible endpoints and heuristic routing. Availability depends on the provider account. |
| Local workspace | SQLite conversation history, memory and reminders; basic lexical retrieval; opt-in MCP stdio tools. |
| System telemetry | CPU, RAM, and NVIDIA GPU/VRAM usage and temperature where supported. |

## Getting started

### Requirements

- Windows 10 or 11, 64-bit
- Python **3.12 or 3.13**, 64-bit
- Microsoft Edge WebView2 Runtime
- [Ollama](https://ollama.com/) with a local model installed
- A microphone and audio output device for voice interaction
- Internet for the initial dependency and speech-model downloads; not for ordinary local inference after setup

The original development target was a 12th-generation Intel Core i5, NVIDIA RTX 4060 Ti 8 GB and 32 GB RAM. Performance depends on the model, context size, GPU offloading and voice workload. A 64K-capable model does not require using a 64K active context: JARVIS defaults to 8,192 tokens to reduce memory pressure.

### Install and run

1. Download the repository source using **Code → Download ZIP**, or clone it with Git after a repository URL is available.
2. Extract or open the project folder.
3. Install Ollama and a compatible local model. Use `ollama list` to see installed model tags. If the configured development tag is unavailable on your system, select your installed compatible model in **Ayarlar** (Settings). Screen analysis requires a vision-capable model.
4. Double-click `KURULUM.bat`. The script creates a Python virtual environment, installs dependencies, downloads missing Whisper/Piper model assets and runs the automated tests. It does not download or overwrite your Ollama model.
5. Launch subsequent sessions with `CALISTIR.bat`.

Ollama uses its usual local API at `127.0.0.1:11434`. The desktop app uses PyWebView's native JavaScript bridge rather than a separate public web server.

For an existing JARVIS installation, close the app and copy the source files into the existing folder without deleting your `data/`, `models/`, `workspace/` or `.venv/` directories. Run `GUNCELLE.bat` if dependencies need installation or updating.

### Quick start

| Action | Example |
| --- | --- |
| Ask a local question | “Merhaba JARVIS, bugün ne yapabiliriz?” |
| Inspect the screen | “Ekranımda ne görüyorsun?” |
| Use the scoped workspace | “Çalışma klasöründeki metin dosyalarını listele.” |
| Check system status | “Bilgisayarımın durumunu kontrol et.” |
| Optional wake phrase | “Hey JARVIS” |
| Hide the floating HUD | `Ctrl + Right Click` |
| Emergency stop | `Ctrl + Alt + Esc` |
| Optional voice interruption | “JARVIS dur” (headphones recommended) |

## Safety & privacy

JARVIS operates with the privileges of the current Windows user. It does not automatically elevate privileges or bypass protected Windows surfaces.

The approval profiles are **Always ask**, **Critical actions only**, and **Automatic routines**. Even in the least restrictive profile, arbitrary agent PowerShell commands, destructive file operations, unknown click targets, MCP calls and external data transfers require approval. Screen coordinates and foreground-window identity are checked before physical actions. Approval policies and heuristics are not a security sandbox; always review risky actions, especially on sensitive applications.

- Local chat uses Ollama. Gemini or a custom API is optional and requires network access.
- External messages need explicit consent by default. **Send and don't ask again** remembers permission for normal typed and voice chat to the exact API endpoint and model, including across restarts. Reset it in Settings. Local screenshots or tool results still require separate consent.
- API keys are kept in session memory instead of being saved in application settings.
- Raw audio and screen captures are not intentionally written to the chat database. Text transcripts and model answers may be stored.
- The `data/`, `models/` and `workspace/` directories, local environments and common credential files are excluded by `.gitignore`.
- Start with low-risk applications such as Notepad. Do not rely on the assistant to execute unattended high-impact operations.
- Stopping a task does not undo actions already performed.

## Architecture

```mermaid
flowchart TD
    UI["Desktop UI / floating HUD"] --> API["Python application coordinator"]
    Mic["Microphone"] --> Whisper["Faster Whisper / VAD"] --> API
    API --> Router["Model router"]
    Router --> Local["Ollama / Qwen"]
    Router --> Remote["Optional external API (consent)"]
    API --> Approval["Approval and validation"]
    Approval --> Tools["Workspace / PowerShell / Computer Use / MCP"]
    Tools --> API
    API --> DB["Local SQLite"]
    API --> Piper["Piper TTS"]
```

| Path | Purpose |
| --- | --- |
| `app.py` | Desktop coordination, agent loop, routing, consent, and native bridge |
| `core.py` | Local storage, model requests and scoped tools |
| `providers.py` | Gemini / OpenAI-compatible transport and routing |
| `approvals.py` | Three approval profiles |
| `vision.py` | On-demand screenshots, UI automation and computer input |
| `voice.py`, `overlay.py` | Speech processing and native animated HUD |
| `desktop.py`, `extras.py`, `mcp_bridge.py` | Terminal, browser actions, retrieval, telemetry, reminders and MCP |
| `ui/` | HTML, CSS and JavaScript interface |
| `tests/` | Python tests and synthetic UI smoke test |

## Release status

**v3.0.2 — experimental Windows source release.**

Version 3.0.2 adds optional remembered API text-chat consent, scoped to the exact destination and model, with a reset control. It retains the v3.0.1 SQLite connection lifecycle fix. The regression suite contains 55 Python tests. A synthetic JavaScript bridge/UI test also passed in the development environment. See [TEST_REPORT.txt](TEST_REPORT.txt) for details.

This is not a fully validated Windows installer or compiled executable. Real microphone and GPU behavior, Win32 input/capture, native HUD and external API calls require device-side validation. The local model can make incorrect tool choices or repeat actions, reach its finite task-step limit, or open the default workspace in Explorer instead of the intended folder. The workflow is experimental, not an autonomous general-purpose computer operator.

### Run tests

After installing dependencies:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Optional UI smoke test (requires Node.js):

```powershell
node tests/ui_smoke.cjs
```

## Third-party software

This project uses independently maintained software and models, including [Ollama](https://ollama.com/), [PyWebView](https://pywebview.flowrl.com/), [Faster Whisper](https://github.com/SYSTRAN/faster-whisper), [Piper](https://github.com/OHF-Voice/piper1-gpl), [Model Context Protocol](https://modelcontextprotocol.io/), Qwen and optional Google Gemini APIs. Each dependency and model retains its own licensing and usage terms. No third-party model weights, personal databases or API credentials are included here.

A project license has not been selected yet.
