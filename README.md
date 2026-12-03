# Learning Vault Bot

**Send it a video, article or screenshot on Telegram. Get back study notes, saved to a Git repo you can search later.**

I save a lot of tutorials and posts and never find them again. This bot turns each one into a structured note the moment I send it, so I can come back to it when I'm making a decision.

![The workflow in n8n](workflow-canvas.jpg)

## What you can send it

| You send | What happens |
|---|---|
| A Facebook video/Reel or YouTube link | Transcript → notes. Screen-recording videos also get their on-screen content read from frames. |
| An article link | The page text is extracted → notes |
| Screenshots of a post | Text is read from the images. A Telegram album becomes **one** note, not one per photo. |
| A pasted transcript or a .txt/.md/.srt/.vtt file | Notes straight from the text |

Anything you type alongside becomes a "Why I saved this" section. Each note is saved as `learning/notes/YYYY-MM-DD-slug.md`, with one line added to `learning/INDEX.md`.

## How it gets the text, cheapest first

1. **YouTube:** official captions (via Supadata).
2. **Any video:** download the audio and transcribe it with **self-hosted faster-whisper** on the same VPS. Free.
3. **Fallback:** OpenAI Whisper, only if the free path fails or comes back empty.

For screen-recording videos, a cheap Claude Haiku check decides SCREEN or TALK. Screen videos go to a small frames service ([`sidecar/frames_server.py`](sidecar/frames_server.py)) that pulls up to 15 frames (at scene changes, plus evenly spaced ones), and Claude reads them. If any part of that fails, the note is still saved from the audio alone.

## Design choices worth noting

- **No duplicates.** Every link is checked against a data table before any paid step runs.
- **Safe concurrent saves.** The index file is written with the exact version that was read. If two saves collide (HTTP 409), it re-reads and retries, up to 5 times, then warns me instead of overwriting.
- **Guarded inputs.** Only allowlisted video sites reach the download sidecars, and the article fetcher has an SSRF guard so it can't be pointed at internal addresses.
- **Honest notes.** The prompt separates claims from caveats (promotional or unverified claims are flagged) and only writes "Applies to" lines against a list of my current projects.
- **A second entry point.** Other workflows can hand it a link (for example, a group-chat watcher that spots a useful video).
- **Fails loudly.** Empty transcripts, failed downloads and failed saves each send a specific Telegram message instead of saving nothing silently.

## What's in this repo

| Path | What it is |
|---|---|
| [`n8n/video-to-learning-vault.workflow.json`](n8n/video-to-learning-vault.workflow.json) | The live workflow, 70 nodes |
| [`sidecar/frames_server.py`](sidecar/frames_server.py) | The frames service (Python, yt-dlp + ffmpeg) |

The workflow is an export of the live one. Credential IDs, the n8n host, chat IDs, data table IDs and repo names were replaced with `YOUR_...` placeholders, and my own project list in the prompt was replaced with a blank to fill in.

## Running your own copy

1. Import the workflow into n8n and connect Telegram, Anthropic, OpenAI, GitHub and (optionally) Supadata credentials.
2. Run the sidecars on the same Docker network as n8n: a yt-dlp download service, faster-whisper (`/asr`), and the frames service.
3. Create the data tables the workflow uses (dedupe index and screenshot parts) and replace the `YOUR_...` placeholders.
4. Fill in your own project list at the end of the **Structure Learning Note** prompt.

## Stack

n8n (self-hosted on a Hostinger VPS, Docker) · Telegram Bot API · Claude (notes, screenshots, frames) · faster-whisper · OpenAI Whisper (fallback) · yt-dlp · ffmpeg · GitHub API.

---

Built and run by **Sel Ballesteros**, automation and backend engineer. [selballesteros.com](https://selballesteros.com)
