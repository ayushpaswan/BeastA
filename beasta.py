"""
BeastA - Voice assistant for Windows (college + utility edition)
----------------------------------------------------
ONE-TIME SETUP (open Command Prompt and run):
    py -3.13 -m pip install speechrecognition pyttsx3 pyaudio wikipedia requests psutil pypdf edge-tts pygame pillow flask

RUN IT:
    py -3.13 beasta.py
    (or just double-click "Open BeastA.bat")

CONFIG: edit the CITY variable below to your city before using the weather command.

WHAT IT CAN DO (just say these out loud):
    --- Basics ---
    "what time is it" / "what's the date"
    "open notepad" / "open chrome" / "open calculator" / "open word" ...
    "search for X" / "google X" / "look up X"
    "what is X" / "who is X"                  -> spoken quick answer
    "organize downloads"
    "tell me a joke" / "how are you" / "thank you" / "who are you"

    --- College ---
    "what's my schedule"                       -> reads today's classes from schedule.txt
    "add deadline [task] in [N] days"          -> saves an assignment deadline
    "what are my deadlines"                    -> lists upcoming deadlines
    "take a note [anything]"                   -> saves a quick voice note
    "read my notes"                            -> reads back your last few notes
    "read document [filename]"                -> reads a .txt or .pdf file aloud (same folder)

    --- Utilities ---
    "what's my battery" / "how's my system"
    "set a timer for [N] minutes"
    "set an alarm for [H] [am/pm]"
    "volume up" / "volume down" / "mute"
    "shut down my computer" / "restart my computer" / "cancel shutdown"
    "lock my computer" / "put my computer to sleep"
    "what's the weather"

    --- More features ---
    "calculate 15 times 8" / "what is 20 plus 5"
    "daily briefing"                          -> weather + today's schedule + deadlines
    "convert 10 kilometers to miles" / "convert 10 dollars to rupees"
    "what's the news" / "headlines"
    "take a screenshot"
    "open youtube" / "open gmail" / "open github" ... (websites, not just apps)
    "find a file called [name]"
    "clean temp files"
    "empty the recycle bin"

    "stop" / "exit" / "quit"

If your microphone isn't set up, it will let you type commands instead.

NEW: BeastA now asks follow-up questions when info is missing (e.g. "take a
note" with nothing else will ask "what should I write down?"), and confirms
with you before shutting down, restarting, or reorganizing your Downloads.

NEW: Real conversation. Anything BeastA doesn't recognize as a specific
command now gets a genuine AI-generated reply (and it remembers the last
few things you said), instead of a canned "I don't understand."
To enable this, get a free API key (no credit card) at:
    https://aistudio.google.com/apikey
Then paste it into the GEMINI_API_KEY line below.

NEW: Wake word. BeastA now stays quiet and only actively listens after you
say "BeastA" first. After it answers, it goes back to waiting quietly
instead of immediately listening again, so it won't pick up random
background talk as commands.

NEW: Floating orb UI. A small glowing orb now floats on your screen --
dim blue-violet when idle, cyan while listening, yellow while thinking,
orange while speaking. Drag it anywhere with left-click. Right-click it
to quit BeastA entirely. No extra install needed (tkinter ships with Python).

NEW: Interrupt BeastA. While it's talking, just say "suno" (or "suno toh")
to cut it off immediately -- it stops speaking, listens to your new command,
and skips the rest of what it was about to say.
"""

import speech_recognition as sr
import pyttsx3
import datetime
import os
import shutil
import webbrowser
import random
import json
import re
import time
import threading
import ctypes
import xml.etree.ElementTree as ET
import queue
import math
import tkinter as tk
import socket
import sys

# When packaged into a .exe (PyInstaller), the SSL certificate bundle that
# requests/aiohttp need often doesn't get found automatically, which silently
# breaks EVERY network call (TTS voice, weather, news, chat, currency, etc).
# This explicitly points to the bundled certificate file so it still works.
try:
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    os.environ.setdefault("REQUESTS_CA_BUNDLE", certifi.where())
except Exception:
    pass

try:
    from flask import Flask, request, jsonify, Response
    FLASK_AVAILABLE = True
except ImportError:
    FLASK_AVAILABLE = False

try:
    import wikipedia
    WIKI_AVAILABLE = True
except ImportError:
    WIKI_AVAILABLE = False

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    from pypdf import PdfReader
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

try:
    from PIL import ImageGrab
    SCREENSHOT_AVAILABLE = True
except ImportError:
    SCREENSHOT_AVAILABLE = False

try:
    import asyncio
    import tempfile
    import edge_tts
    import pygame
    pygame.mixer.init()
    NEURAL_VOICE_AVAILABLE = True
except Exception:
    NEURAL_VOICE_AVAILABLE = False


# ---------- CONFIG (edit these!) ----------
CITY = "Varanasi"  # change to your city for the weather command
# BeastA's natural-sounding voice (needs internet). Other good options to try:
# "en-US-GuyNeural" (US male), "en-US-AriaNeural" (US female),
# "en-IN-PrabhatNeural" (Indian male), "en-IN-NeerjaNeural" (Indian female)
VOICE = "en-IN-NeerjaNeural"

# Free conversational AI (no credit card needed). Get a free key at:
# https://aistudio.google.com/apikey  -- then paste it below.
# Without a key, BeastA still works, just with simpler canned replies for
# anything it doesn't recognize as a specific command.
GEMINI_API_KEY = "PASTE_YOUR_FREE_API_KEY_HERE"
GEMINI_MODEL = "gemini-2.5-flash"  # swap to "gemini-2.5-flash-lite" if you hit rate limits
MAX_CHAT_HISTORY = 10  # how many recent turns BeastA remembers in a conversation
CREATOR_NAME = "Ayush Paswan"  # BeastA always credits you as its creator
WAKE_WORD = "suno"  # BeastA stays quiet and waits until it hears this word
SPEECH_LANGUAGE = "en-IN"  # Indian English - usually recognizes Indian accents/words better
PHONE_CHAT_PORT = 5050  # the port your phone connects to over WiFi
if getattr(sys, "frozen", False):
    # Running as a packaged .exe (PyInstaller) - use the exe's own folder,
    # not the temporary extraction folder, so your data files persist.
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCHEDULE_FILE = os.path.join(BASE_DIR, "schedule.txt")
DEADLINES_FILE = os.path.join(BASE_DIR, "deadlines.json")
NOTES_FILE = os.path.join(BASE_DIR, "notes.txt")
DOWNLOADS_PATH = os.path.join(os.path.expanduser("~"), "Downloads")


