---
name: home-video-edit
description: "Cuts a long home video into a short, funny family edit with FFmpeg and Python. Syncs separately recorded audio, builds a clean master, picks the moments, holds face zooms on reactions, brings voices forward, mixes music and meme sounds, adds selectable subtitles with speaker names, and re-cuts from notes. Use when someone hands over raw family, holiday, cooking or vlog footage and asks for an edit, a highlight cut, snippets, captions, clearer voices, or changes to an earlier cut made this way."
---

# Home video edit

The goal is a video the family wants to watch twice. It should look like a person with good timing cut it. The people are the show, and every effect is there to help one of them land a moment.

Two kinds of rules follow. **Measured** ones have a number, and a script checks it. **Taste** ones are judgment, mostly from notes a family gave on a real cut. The person's own notes always beat them.

## Before you cut

- Read the ask and list each request in the person's words. Tick them off before you deliver.
- Ask only what changes the edit and what you cannot see: who it is for, and any sound or song they have in mind. Otherwise pick defaults and say which. Good ones are the shape they filmed in, 30 fps, and a length set by the good moments.
- Say early that you cannot hear, if you cannot. You can measure sound and read a transcript. Someone else has to listen.
- Keep originals untouched. Work in a project folder with `master/`, `edits/`, `sfx/` and `notes.md`.

## The method

Scripts are in `references/scripts/`. Run any of them with `--help`.

### 1. Build a clean master first

Everything is cut from one synced master, so later snippets and versions never repeat this work.

- Separate audio recording: `sync_audio.py VIDEO RECORDING master/`. It finds the offset and the clock drift and writes `master.mov` with the picture untouched. Read `references/sync-and-master.md` when it warns or refuses.
- Camera sound only: the original file is the master.
- HDR phone footage: convert it as `references/picture.md` shows.

All times from here on are seconds in the master.

### 2. Find the moments

- Transcribe with word times. Any speech model that gives them works, such as Parakeet through sherpa-onnx. Then read the whole transcript, and look at frames across the whole take, because the best reactions are often silent.
- Fix words that make no sense in context, such as "flower" for "flour" in a recipe. Compare a second speech pass where a line is unclear. Mark what is still a guess. Never tidy how people talk or invent a joke.
- Keep what is funny, interactive or interesting. Everything else is dead time.
- Find the centerpiece, the moment people will retell, and build around it.
- Write down good moments you leave out, with times. You will offer them later.

### 3. Write the edit list

One JSON file holds every cut, zoom, sound and music cue. The format is in `references/edit-list.md`. Work through these taste rules clip by clip:

- **Hard cuts.** Cut dead time out cleanly. No wipes, no fades between clips.
- **A joke needs its setup.** Show the line to yourself as a stranger. If it needs the ten seconds before it to be funny, include them, trimmed. Missing context was a repeated note.
- **Zoom on faces for reactions, and go tight.** Frame the eyes with `faces.py`. A zoom that stops at the waist reads as timid. Zoom on real reactions only, since a zoom on every line stops meaning anything.
- **Let reactions linger.** This note came back twice, the second time on the approved cut. Hold until the expression has finished changing, then a beat more. Start at 3 seconds for a main reaction and treat 2.5 as short. That cut held them for 1.3 to 3.4 seconds, and some still felt rushed. Use the real footage that follows, not a freeze frame. A slightly soft picture is fine.
- **One big text gag at most**, such as a "Wasted" screen on a roast. Zero is fine. Keep other gags away from it.
- **Meme sounds on real reactions**, a few in the whole edit. Save the loudest one for the biggest moment and use it once.
- **Let the music leave.** Stop it dead for an awkward pause or a disaster, and bring it back on the next clip.
- **A light hand.** Mild color correction, no filters, no stock transitions, no captions animated word by word. If a viewer would notice the editing before the people, take it out.
- Keep the story in time order unless a cold open earns its place.

### 4. Voices and mix

- `clean_voice.py` makes one voice file for the whole master, or for a part of it. It keeps some of the original sound and restores laughter that noise removal ate.
- `mix.py` evens out the clips, ducks the music and sets each effect against the talking around it.
- Measured targets: music 17 dB under talking, effects 1 to 2 dB over it, about -14.5 LUFS overall. Effects at 8 to 9 dB over talking were called too loud.
- Read `references/sound.md` before changing the targets or choosing sounds.

### 5. Render, then look

1. `render.py EDIT.json work/ --draft` for a fast half-size pass.
2. Look at every face zoom at full size: `render.py EDIT.json work/ --only clip-id`, then pull frames from its start, middle and end. Check the right person is framed, for the whole hold.
3. Render in full. It caches clips, so a changed clip is the only one that renders again.

### 6. Subtitles, when wanted

`captions.py` builds one `.srt` per language from a cue file in master time, and `mux.py` adds them as tracks the viewer can switch on. Read `references/subtitles.md` for speaker names, translation and what phones need. Defaults:

- Soft tracks, all off, plus the `.srt` files beside the video. Burn them in only when asked.
- `[Name] line` whenever the speaker changes. Show no name when you are unsure, and never guess silently.
- Translate the joke, not the words, in the everyday language of the people who will read it.

### 7. Check and deliver

- `mux.py` writes the full copy and, with `--max-mb 100`, a smaller one for sending.
- `check.py` compares sound and picture with the master, reads loudness and makes a contact sheet. Look at the sheet yourself.
- For family only, leave credits off the screen. Keep the music credit in the file with `--comment` and in your notes, because a public post needs it.

Deliver with a short message that says:

1. Which file to send, and its length and size.
2. What to listen to, with times: each effect, crowded laughter, anyone far from the microphone.
3. What is a guess, with times: unclear lines, uncertain names, translated jokes.
4. What you did not test, such as the subtitle menu on a real phone.

### 8. Take notes and go again

- Gather all the notes before a full render. Ask "anything else?" once if they seem mid-thought.
- Keep every delivered version. Name the next one `v2`, `v3`.
- Apply a note everywhere it fits. "This zoom is too short" means check all of them.
- Offer up to five moments you left out, each with its time and one line on why it is funny. Add only the ones they pick.
- Subtitle and name fixes need no new picture. Rerun `captions.py` and `mux.py`.
- Leave `notes.md` good enough for someone else to rebuild the cut: the commands, the sources, the guesses and the open questions.

## Privacy

Home video shows people at home, often children. Strip location data (the scripts do). Keep footage, transcripts and names out of public repos, issues and logs. Do not post, upload or share the result anywhere the person did not name.
