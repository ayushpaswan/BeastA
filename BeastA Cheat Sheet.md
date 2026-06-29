# BeastA Cheat Sheet

Your personal voice assistant — built by **Ayush Paswan**. Wake word: **"suno"**

---

## How to talk to it
- **Say "suno"** then wait for "Haan, boliye?" before giving your command
- **Tap the 🎤 button** in the app if "suno" isn't picking up
- **Type** in the box at the bottom and hit Enter / Send
- **Interrupt anything it's saying** by just saying "suno" again mid-sentence
- **From your phone**: open `http://<your-PC's-IP>:5050` on the same WiFi (BeastA shows the exact link when it starts)

---

## Basics
| Say this | What happens |
|---|---|
| "what time is it" | Tells you the time |
| "what's the date" | Tells you today's date |
| "open notepad / chrome / calculator / word / excel / powerpoint / outlook / vs code / spotify / whatsapp / task manager / settings / control panel / snipping tool / camera / zoom" | Opens that app |
| "open youtube / gmail / instagram / facebook / twitter / linkedin / github / amazon / flipkart / wikipedia" | Opens that website |
| "search for [X]" / "google [X]" / "look up [X]" | Opens a Google search |
| "what is [X]" / "who is [X]" | Quick spoken answer (Wikipedia) |
| "organize downloads" | Sorts your Downloads folder by file type (asks to confirm first) |
| "tell me a joke" | Random joke |
| "how are you" / "thank you" / "who are you" / "hi" / "hey" | Casual chat |
| Anything else it doesn't recognize | Gets a real AI-generated reply (needs a free Gemini API key — see below) |

## College
| Say this | What happens |
|---|---|
| "what's my schedule" | Reads today's classes from `schedule.txt` |
| "add deadline [task] in [N] days" | Saves an assignment deadline |
| "what are my deadlines" | Lists upcoming deadlines, soonest first |
| "take a note [anything]" | Saves a quick voice note to `notes.txt` |
| "read my notes" | Reads back your last few notes |
| "read document [filename]" | Reads a `.txt` or `.pdf` from the BeastA folder aloud |
| "daily briefing" | Weather + today's schedule + deadlines, all at once |

## Utilities
| Say this | What happens |
|---|---|
| "what's my battery" | Battery % and charging status |
| "how's my system" | Battery + CPU usage |
| "set a timer for [N] minutes" | Alerts you when it's up |
| "set an alarm for [H] [am/pm]" | Alerts you at that time |
| "volume up" / "volume down" / "mute" | Adjusts system volume |
| "shut down my computer" / "restart my computer" | Asks to confirm, then does it (15-second grace period — say "cancel shutdown" to stop it) |
| "lock my computer" | Locks your screen |
| "put my computer to sleep" | Sleeps the PC |
| "what's the weather" | Current weather for your set city |
| "calculate [X] / what is [X] plus/minus/times/divided by [Y]" | Quick math |
| "convert [N] [unit] to [unit]" | Unit or currency conversion (km↔miles, kg↔lb, °C↔°F, or any currency) |
| "what's the news" / "headlines" | Top 5 headlines |
| "take a screenshot" | Saves to a `Screenshots` folder next to beasta.py |
| "find a file called [name]" | Searches Desktop, Downloads, and Documents |
| "clean temp files" | Clears your temp folder (asks to confirm) |
| "empty the recycle bin" | Empties it (asks to confirm) |

## Just for fun
| Say this | What happens |
|---|---|
| "who made you" / "who's your father" / "who created you" | Always credits Ayush Paswan |
| "kiran" (in any sentence) | A glowing tribute, every time |
| "stop" / "exit" / "quit" | Closes BeastA |

---

## One-time setup checklist
1. Install packages:
   ```
   py -3.13 -m pip install speechrecognition pyttsx3 pyaudio wikipedia requests psutil pypdf edge-tts pygame pillow flask
   ```
2. Edit `beasta.py` and set:
   - `CITY` — your city, for weather
   - `GEMINI_API_KEY` — free key from aistudio.google.com/apikey, for real AI chat
3. Edit `schedule.txt` with your actual class times
4. Run by double-clicking **"Open BeastA.bat"**

**If something goes wrong:** run **"Debug BeastA.bat"** instead — it shows a console with error details. Check `beasta_error.log` too if the app won't open at all.

**To build a standalone .exe:** run **"Build BeastA.bat"** — installs PyInstaller and packages everything into `dist\BeastA.exe`. Copy `schedule.txt`, `deadlines.json`, and `notes.txt` into the `dist` folder afterward so your data carries over.