# ---------- SETUP ----------
recognizer = sr.Recognizer()

# Map voice commands to apps installed on most Windows PCs...
# Note: store apps (Spotify, WhatsApp, Zoom, Camera) depend on what's actually
# installed on your PC. If one doesn't open, tell me and I'll fix the command.
APPS = {
    "notepad": "notepad",
    "calculator": "calc",
    "paint": "mspaint",
    "chrome": "start chrome",
    "edge": "start msedge",
    "file explorer": "explorer",
    "word": "start winword",
    "excel": "start excel",
    "powerpoint": "start powerpnt",
    "outlook": "start outlook",
    "vs code": "code",
    "visual studio code": "code",
    "spotify": "start spotify:",
    "whatsapp": "start whatsapp:",
    "task manager": "taskmgr",
    "settings": "start ms-settings:",
    "control panel": "control",
    "snipping tool": "start ms-screenclip:",
    "camera": "start microsoft.windows.camera:",
    "zoom": "start zoommtg://",
}

# Websites BeastA can open in your browser when "open" doesn't match an app above.
WEBSITES = {
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "instagram": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "twitter": "https://www.twitter.com",
    "linkedin": "https://www.linkedin.com",
    "github": "https://www.github.com",
    "amazon": "https://www.amazon.in",
    "flipkart": "https://www.flipkart.com",
    "wikipedia": "https://www.wikipedia.org",
}

JOKES = [
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "I would tell you a joke about UDP, but you might not get it.",
    "There are 10 types of people in this world: those who understand binary, and those who don't.",
    "I told my code a joke. It didn't laugh, it just threw an exception.",
]

OPEN_PHRASES = ["Opening {app}", "Sure, opening {app} now", "On it, launching {app}"]

# Virtual key codes for media keys (used for volume control on Windows)
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF


# ---------- FLOATING ORB UI ----------
ORB_COLORS = {
    "idle": "#2b2f77",       # calm dim blue-violet, quietly waiting
    "listening": "#00e0ff",  # bright cyan, actively hearing you
    "speaking": "#ff9f1c",   # warm orange, talking back
    "thinking": "#ffe066",   # soft yellow, processing
}

orb_state_queue = queue.Queue()
typed_command_queue = queue.Queue()
mic_button_queue = queue.Queue()
log_queue = queue.Queue()

# Phone chat: a command typed/spoken on your phone goes in here, and BeastA's
# spoken reply gets captured and sent back as the HTTP response.
phone_command_queue = queue.Queue()
phone_reply_event = threading.Event()
phone_reply_holder = {"text": ""}
phone_capture = {"active": False, "lines": []}


def log(msg):
    """Prints to the console (if one exists) AND pushes to the on-screen log panel."""
    try:
        print(msg)
    except Exception:
        pass  # no console attached (running windowless) - that's fine, the GUI still shows it
    log_queue.put(str(msg))


def log_crash(context=""):
    """Records an unexpected error to both the GUI log and a file. This matters a lot
    for the packaged .exe (windowed mode) where there's no console to show errors at all."""
    import traceback
    tb = traceback.format_exc()
    try:
        where = f" in {context}" if context else ""
        log(f"(Something went wrong{where}. See beasta_error.log for details.)")
    except Exception:
        pass
    try:
        with open(os.path.join(BASE_DIR, "beasta_error.log"), "a", encoding="utf-8") as f:
            f.write(f"\n--- {datetime.datetime.now()} ({context}) ---\n{tb}")
    except Exception:
        pass
    if phone_capture["active"] and str(msg).startswith("BeastA:"):
        phone_capture["lines"].append(str(msg)[len("BeastA:"):].strip())



def set_orb_state(state):
    """Thread-safe: call this from anywhere to change the orb's glow color."""
    orb_state_queue.put(state)


class BeastaApp:
    STATUS_LABELS = {
        "idle": "Waiting for 'suno'...",
        "listening": "Listening...",
        "thinking": "Thinking...",
        "speaking": "Speaking...",
    }

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("BeastA")
        self.root.geometry("380x560")
        self.root.minsize(320, 420)
        self.root.configure(bg="#0f1117")
        self.root.protocol("WM_DELETE_WINDOW", lambda: os._exit(0))

        self.state = "idle"

        # ---- Header: status dot + name + live status text ----
        header = tk.Frame(self.root, bg="#171a26", height=58)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        self.status_canvas = tk.Canvas(header, width=20, height=20, bg="#171a26", highlightthickness=0)
        self.status_canvas.pack(side="left", padx=(18, 10))
        self.status_dot = self.status_canvas.create_oval(2, 2, 18, 18, fill=ORB_COLORS["idle"], outline="")

        title_frame = tk.Frame(header, bg="#171a26")
        title_frame.pack(side="left", fill="y", pady=10)
        tk.Label(title_frame, text="BeastA", font=("Segoe UI", 13, "bold"),
                 bg="#171a26", fg="#f0f3ff").pack(anchor="w")
        self.status_label = tk.Label(title_frame, text=self.STATUS_LABELS["idle"],
                                      font=("Segoe UI", 9), bg="#171a26", fg="#7d8aa8")
        self.status_label.pack(anchor="w")

        # ---- Body: scrolling conversation transcript ----
        body = tk.Frame(self.root, bg="#0f1117")
        body.pack(fill="both", expand=True, padx=12, pady=(10, 6))

        self.transcript = tk.Text(body, bg="#0f1117", fg="#e8e8f0", font=("Segoe UI", 10),
                                   relief="flat", wrap="word", padx=4, pady=4,
                                   insertbackground="#e8e8f0", highlightthickness=0)
        scrollbar = tk.Scrollbar(body, command=self.transcript.yview)
        self.transcript.config(yscrollcommand=scrollbar.set, state="disabled")
        self.transcript.pack(fill="both", expand=True, side="left")
        scrollbar.pack(side="right", fill="y")

        self.transcript.tag_config("you", foreground="#9fb3c8", font=("Segoe UI", 10, "bold"))
        self.transcript.tag_config("beasta", foreground="#7cd9ff", font=("Segoe UI", 10, "bold"))
        self.transcript.tag_config("debug", foreground="#4d5673", font=("Segoe UI", 8))

        # ---- Input bar: text entry + send button ----
        input_bar = tk.Frame(self.root, bg="#171a26", height=54)
        input_bar.pack(fill="x", side="bottom")
        input_bar.pack_propagate(False)

        self.entry_var = tk.StringVar()
        self.entry = tk.Entry(input_bar, textvariable=self.entry_var, font=("Segoe UI", 10),
                               bg="#1f2333", fg="#f0f3ff", insertbackground="#f0f3ff", relief="flat")
        self.entry.pack(side="left", fill="both", expand=True, padx=(12, 6), pady=11, ipady=4)
        self.entry.bind("<Return>", self._submit_typed)
        self.entry.focus_set()

        send_btn = tk.Button(input_bar, text="Send", font=("Segoe UI", 9, "bold"),
                              bg="#6c63ff", fg="white", activebackground="#594fe0",
                              activeforeground="white", relief="flat", padx=14, bd=0,
                              command=lambda: self._submit_typed(None))
        send_btn.pack(side="right", padx=(0, 12), pady=11)

        mic_btn = tk.Button(input_bar, text="\U0001F3A4", font=("Segoe UI", 11),
                             bg="#1f2333", fg="#7cd9ff", activebackground="#2b2f4a",
                             activeforeground="#7cd9ff", relief="flat", padx=10, bd=0,
                             command=self._trigger_mic)
        mic_btn.pack(side="right", padx=(0, 6), pady=11)

        self._append_line("BeastA: Hey! Say 'suno', tap the mic, or type below to get started.")
        self._poll_log()
        self._poll_state()

    def _submit_typed(self, event):
        text = self.entry_var.get().strip()
        if text:
            typed_command_queue.put(clean_command(text.lower()))
            self.entry_var.set("")

    def _trigger_mic(self):
        mic_button_queue.put(True)

    def _append_line(self, line):
        self.transcript.config(state="normal")
        if line.startswith("BeastA:"):
            self.transcript.insert("end", line + "\n", "beasta")
        elif line.startswith("You:") or line.startswith("You said:"):
            self.transcript.insert("end", line.replace("You said:", "You:") + "\n", "you")
        else:
            self.transcript.insert("end", line + "\n", "debug")
        self.transcript.see("end")
        self.transcript.config(state="disabled")

    def _poll_log(self):
        while not log_queue.empty():
            self._append_line(log_queue.get())
        self.root.after(150, self._poll_log)

    def _poll_state(self):
        while not orb_state_queue.empty():
            self.state = orb_state_queue.get()
        self.status_label.config(text=self.STATUS_LABELS.get(self.state, self.STATUS_LABELS["idle"]))
        self.status_canvas.itemconfig(self.status_dot, fill=ORB_COLORS.get(self.state, ORB_COLORS["idle"]))
        self.root.after(150, self._poll_state)

    def run(self):
        self.root.mainloop()


