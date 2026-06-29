# BeastA 🟣

A personal voice assistant for Windows, inspired by Jarvis from Iron Man — built from scratch in Python by **Ayush Paswan**.

Say **"suno"**, ask for anything, and BeastA answers out loud, opens apps, controls your PC, and even chats with real AI when it doesn't recognize a command.

## Features

- 🎤 **Wake word** ("suno") + manual mic button + typing — talk to it however you want
- 🗣️ **Natural voice** (Microsoft neural TTS), not robotic text-to-speech
- ⏸️ **Interruptible** — say "suno" again mid-sentence to cut it off and give a new command
- 🤖 **Real AI conversation** for anything off-script (free Gemini API)
- 📱 **Phone companion** — chat with it from your phone over WiFi, voice or text
- 🪟 **Desktop app UI** — status indicator, conversation transcript, no ugly console window
- 🎓 **College tools** — class schedule, assignment deadlines, voice notes, reading documents aloud
- 🛠️ **PC control** — open apps/websites, volume, shutdown/restart/lock/sleep, screenshots, file search, temp cleanup
- 🌦️ **Live info** — weather, news headlines, currency/unit conversion, quick math
- 😄 **Personality** — jokes, casual chat, and a couple of personal easter eggs

Full list of commands: see [`BeastA Cheat Sheet.md`](./BeastA%20Cheat%20Sheet.md)

## Setup

1. Install Python 3.13 (via the [Python install manager](https://apps.microsoft.com/detail/9nq7512cxl7t) on Windows)
2. Install dependencies:
   ```
   py -3.13 -m pip install speechrecognition pyttsx3 pyaudio wikipedia requests psutil pypdf edge-tts pygame pillow flask
   ```
3. Open `beasta.py` and set:
   - `CITY` — your city, for weather
   - `GEMINI_API_KEY` — get a free key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey) (no credit card)
4. Edit `schedule.txt` with your own class times
5. Run by double-clicking **`Open BeastA.bat`**

If something goes wrong, run **`Debug BeastA.bat`** instead to see a console with error details, or check `beasta_error.log`.

## Building a standalone .exe

Run **`Build BeastA.bat`** — installs PyInstaller and packages everything into `dist/BeastA.exe`. Copy `schedule.txt`, `deadlines.json`, and `notes.txt` into the `dist` folder afterward so your data carries over.

## ⚠️ Before you push your own changes

`beasta.py` has a `GEMINI_API_KEY` field. **Never commit your real key.** Keep it as the placeholder (`"PASTE_YOUR_FREE_API_KEY_HERE"`) in anything you push publicly, and paste your real key in only on your own machine, locally.

## Tech stack

Python · Tkinter · speech_recognition · edge-tts · pygame · Flask · Google Gemini API

---

Built as a personal project before starting college. Inspired by Jarvis (Iron Man).
