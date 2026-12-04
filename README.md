<div align="center">

<img src="assets/icon.png" width="96" alt="VocalTranslate logo">

# VocalTranslate

**Speak your language. Be heard in theirs. Live.**

[![Stars](https://img.shields.io/github/stars/cybersecpwnerrr/VocalTranslate?style=for-the-badge&logo=github&color=6d5efc&label=Stars)](https://github.com/cybersecpwnerrr/VocalTranslate/stargazers)
[![Downloads](https://img.shields.io/github/downloads/cybersecpwnerrr/VocalTranslate/total?style=for-the-badge&color=22d3ee&label=Downloads)](https://github.com/cybersecpwnerrr/VocalTranslate/releases)
[![Release](https://img.shields.io/github/v/release/cybersecpwnerrr/VocalTranslate?style=for-the-badge&color=34d399&label=Latest)](https://github.com/cybersecpwnerrr/VocalTranslate/releases/latest)
![Platform](https://img.shields.io/badge/Windows-10%20%7C%2011-0d1017?style=for-the-badge)
![License](https://img.shields.io/badge/License-Free%20to%20use%2C%20no%20mods-lightgrey?style=for-the-badge)

[**Download the installer**](https://github.com/cybersecpwnerrr/VocalTranslate/releases/latest) &nbsp;|&nbsp; [**Website**](https://cybersecpwnerrr.github.io/VocalTranslate/web) &nbsp;|&nbsp; [**Report a bug**](https://github.com/cybersecpwnerrr/VocalTranslate/issues)

</div>

---

## What is this?

VocalTranslate listens to your mic, works out which language you are speaking, translates it on your own PC, and says it out loud through a **virtual microphone**. Pick that mic in Discord, Teams, Zoom, OBS or a game, and everyone hears the translation in the voice you chose.

## The 10 second version

- **Just talk.** It detects the language for you.
- **Translation runs offline.** No Google, no rate limits, no account.
- **Pick any voice:** Fish Audio, ElevenLabs, OpenAI, or a fully offline local voice.
- **Detected the wrong language?** Hit **Detect again** or pick the language yourself. One click.
- **Updates itself,** or at least tells you when a new version is out.

## Get started in 4 steps

1. Grab the installer from [Releases](https://github.com/cybersecpwnerrr/VocalTranslate/releases/latest).
2. Run it and install **anywhere you like**, on any drive.
3. Open VocalTranslate, go to **Voice**, paste your API key (or choose **Local** for no key at all).
4. Press **Start**, then pick **VocalTranslate** (Linux) or **CABLE Output** (Windows) as the microphone in your chat app.

## How it works

```
You speak -> Whisper (on your PC) -> language detected -> Argos Translate (on your PC)
          -> your chosen voice -> virtual microphone -> your call
```

Only the final sentence that gets spoken goes to your voice provider. Your raw audio never leaves your PC. The Local voice sends nothing at all.

## Voices

| Voice | Internet | Key needed | Good for |
|---|---|---|---|
| **Fish Audio** | Yes | Yes | Custom and cloned voices, fast |
| **ElevenLabs** | Yes | Yes | Very natural voices |
| **OpenAI or compatible** | Yes | Yes (not for self-hosted) | Simple setup, works with self-hosted servers |
| **Local (Piper)** | No | No | Privacy, offline use, zero cost |

## Wrong language? Fix it in one click

Every sentence shows up as a card. If the detected language is off:

- **Detect again** asks a bigger speech model for a second opinion.
- **Wrong language** lets you pick the real language. It redoes the sentence and speaks the fixed version.
- Or lock your language at the top and skip detection entirely.

## Minimum specs

| | Minimum | Recommended |
|---|---|---|
| **OS** | Windows 10 64-bit | Windows 11 64-bit |
| **CPU** | 4 threads | 6 threads or more |
| **Memory** | 8 GB | 16 GB |
| **Free disk** | 3 GB | 6 GB |
| **Internet** | First run, plus online voices | Stable connection |
| **Audio** | Any microphone | Headset |

These are conservative numbers for the default Base model. The **System** page in the app checks your PC against them. The Small model and local voices like extra memory.

## The installer

- **Choose the folder.** The app, its models and all its data stay inside the folder you pick. Nothing gets scattered across your system drive.
- **Desktop shortcut** checkbox.
- **Launch at Windows startup** checkbox.
- **Virtual audio cable** checkbox. This is a driver, so Windows puts it on the system drive no matter what.

Uninstalling removes the app and its data folder.

## Updates

On launch VocalTranslate checks GitHub for a new release and shows a banner with **Update now**. You can switch on automatic installs on the **System** page. Upcoming versions show up there too.

## Star history

[![Star history chart](https://api.star-history.com/svg?repos=cybersecpwnerrr/VocalTranslate&type=Date)](https://star-history.com/#cybersecpwnerrr/VocalTranslate&Date)

## Run from source

```
pip install -r requirements.txt
python main.py
```

Build the installer yourself on Windows with `tools/build_windows.ps1` (needs Inno Setup 6).

## Quick answers

**Is it free?** The app is. Online voices have their own pricing and limits.

**Which languages?** 28 languages to translate into and 40+ to speak. Offline models for each pair download the first time you need them.

**Why is the first sentence slow?** Models download once. After that everything is local and quick.

**Can I fork it or change it?** No. See the license.

## License

Free to use, free to show off, **not** free to change or fork. This is a custom license, not MIT. Read [LICENSE](LICENSE) for the full terms.

## Credits

Made by **cybersecpwner** and **Xx_grandmagaming2008_xX**.

Built on sherpa-onnx, Whisper, Argos Translate, Piper, Silero VAD and Qt.