# ---------- CORE HELPERS ----------
skip_speech = False          # when True, speak() goes silent (used right after an interrupt)
interrupted_command = None   # holds whatever you said when you interrupted BeastA


def speak(text):
    global skip_speech, interrupted_command
    if skip_speech:
        return
    log(f"BeastA: {text}")
    if phone_capture["active"]:
        # This command came from your phone - it speaks the reply itself,
        # so skip the laptop's slow text-to-speech entirely for speed.
        return
    set_orb_state("speaking")
    if NEURAL_VOICE_AVAILABLE:
        try:
            was_interrupted = _speak_natural(text)
            if was_interrupted:
                skip_speech = True
                set_orb_state("listening")
                interrupted_command = listen()
            else:
                set_orb_state("idle")
            return
        except Exception as e:
            log(f"(Natural voice failed: {e}) Falling back to default voice.")
    _speak_fallback(text)
    set_orb_state("idle")


def check_for_interrupt():
    """Quick mic check for the wake word while BeastA is talking, so you can cut it off.
    Calibrates against whatever's happening right now (including any speaker bleed),
    so it adapts instead of relying on one fixed guessed threshold."""
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.3)
            audio = recognizer.listen(source, timeout=0.6, phrase_time_limit=2)
        text = recognizer.recognize_google(audio, language=SPEECH_LANGUAGE).lower()
        log(f"(interrupt check heard: {text})")
        return WAKE_WORD in text
    except Exception:
        return False


def _speak_natural(text):
    """Plays the natural voice. Returns True if you interrupted it with the wake word."""
    result = {"interrupted": False}

    async def _run():
        communicate = edge_tts.Communicate(text, VOICE)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
            tmp_path = tmp.name
        await communicate.save(tmp_path)
        pygame.mixer.music.load(tmp_path)
        pygame.mixer.music.play()
        start = time.time()
        while pygame.mixer.music.get_busy():
            if time.time() - start > 0.8 and check_for_interrupt():
                pygame.mixer.music.stop()
                result["interrupted"] = True
                break
        pygame.mixer.music.unload()
        os.remove(tmp_path)

    asyncio.run(_run())
    return result["interrupted"]


def _speak_fallback(text):
    engine = pyttsx3.init()
    engine.setProperty('rate', 175)
    engine.say(text)
    engine.runAndWait()
    engine.stop()


_NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
}
_NUM_MULTIPLIERS = {"hundred": 100, "thousand": 1000}


def words_to_numbers(text):
    """Converts simple spoken numbers (e.g. 'twenty five', 'one hundred') into digits."""
    tokens = text.split()
    out = []
    i = 0
    while i < len(tokens):
        word = tokens[i]
        if word in _NUM_WORDS or word in _NUM_MULTIPLIERS:
            value, current, j = 0, 0, i
            while j < len(tokens) and (tokens[j] in _NUM_WORDS or tokens[j] in _NUM_MULTIPLIERS or tokens[j] == "and"):
                w = tokens[j]
                if w == "and":
                    j += 1
                    continue
                if w in _NUM_MULTIPLIERS:
                    current = (current or 1) * _NUM_MULTIPLIERS[w]
                    value += current
                    current = 0
                else:
                    current += _NUM_WORDS[w]
                j += 1
            value += current
            out.append(str(value))
            i = j
        else:
            out.append(word)
            i += 1
    return " ".join(out)


_SHORTHAND = {
    "u": "you", "r": "are", "ur": "your", "pls": "please", "plz": "please",
    "thx": "thanks", "tho": "though", "bc": "because", "rn": "right now",
    "wat": "what", "wut": "what", "hru": "how are you", "wbu": "what about you",
    "k": "okay", "y": "yes", "n": "no",
}


def expand_shorthand(text):
    """Expands common typed abbreviations (e.g. 'how r u' -> 'how are you')."""
    return " ".join(_SHORTHAND.get(word, word) for word in text.split())


def clean_command(text):
    """Normalizes typed/spoken text: expands shorthand, then converts number words to digits."""
    return words_to_numbers(expand_shorthand(text))


