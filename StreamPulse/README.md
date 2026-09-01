# ⚡ StreamPulse

> A modern, sleek, and lightweight web video player built for direct media streaming with embedded SoftSub and external subtitle support.

Hosted completely client-side on **GitHub Pages** with zero backend requirements.

---

## ✨ Features

- 🎬 **Multi-Format Support:** Plays direct video links including `.mkv`, `.mp4`, `.webm`, and `.m3u8` (HLS adaptive streaming).
- 💬 **SoftSub & Subtitle Handling:** Auto-detects embedded softsub tracks and allows loading external subtitle files (`.srt`, `.vtt`, `.ass`) via URL or local file upload.
- ⏱️ **Subtitle Sync / Offset:** Built-in subtitle delay controls to easily synchronize out-of-sync captions.
- 🔗 **Deep Linking / URL Parameters:** Share video links directly using query strings (e.g. `?source=VIDEO_URL&sub=SUB_URL`).
- 🕒 **Playback History:** Saves your recently played streams locally in your browser for quick access.
- ⌨️ **Keyboard Shortcuts:** Fast media controls (`Space` for Play/Pause, `F` for Fullscreen, `M` for Mute, `←/→` for Seeking).
- 🎨 **Minimal Dark UI:** Styled with Tailwind CSS and Artplayer.js for a distraction-free viewing experience.

---

## 🚀 Live Demo

Check out the live player on GitHub Pages:  
👉 **https://MK-Mmd.github.io/RandomWebsites/StreamPulse**

---

## 🛠️ Usage

1. Open the player.
2. Paste any direct stream link (`MKV`, `MP4`, or `M3U8`) into the URL bar.
3. (Optional) Provide an external subtitle URL or upload a local subtitle file if the video doesn't contain embedded softsubs.
4. Click **Play Video** and enjoy.

---

## 📦 Built With

- [Artplayer.js](https://artplayer.org/) - Modern HTML5 video player engine
- [Hls.js](https://github.com/video-dev/hls.js/) - HTTP Live Streaming client
- [Tailwind CSS](https://tailwindcss.com/) - Utility-first styling framework
- [Lucide Icons](https://lucide.dev/) - Clean, modern icons

---

## 📄 License

Distributed under the MIT License. Feel free to fork, customize, and use.