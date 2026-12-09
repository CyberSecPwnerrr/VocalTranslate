<div align="center">

<img src="assets/logo.png" width="112" alt="VocalTranslate logo">

# VocalTranslate

**Talk in your language. They hear theirs while you are still talking.**

[![Stars](https://img.shields.io/github/stars/cybersecpwnerrr/VocalTranslate?style=for-the-badge&logo=github&color=c8f25a&label=Stars)](https://github.com/cybersecpwnerrr/VocalTranslate/stargazers)
[![Downloads](https://img.shields.io/github/downloads/cybersecpwnerrr/VocalTranslate/total?style=for-the-badge&color=8b919c&label=Downloads)](https://github.com/cybersecpwnerrr/VocalTranslate/releases)
[![Release](https://img.shields.io/github/v/release/cybersecpwnerrr/VocalTranslate?style=for-the-badge&color=eceef1&label=Latest)](https://github.com/cybersecpwnerrr/VocalTranslate/releases/latest)
![Platform](https://img.shields.io/badge/Windows-10%20%7C%2011-0b0c0f?style=for-the-badge)
![License](https://img.shields.io/badge/License-Free%20to%20use%2C%20no%20mods-lightgrey?style=for-the-badge)

[**Download the installer**](https://github.com/cybersecpwnerrr/VocalTranslate/releases/latest) &nbsp;|&nbsp; [**Website**](https://cybersecpwnerrr.github.io/VocalTranslate/web) &nbsp;|&nbsp; [**Report a bug**](https://github.com/cybersecpwnerrr/VocalTranslate/issues)

</div>

---

## What is this?

VocalTranslate listens to your mic, works out which language you are speaking, translates it on your own PC, and says it out loud through a **virtual microphone**. Pick that mic in Discord, Teams, Zoom, OBS or a game, and everyone hears the translation in the voice you chose.

## The 10 second version

- **Just talk, never wait.** A small language model spots where your sentences end, so each one is translated and spoken while you keep going.
- **It detects the language for you.**
- **Second speaker input.** Capture Discord, a call or a video, and get their words translated into your language as subtitles and in your headphones.
- **Voice changer.** Talk normally and a Fish Audio voice of your choice says it. Auto detect or push to talk.
- **You choose what to download.** Nothing is fetched until you say so. Every model has its own Download and Remove button.
- **Fish Audio voice search** with a different voice for each language.
- **Translation runs offline.** No Google, no rate limits, no account.
- **Pick your engines:** sherpa-onnx or CTranslate2 (faster-whisper) for speech, Argos or NLLB for translation. Light, Balanced and Quality presets in one click.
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
mic -> pause based chunks -> speech to text + language -> sentence end model
    -> complete sentence -> translate -> voice -> virtual microphone
          (each stage runs in its own thread, so sentence 2 is
           being translated while sentence 1 is still being spoken)
```

You keep talking the whole time. The voice trails you by a second or two. If it ever falls too far behind, **Catch up** skips the oldest queued sentences instead of drifting further away. The live bar shows how many seconds the voice is behind.

## Second speaker, voice changer and more

| Feature | What it does |
|---|---|
| **Modern look** | Glass cards with a cursor spotlight, a slowly moving glow behind the app, animated sidebar with icons, shimmering buttons, sliding page changes, counting numbers and a dark Windows title bar. Turn it all down with Reduce motion on the System page. |
| **Home dashboard** | A setup checklist with Fix buttons, big Start button, session statistics, a summary of your current setup and shortcut tiles for every task. |
| **Guided tour** | A step by step tour opens on first launch and any time with F1. Each step can jump to the page it explains. |
| **Quick search** | Press Ctrl+K to jump to any page or run Start, Stop, Mute and more. |
| **Backup** | Export and import your settings on the System page. API keys are left out of exports. |
| **Listen page** | Captures another source (Discord, browser, a call) next to your mic. Translates it into your language, shows subtitles and can speak it in your headphones. On Windows, pick Everything you hear to capture all sound of an output device (needs pyaudiowpatch). |
| **Voice changer** | Works on its own from its own page: add your Fish Audio key and voice, press Start, hold your key and speak. Nothing is spoken while you hold. The moment you let go, the whole sentence is spoken in the new voice through the virtual mic. Or choose auto detect instead. No translation models or second speaker are needed. |
| **Voices page** | Search the Fish Audio library by name and language. Set a default voice plus a different voice for each language. |
| **Downloads page** | Pick exactly which speech models, translation models, offline voices and language packs you want. Remove them again any time. |
| **Subtitle overlay** | A small always-on-top box with the latest lines. Drag it anywhere. |
| **Shortcuts** | Global keys for push to talk, mute and stop speaking (needs pynput). |
| **Word fixes** | Teach it names and terms. They are corrected before translation. |
| **Save transcript** | One click export of the whole session to a text file. |

All settings, including your Fish Audio key and voice IDs, are saved in `config.json` inside the app's data folder.

## Engines

| Part | Options | Notes |
|---|---|---|
| **Speech to text** | Whisper on sherpa-onnx, SenseVoice on sherpa-onnx, Whisper on CTranslate2 (faster-whisper) | sherpa is light. CTranslate2 is the most accurate and can use a graphics card |
| **Translation** | Argos Translate, NLLB 600M, NLLB 1.3B (CTranslate2) | Argos is tiny and quick. NLLB reads more naturally |
| **Sentence ends** | Small language model (SaT), or punctuation rules | The model downloads once. Rules are the automatic fallback |
| **Presets** | Light, Balanced, Quality | One click on the Engines page |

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

These are conservative numbers for the default Base model. The **System** page in the app checks your PC against them. The larger models and local voices like extra memory.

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

You can also skip the pip step. When you run from source and a requirement is missing, a popup lists every missing package with its own Download button and a Download all button. Required packages must be installed to continue, optional ones can be skipped. Optional packages also show up on the Downloads page, and the app asks again when you pick an engine that needs one. The installed Windows build bundles everything, so it never shows this popup.

Build the installer yourself on Windows with `tools/build_windows.ps1` (needs Inno Setup 6).

## Quick answers

**Is it free?** The app is. Online voices have their own pricing and limits.

**Which languages?** 28 languages to translate into and 40+ to speak. Offline models for each pair download the first time you need them.

**Why is the first sentence slow?** The first run warms the models up. After that everything is local and quick.

**Does it download things on its own?** No. It lists what is missing and asks first. You can untick anything optional.

**Can I fork it or change it?** No. See the license.

## License

Free to use, free to show off, **not** free to change or fork. This is a custom license, not MIT. Read [LICENSE](LICENSE) for the full terms.

## Credits

Made by **cybersecpwnerrr** and **Xx_grandmagaming2008_xX**.

Built on sherpa-onnx, faster-whisper, CTranslate2, Argos Translate, NLLB, wtpsplit (SaT), Piper, Silero VAD and Qt.