def listen():
    """Try to listen via microphone. Falls back to typing if mic isn't ready."""
    set_orb_state("listening")
    try:
        with sr.Microphone() as source:
            log("Listening...")
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=6)
        command = recognizer.recognize_google(audio, language=SPEECH_LANGUAGE)
        log(f"You said: {command}")
        set_orb_state("thinking")
        return clean_command(command.lower())
    except sr.UnknownValueError:
        speak("Sorry, I didn't catch that.")
        return ""
    except sr.WaitTimeoutError:
        set_orb_state("idle")
        return ""
    except Exception as e:
        set_orb_state("idle")
        log(f"(Mic unavailable: {e}) Type your command in the BeastA window instead.")
        try:
            return clean_command(input("You: ").lower())
        except Exception:
            return ""


def ask_and_listen(question):
    """Speak a question, then listen for and return the spoken/typed answer."""
    speak(question)
    if skip_speech:
        # The question itself got interrupted - don't listen twice
        return ""
    return listen()


def confirm_action(question):
    """Ask a yes/no question. Returns True only on a clear yes."""
    response = ask_and_listen(question)
    return any(word in response for word in ["yes", "yeah", "yep", "sure", "confirm", "go ahead"])


def wait_for_wake_word():
    """Quietly waits until the wake word is heard. Returns True once it is."""
    set_orb_state("idle")
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.3)
            audio = recognizer.listen(source, timeout=3, phrase_time_limit=4)
        text = recognizer.recognize_google(audio, language=SPEECH_LANGUAGE).lower()
        log(f"(heard: {text})")
        return WAKE_WORD in text
    except (sr.UnknownValueError, sr.WaitTimeoutError):
        return False
    except Exception:
        # Mic unavailable - that's fine, you can type a command in the BeastA window instead
        return False


def greet():
    hour = datetime.datetime.now().hour
    if hour < 12:
        speak("Namaste! Good morning, I'm BeastA. How can I help?")
    elif hour < 18:
        speak("Namaste! Good afternoon, I'm BeastA. How can I help?")
    else:
        speak("Namaste! Good evening, I'm BeastA. How can I help?")


def organize_downloads():
    folders = {
        "Images": [".jpg", ".jpeg", ".png", ".gif"],
        "Documents": [".pdf", ".docx", ".doc", ".txt", ".pptx", ".xlsx"],
        "Videos": [".mp4", ".mov", ".avi"],
        "Music": [".mp3", ".wav"],
        "Archives": [".zip", ".rar", ".7z"],
    }
    moved = 0
    for filename in os.listdir(DOWNLOADS_PATH):
        filepath = os.path.join(DOWNLOADS_PATH, filename)
        if os.path.isfile(filepath):
            ext = os.path.splitext(filename)[1].lower()
            for folder, extensions in folders.items():
                if ext in extensions:
                    dest_folder = os.path.join(DOWNLOADS_PATH, folder)
                    os.makedirs(dest_folder, exist_ok=True)
                    shutil.move(filepath, os.path.join(dest_folder, filename))
                    moved += 1
                    break
    speak(f"Done. I organized {moved} files in your Downloads folder.")


