[![skills.sh](https://skills.sh/b/Archetypically/skills)](https://skills.sh/Archetypically/skills)

# home-video-edit

Turns a long home video into a short, funny edit for the family. An agent syncs your separate audio, builds a clean master, finds the good moments, cuts them with tight zooms on people's faces, brings the voices forward, and adds music, sound effects and subtitles you can switch on.

The timing rules come from notes on a real family video that went through three versions. The one that came up most is to let reactions linger.

## Install

```
npx skills add Archetypically/skills --skill home-video-edit
```

You also need FFmpeg 6 or newer, Python 3.10 or newer, and these packages:

```
pip install numpy scipy soundfile opencv-python-headless mediapipe sherpa-onnx
```

`mediapipe` is only for following faces and `sherpa-onnx` is only for noise removal. Each needs one model file, and the references say where to download it.

## What is inside

- `SKILL.md`: the method, from raw footage to a delivered cut and the next round of notes.
- `references/edit-list.md`: the JSON file that describes a cut, with an example.
- `references/sync-and-master.md`: how sync and clock drift are measured, and what to do when it fails.
- `references/picture.md`: framing, face zooms, color, HDR footage and text gags.
- `references/sound.md`: voice cleanup, loudness targets, choosing music and effects.
- `references/subtitles.md`: cue files, speaker names, translation, and tracks that phones can show.
- `references/scripts/`: eight command-line scripts. They take paths as arguments and work on any footage.

## What it can't do

An agent usually can't hear. The scripts measure sync, loudness and balance, and the skill has the agent tell you which moments to listen to. Subtitle tracks are written the way Apple describes them and read back from the file, but try the menu on your own phone before you send the video around.

## Credits

Nothing below is bundled. The skill points to each source.

- [FFmpeg](https://ffmpeg.org) does the decoding, encoding and loudness measurement.
- [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) by Google finds faces. Its model cards list Apache 2.0.
- [DPDFNet](https://huggingface.co/Ceva-IP/DPDFNet) by Ceva removes noise, listed as Apache 2.0, run through [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx).
- [Incompetech](https://incompetech.com/music/royalty-free/faq.html), Kevin MacLeod's music library, is the suggested music source. It is CC BY 4.0 and needs a credit.

The skill text and scripts are MIT, like the rest of this repo.