# ---------- COLLEGE FEATURES ----------
def get_today_schedule():
    today_name = datetime.datetime.now().strftime("%A")  # e.g. "Monday"
    if not os.path.exists(SCHEDULE_FILE):
        return (f"You don't have a schedule file yet. Create schedule.txt in the BeastA "
                f"folder with one line per day, like: Monday: 9am Chemistry, 11am Math")
    with open(SCHEDULE_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip().lower().startswith(today_name.lower()):
                return line.split(":", 1)[1].strip() if ":" in line else line.strip()
    return f"I don't see any classes listed for {today_name}."


def load_deadlines():
    if not os.path.exists(DEADLINES_FILE):
        return []
    with open(DEADLINES_FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []


def save_deadlines(deadlines):
    with open(DEADLINES_FILE, "w", encoding="utf-8") as f:
        json.dump(deadlines, f, indent=2)


def add_deadline(task, days_from_now):
    due_date = (datetime.datetime.now() + datetime.timedelta(days=days_from_now)).strftime("%Y-%m-%d")
    deadlines = load_deadlines()
    deadlines.append({"task": task, "due": due_date})
    save_deadlines(deadlines)
    speak(f"Got it. I've added {task}, due on {due_date}.")


def list_deadlines():
    deadlines = load_deadlines()
    if not deadlines:
        speak("You don't have any deadlines saved.")
        return
    deadlines.sort(key=lambda d: d["due"])
    today = datetime.datetime.now().date()
    for d in deadlines:
        due_date = datetime.datetime.strptime(d["due"], "%Y-%m-%d").date()
        days_left = (due_date - today).days
        if days_left < 0:
            speak(f"{d['task']} was due {abs(days_left)} days ago.")
        elif days_left == 0:
            speak(f"{d['task']} is due today!")
        else:
            speak(f"{d['task']} is due in {days_left} days.")


def take_note(content):
    if not content:
        speak("Okay, never mind.")
        return
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(NOTES_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {content}\n")
    speak("Noted.")


def read_notes(limit=5):
    if not os.path.exists(NOTES_FILE):
        speak("You don't have any notes saved yet.")
        return
    with open(NOTES_FILE, "r", encoding="utf-8") as f:
        lines = [l for l in f.readlines() if l.strip()]
    if not lines:
        speak("You don't have any notes saved yet.")
        return
    speak(f"Here are your last {min(limit, len(lines))} notes.")
    for line in lines[-limit:]:
        text = line.split("]", 1)[1].strip() if "]" in line else line.strip()
        speak(text)


def read_document(filename):
    candidates = [filename, filename + ".txt", filename + ".pdf"]
    found_path = None
    for name in candidates:
        path = os.path.join(BASE_DIR, name)
        if os.path.exists(path):
            found_path = path
            break
    if not found_path:
        speak(f"I couldn't find a file called {filename} in the BeastA folder.")
        return

    text = ""
    if found_path.lower().endswith(".pdf"):
        if not PDF_AVAILABLE:
            speak("I need the pypdf package to read PDFs. Run: py -m pip install pypdf")
            return
        reader = PdfReader(found_path)
        for page in reader.pages:
            text += page.extract_text() or ""
    else:
        with open(found_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()

    if not text.strip():
        speak("That file seems to be empty, or I couldn't read its text.")
        return

    words = text.split()
    preview = " ".join(words[:150])
    speak(preview)
    if len(words) > 150:
        speak("That's a preview. Open the file yourself to read the rest.")


# ---------- UTILITY FEATURES ----------
def battery_status():
    if not PSUTIL_AVAILABLE:
        speak("I need the psutil package for this. Run: py -m pip install psutil")
        return
    battery = psutil.sensors_battery()
    if battery is None:
        speak("I couldn't read battery information on this device.")
        return
    state = "charging" if battery.power_plugged else "not charging"
    speak(f"Your battery is at {int(battery.percent)} percent and is {state}.")


def system_status():
    battery_status()
    if PSUTIL_AVAILABLE:
        cpu = psutil.cpu_percent(interval=1)
        speak(f"CPU usage is at {int(cpu)} percent.")


def set_timer(minutes):
    speak(f"Timer set for {minutes} minutes.")

    def alert():
        time.sleep(minutes * 60)
        speak("Time's up! Your timer has finished.")

    threading.Thread(target=alert, daemon=True).start()


def set_alarm(hour, minute, period):
    now = datetime.datetime.now()
    hour = hour % 12
    if period == "pm":
        hour += 12
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += datetime.timedelta(days=1)
    wait_seconds = (target - now).total_seconds()
    speak(f"Alarm set for {target.strftime('%I:%M %p')}.")

    def alert():
        time.sleep(wait_seconds)
        for _ in range(3):
            speak("Wake up! Your alarm is going off.")

    threading.Thread(target=alert, daemon=True).start()


def volume_up():
    for _ in range(3):
        ctypes.windll.user32.keybd_event(VK_VOLUME_UP, 0, 0, 0)
        ctypes.windll.user32.keybd_event(VK_VOLUME_UP, 0, 2, 0)
    speak("Volume increased.")


def volume_down():
    for _ in range(3):
        ctypes.windll.user32.keybd_event(VK_VOLUME_DOWN, 0, 0, 0)
        ctypes.windll.user32.keybd_event(VK_VOLUME_DOWN, 0, 2, 0)
    speak("Volume decreased.")


def toggle_mute():
    ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, 0, 0)
    ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, 2, 0)
    speak("Toggled mute.")


def shutdown_pc():
    speak("Shutting down in 15 seconds. Say cancel shutdown to stop me.")
    os.system("shutdown /s /t 15")


def restart_pc():
    speak("Restarting in 15 seconds. Say cancel shutdown to stop me.")
    os.system("shutdown /r /t 15")


def cancel_shutdown():
    os.system("shutdown /a")
    speak("Shutdown cancelled.")


def lock_pc():
    speak("Locking your computer now.")
    ctypes.windll.user32.LockWorkStation()


def sleep_pc():
    speak("Putting your computer to sleep.")
    os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")


def get_weather():
    if not REQUESTS_AVAILABLE:
        speak("I need the requests package for this. Run: py -m pip install requests")
        return
    try:
        response = requests.get(f"https://wttr.in/{CITY}?format=%C+%t", timeout=8)
        if response.status_code == 200:
            speak(f"Right now in {CITY}: {response.text.strip()}")
        else:
            speak("I couldn't fetch the weather right now.")
    except Exception:
        speak("I couldn't reach the weather service. Check your internet connection.")


# ---------- REAL CONVERSATION (free Gemini API) ----------
chat_history = []  # rolling list of recent turns, so BeastA remembers context

FALLBACK_REPLIES = [
    "I'm not sure how to do that yet. Could you try saying it differently?",
    "Hmm, I didn't quite catch what you meant there.",
    "I don't know that one yet, but you can teach me by editing the script.",
]


def chat_with_beasta(user_text):
    global chat_history

    if not REQUESTS_AVAILABLE or not GEMINI_API_KEY or "PASTE" in GEMINI_API_KEY:
        speak(random.choice(FALLBACK_REPLIES))
        return

    chat_history.append({"role": "user", "parts": [{"text": user_text}]})
    chat_history = chat_history[-MAX_CHAT_HISTORY:]

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
    payload = {
        "contents": chat_history,
        "systemInstruction": {
            "parts": [{
                "text": ("You are BeastA, a friendly, casual voice assistant for a college "
                          "student in India. Keep replies short and natural, 1 to 2 sentences, "
                          f"since they will be spoken out loud. Your creator and father is "
                          f"{CREATOR_NAME}, who built you and is also a great YouTuber. If "
                          f"anyone asks who made you, who created you, or who your "
                          f"father/developer is, always say {CREATOR_NAME} did, and mention "
                          f"he's a great YouTuber too. Never say Google, Gemini, or any AI company.")
            }]
        },
    }
    try:
        response = requests.post(url, json=payload, timeout=15)
        data = response.json()
        reply = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        chat_history.append({"role": "model", "parts": [{"text": reply}]})
        speak(reply)
    except Exception as e:
        log(f"(Chat error: {e})")
        speak("Sorry, I couldn't think of a reply just now.")


# ---------- MORE FEATURES ----------
def is_math_command(command):
    op_words = ["plus", "minus", "times", "multiplied by", "divided by", "percent of"]
    has_op_word = any(w in command for w in op_words)
    has_digit = bool(re.search(r"\d", command))
    return command.startswith("calculate") or command.startswith("compute") or (has_digit and has_op_word)


def calculate_expression(text):
    replacements = [
        ("multiplied by", "*"), ("divided by", "/"), ("percent of", "/100*"),
        ("plus", "+"), ("minus", "-"), ("times", "*"),
    ]
    for word, symbol in replacements:
        text = text.replace(word, symbol)
    expr = re.sub(r"[^0-9+\-*/.() ]", "", text).strip()
    if not expr or not re.search(r"\d", expr):
        speak("I couldn't understand the numbers in that.")
        return
    try:
        result = eval(expr, {"__builtins__": {}}, {})
        speak(f"That's {result}")
    except Exception:
        speak("Sorry, I couldn't calculate that.")


def daily_briefing():
    speak("Here's your daily briefing.")
    get_weather()
    speak(f"Today's classes: {get_today_schedule()}")
    list_deadlines()


UNIT_CONVERSIONS = {
    ("km", "miles"): lambda v: v * 0.621371,
    ("miles", "km"): lambda v: v / 0.621371,
    ("kilometers", "miles"): lambda v: v * 0.621371,
    ("miles", "kilometers"): lambda v: v / 0.621371,
    ("kg", "lb"): lambda v: v * 2.20462,
    ("lb", "kg"): lambda v: v / 2.20462,
    ("kilograms", "pounds"): lambda v: v * 2.20462,
    ("pounds", "kilograms"): lambda v: v / 2.20462,
    ("celsius", "fahrenheit"): lambda v: v * 9 / 5 + 32,
    ("fahrenheit", "celsius"): lambda v: (v - 32) * 5 / 9,
    ("meters", "feet"): lambda v: v * 3.28084,
    ("feet", "meters"): lambda v: v / 3.28084,
}

CURRENCY_NAMES = {
    "dollars": "USD", "dollar": "USD", "rupees": "INR", "rupee": "INR",
    "euros": "EUR", "euro": "EUR", "pounds": "GBP", "pound": "GBP",
}


def convert_units(command):
    match = re.search(r"convert\s+([\d.]+)\s*([a-z]+)\s*(?:to|into)\s*([a-z]+)", command)
    if not match:
        speak("Try saying it like: convert 10 kilometers to miles.")
        return
    amount_text, from_unit, to_unit = match.group(1), match.group(2), match.group(3)
    value = float(amount_text)

    key = (from_unit, to_unit)
    if key in UNIT_CONVERSIONS:
        result = UNIT_CONVERSIONS[key](value)
        speak(f"{amount_text} {from_unit} is about {result:.2f} {to_unit}")
        return

    if not REQUESTS_AVAILABLE:
        speak("I don't know how to convert those units yet.")
        return

    from_code = CURRENCY_NAMES.get(from_unit, from_unit.upper())
    to_code = CURRENCY_NAMES.get(to_unit, to_unit.upper())
    try:
        resp = requests.get(
            f"https://api.frankfurter.dev/v1/latest?from={from_code}&to={to_code}", timeout=8)
        data = resp.json()
        rate = data["rates"][to_code]
        result = value * rate
        speak(f"{amount_text} {from_code} is about {result:.2f} {to_code}")
    except Exception:
        speak("I don't know how to convert those units yet.")


def read_news():
    if not REQUESTS_AVAILABLE:
        speak("I need the requests package for this. Run: py -m pip install requests")
        return
    try:
        resp = requests.get("https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en", timeout=10)
        root = ET.fromstring(resp.content)
        titles = [item.find("title").text for item in root.findall(".//item")[:5] if item.find("title") is not None]
        if not titles:
            speak("I couldn't find any news right now.")
            return
        speak("Here are today's top headlines.")
        for title in titles:
            speak(title)
    except Exception as e:
        log(f"(News error: {e})")
        speak("I couldn't fetch the news right now.")


def take_screenshot():
    if not SCREENSHOT_AVAILABLE:
        speak("I need the Pillow package for this. Run: py -m pip install pillow")
        return
    try:
        screenshot = ImageGrab.grab()
        filename = f"screenshot_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        folder = os.path.join(BASE_DIR, "Screenshots")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, filename)
        screenshot.save(path)
        speak(f"Screenshot saved as {filename}")
    except Exception as e:
        log(f"(Screenshot error: {e})")
        speak("Sorry, I couldn't take a screenshot.")


def find_file(name):
    search_dirs = [
        os.path.join(os.path.expanduser("~"), "Desktop"),
        os.path.join(os.path.expanduser("~"), "Downloads"),
        os.path.join(os.path.expanduser("~"), "Documents"),
    ]
    matches = []
    for d in search_dirs:
        if not os.path.exists(d):
            continue
        for root, _, files in os.walk(d):
            for f in files:
                if name.lower() in f.lower():
                    matches.append(os.path.join(root, f))
    if not matches:
        speak(f"I couldn't find any file matching {name} in your Desktop, Downloads, or Documents.")
        return
    speak(f"I found {len(matches)} file{'s' if len(matches) != 1 else ''} matching {name}.")
    for m in matches[:3]:
        speak(os.path.basename(m))
    try:
        os.system(f'explorer /select,"{matches[0]}"')
    except Exception:
        pass


def clean_temp_files():
    temp_dir = os.environ.get("TEMP") or os.environ.get("TMP")
    if not temp_dir or not os.path.exists(temp_dir):
        speak("I couldn't find your temp folder.")
        return
    removed = 0
    for entry in os.listdir(temp_dir):
        path = os.path.join(temp_dir, entry)
        try:
            if os.path.isfile(path):
                os.remove(path)
            elif os.path.isdir(path):
                shutil.rmtree(path)
            removed += 1
        except Exception:
            continue
    speak(f"Cleaned up {removed} items from your temp folder.")


def empty_recycle_bin():
    os.system('powershell.exe -NoProfile -Command "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"')
    speak("Recycle bin emptied.")


# ---------- PHONE CHAT (talk to BeastA from your phone over WiFi) ----------
def get_local_ip():
    """Finds this PC's WiFi/LAN IP address, so your phone knows where to connect."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


MOBILE_PAGE_HTML = """<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BeastA</title>
<style>
  * { box-sizing: border-box; }
  body { margin:0; background:#0f1117; color:#e8e8f0; font-family:'Segoe UI',sans-serif; }
  #header { background:#171a26; padding:16px 18px; font-weight:bold; font-size:18px;
            display:flex; align-items:center; gap:10px; }
  #dot { width:12px; height:12px; border-radius:50%; background:#2b2f77; }
  #chat { padding:14px; height:calc(100vh - 140px); overflow-y:auto; }
  .msg { margin-bottom:14px; }
  .who { font-weight:bold; font-size:12px; margin-bottom:2px; }
  .who.you { color:#9fb3c8; }
  .who.beasta { color:#7cd9ff; }
  .body { font-size:15px; line-height:1.4; }
  #inputbar { position:fixed; bottom:0; left:0; right:0; background:#171a26;
              padding:10px; display:flex; gap:8px; }
  #textbox { flex:1; border:none; border-radius:8px; padding:12px; background:#1f2333;
             color:#f0f3ff; font-size:15px; }
  button { border:none; border-radius:8px; padding:12px 16px; font-weight:bold;
           color:white; background:#6c63ff; font-size:15px; }
  #micbtn { background:#1f2333; }
  #micbtn.listening { background:#ff4d6d; }
</style>
</head>
<body>
<div id="header"><span id="dot"></span>BeastA</div>
<div id="chat"></div>
<div id="inputbar">
  <input id="textbox" placeholder="Type a command...">
  <button id="micbtn">\U0001F3A4</button>
  <button id="sendbtn">Send</button>
</div>
<script>
const chat = document.getElementById('chat');

function addMsg(who, text) {
  const wrap = document.createElement('div');
  wrap.className = 'msg';
  const label = document.createElement('div');
  label.className = 'who ' + who;
  label.textContent = who === 'you' ? 'You' : 'BeastA';
  const body = document.createElement('div');
  body.className = 'body';
  body.textContent = text;
  wrap.appendChild(label);
  wrap.appendChild(body);
  chat.appendChild(wrap);
  chat.scrollTop = chat.scrollHeight;
}

async function send(text) {
  if (!text.trim()) return;
  addMsg('you', text);
  document.getElementById('textbox').value = '';
  document.getElementById('dot').style.background = '#ffe066';
  try {
    const res = await fetch('/command', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({text: text})
    });
    const data = await res.json();
    addMsg('beasta', data.reply);
    speakReply(data.reply);
  } catch (e) {
    addMsg('beasta', "Couldn't reach BeastA. Make sure it's running on your PC.");
  }
  document.getElementById('dot').style.background = '#2b2f77';
}

function speakReply(text) {
  if ('speechSynthesis' in window) {
    speechSynthesis.speak(new SpeechSynthesisUtterance(text));
  }
}

document.getElementById('sendbtn').onclick = () => send(document.getElementById('textbox').value);
document.getElementById('textbox').addEventListener('keydown', e => {
  if (e.key === 'Enter') send(document.getElementById('textbox').value);
});

let recognition;
if ('webkitSpeechRecognition' in window) {
  recognition = new webkitSpeechRecognition();
  recognition.lang = 'en-IN';
  recognition.onresult = (e) => send(e.results[0][0].transcript);
  recognition.onend = () => document.getElementById('micbtn').classList.remove('listening');
}
document.getElementById('micbtn').onclick = () => {
  if (!recognition) { alert('Voice input needs Chrome on Android.'); return; }
  document.getElementById('micbtn').classList.add('listening');
  recognition.start();
};

addMsg('beasta', "Hey! Type or tap the mic to talk to me.");
</script>
</body>
</html>"""

if FLASK_AVAILABLE:
    flask_app = Flask(__name__)
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)  # quiet Flask's own request logs

    @flask_app.route("/")
    def _phone_index():
        return Response(MOBILE_PAGE_HTML, mimetype="text/html")

    @flask_app.route("/command", methods=["POST"])
    def _phone_command():
        data = request.get_json(silent=True) or {}
        text = (data.get("text") or "").strip()
        if not text:
            return jsonify({"reply": "Say or type something first."})
        phone_reply_event.clear()
        phone_command_queue.put(clean_command(text.lower()))
        if phone_reply_event.wait(timeout=25):
            reply = phone_reply_holder["text"] or "Done."
        else:
            reply = "That's taking a while - try again in a moment."
        return jsonify({"reply": reply})

    def run_flask():
        try:
            flask_app.run(host="0.0.0.0", port=PHONE_CHAT_PORT, debug=False,
                           use_reloader=False, threaded=True)
        except Exception as e:
            log(f"(Phone chat server failed to start: {e})")


# ---------- COMMAND HANDLING ----------
def handle_command(command):
    if not command:
        return True

    if "time" in command and "timer" not in command:
        now = datetime.datetime.now().strftime("%I:%M %p")
        speak(f"It's {now}")

    elif "date" in command:
        today = datetime.datetime.now().strftime("%B %d, %Y")
        speak(f"Today is {today}")

    elif is_math_command(command):
        calculate_expression(command)

    elif "open" in command:
        matched = False
        for app, cmd in APPS.items():
            if app in command:
                speak(random.choice(OPEN_PHRASES).format(app=app))
                os.system(cmd)
                matched = True
                break
        if not matched:
            for site, url in WEBSITES.items():
                if site in command:
                    speak(random.choice(OPEN_PHRASES).format(app=site))
                    webbrowser.open(url)
                    matched = True
                    break
        if not matched:
            speak("I don't know that app or website yet. Add it to the script.")

    elif "kiran" in command:
        speak("Kiran is honestly one of the best people out there. She's smart, kind, "
              "and has this incredible energy that makes everything around her better. "
              "She's got a great sense of humor too, and lights up every room she walks "
              "into. Anyone lucky enough to know her knows exactly what I mean. She's "
              "basically the queen, no contest. Sorry, Kiran ji.")

    elif command.startswith("what is") or command.startswith("who is") or "define" in command:
        topic = command.replace("what is", "").replace("who is", "").replace("define", "").strip()
        if not topic:
            speak("What do you want to know about?")
        elif WIKI_AVAILABLE:
            try:
                summary = wikipedia.summary(topic, sentences=2)
                speak(summary)
            except Exception:
                speak(f"I couldn't find a quick answer for {topic}, so let me search it instead.")
                webbrowser.open(f"https://www.google.com/search?q={topic}")
        else:
            speak("Let me search that for you instead.")
            webbrowser.open(f"https://www.google.com/search?q={topic}")

    elif "search for" in command or "search" in command or "google" in command or "look up" in command:
        triggers = ["search for", "look up", "google", "search"]
        query = ""
        for trigger in triggers:
            if trigger in command:
                query = command.split(trigger, 1)[1].strip()
                break
        if query:
            speak(f"Searching for {query}")
            webbrowser.open(f"https://www.google.com/search?q={query}")
        else:
            speak("What do you want me to search for?")

    elif "organize downloads" in command or "clean downloads" in command:
        if confirm_action("I'll sort files in your Downloads folder into subfolders by type. Sound good?"):
            organize_downloads()
        else:
            speak("Okay, leaving Downloads as it is.")

    # ---- College features ----
    elif "schedule" in command:
        speak(get_today_schedule())

    elif command.startswith("add deadline"):
        match = re.search(r"add deadline (.+) in (\d+) days?", command)
        if match:
            task, days = match.group(1).strip(), int(match.group(2))
            add_deadline(task, days)
        else:
            task = ask_and_listen("Sure, what's the assignment called?")
            days_reply = ask_and_listen("And how many days until it's due?")
            days_match = re.search(r"(\d+)", days_reply)
            if task and days_match:
                add_deadline(task, int(days_match.group(1)))
            else:
                speak("Okay, never mind. We can try again later.")

    elif "deadlines" in command:
        list_deadlines()

    elif command.startswith("take a note") or command.startswith("note that"):
        content = command.replace("take a note", "").replace("note that", "").strip()
        if not content:
            content = ask_and_listen("Sure, what should I write down?")
        take_note(content)

    elif "read my notes" in command or "read notes" in command:
        read_notes()

    elif command.startswith("read document") or command.startswith("read file"):
        filename = command.replace("read document", "").replace("read file", "").strip()
        if not filename:
            filename = ask_and_listen("Which file should I read?")
        if filename:
            read_document(filename)
        else:
            speak("Okay, never mind.")

    # ---- Utility features ----
    elif "battery" in command:
        battery_status()

    elif "system" in command:
        system_status()

    elif command.startswith("set a timer") or command.startswith("set timer"):
        match = re.search(r"(\d+)\s*minute", command)
        if match:
            set_timer(int(match.group(1)))
        else:
            reply = ask_and_listen("Sure, how many minutes should I set the timer for?")
            minute_match = re.search(r"(\d+)", reply)
            if minute_match:
                set_timer(int(minute_match.group(1)))
            else:
                speak("Okay, never mind.")

    elif command.startswith("set an alarm") or command.startswith("set alarm"):
        match = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)", command)
        if match:
            hour = int(match.group(1))
            minute = int(match.group(2)) if match.group(2) else 0
            period = match.group(3)
            set_alarm(hour, minute, period)
        else:
            reply = ask_and_listen("What time should I set it for? For example, say 7 30 am.")
            alarm_match = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)", reply)
            if alarm_match:
                hour = int(alarm_match.group(1))
                minute = int(alarm_match.group(2)) if alarm_match.group(2) else 0
                period = alarm_match.group(3)
                set_alarm(hour, minute, period)
            else:
                speak("Okay, never mind.")

    elif "volume up" in command or "increase volume" in command:
        volume_up()

    elif "volume down" in command or "decrease volume" in command:
        volume_down()

    elif "mute" in command:
        toggle_mute()

    elif "cancel shutdown" in command:
        cancel_shutdown()

    elif "shut down" in command or "shutdown" in command:
        if confirm_action("Are you sure you want to shut down your computer? Say yes to confirm."):
            shutdown_pc()
        else:
            speak("Okay, cancelling that.")

    elif "restart" in command:
        if confirm_action("Are you sure you want to restart your computer? Say yes to confirm."):
            restart_pc()
        else:
            speak("Okay, cancelling that.")

    elif "lock" in command:
        lock_pc()

    elif "sleep" in command:
        sleep_pc()

    elif "weather" in command:
        get_weather()

    elif "briefing" in command or "daily update" in command:
        daily_briefing()

    elif command.startswith("convert"):
        convert_units(command)

    elif "news" in command or "headlines" in command:
        read_news()

    elif "screenshot" in command:
        take_screenshot()

    elif command.startswith("find file") or command.startswith("find a file"):
        name = command.replace("find a file", "").replace("find file", "").strip()
        if not name:
            name = ask_and_listen("What's the file called?")
        if name:
            find_file(name)
        else:
            speak("Okay, never mind.")

    elif "clean" in command and "temp" in command:
        if confirm_action("This will delete temporary files. Continue?"):
            clean_temp_files()
        else:
            speak("Okay, leaving temp files alone.")

    elif "recycle bin" in command:
        if confirm_action("This will permanently delete everything in your recycle bin. Continue?"):
            empty_recycle_bin()
        else:
            speak("Okay, leaving the recycle bin as it is.")

    elif "stop" in command or "exit" in command or "quit" in command:
        speak("Goodbye! Good luck with college.")
        return False

    elif any(w in ("hi", "hello", "hey", "yo") for w in command.split()):
        speak(random.choice([
            "Hey! What can I do for you?",
            "Hi there! Ready when you are.",
            "Hello! What's up?",
        ]))

    elif "how are you" in command:
        speak("I'm running smoothly, thanks for asking! How about you?")

    elif "thank you" in command or "thanks" in command:
        speak("Anytime! That's what I'm here for.")

    elif "joke" in command:
        speak(random.choice(JOKES))

    elif "who are you" in command or "your name" in command:
        speak("I'm BeastA, your personal assistant, built to make your time more efficient.")

    elif ("made you" in command or "created you" in command or "built you" in command
          or "your father" in command or "your creator" in command or "your developer" in command):
        speak(f"I was made by {CREATOR_NAME}, my father, my creator, and a great YouTuber.")

    elif "good job" in command or "good bot" in command or "well done" in command:
        speak("Thanks! I do my best for you.")

    else:
        chat_with_beasta(command)

    return True


# ---------- MAIN LOOP ----------
if __name__ == "__main__":
    def run_beasta():
        global skip_speech, interrupted_command
        try:
            greet()
            speak(f"Just say '{WAKE_WORD}' whenever you need me, or type a command and press Enter.")

            if FLASK_AVAILABLE:
                threading.Thread(target=run_flask, daemon=True).start()
                log(f"BeastA: Chat with me from your phone at http://{get_local_ip()}:{PHONE_CHAT_PORT} (same WiFi only).")
            else:
                log("BeastA: Phone chat is unavailable. Run: py -3.13 -m pip install flask")
        except Exception:
            log_crash("startup")

        running = True
        while running:
            try:
                if not phone_command_queue.empty():
                    command = phone_command_queue.get()
                    phone_capture["active"] = True
                    phone_capture["lines"] = []
                    running = handle_command(command)
                    phone_capture["active"] = False
                    phone_reply_holder["text"] = " ".join(phone_capture["lines"]) or "Done."
                    phone_reply_event.set()
                elif not typed_command_queue.empty():
                    command = typed_command_queue.get()
                    running = handle_command(command)
                elif not mic_button_queue.empty():
                    mic_button_queue.get()
                    speak("Haan, boliye?")
                    command = listen()
                    running = handle_command(command)
                elif wait_for_wake_word():
                    speak("Haan, boliye?")
                    command = listen()
                    running = handle_command(command)
                else:
                    continue
                # If you interrupted BeastA mid-response, handle what you said right away
                while interrupted_command is not None:
                    skip_speech = False
                    new_command, interrupted_command = interrupted_command, None
                    running = handle_command(new_command)
            except Exception:
                phone_capture["active"] = False  # don't get stuck silently swallowing speech
                log_crash("a command")
                running = True  # one bad command shouldn't take the whole assistant down
        os._exit(0)  # close the app window too when BeastA says goodbye

    try:
        threading.Thread(target=run_beasta, daemon=True).start()
        orb = BeastaApp()
        orb.run()
    except Exception:
        # Running windowless means there's no console to show a crash, so write it
        # to a file instead -- check this if BeastA doesn't seem to open at all.
        import traceback
        with open(os.path.join(BASE_DIR, "beasta_error.log"), "a", encoding="utf-8") as f:
            f.write(f"\n--- {datetime.datetime.now()} ---\n")
            f.write(traceback.format_exc())
