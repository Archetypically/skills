# Sync and the master

## What the script does

`sync_audio.py` compares the camera's own sound with the separate recording.

1. It finds the rough offset from both whole files.
2. It repeats the match in windows along the take, to within a fraction of a millisecond.
3. It fits a straight line through the windows. The slope is clock drift, because two devices never run at quite the same speed.
4. It resamples the recording onto the video's clock and fills any part it missed with camera sound at a matching level.

`master.mov` holds the picture copied without re-encoding, the synced recording as audio track 1 and the camera sound as track 2. Location and phone metadata are removed. The original file still has them.

## Reading the numbers

- `peak_sharpness`: in tests, matching recordings scored 50 or more and unrelated ones about 13. Under 20 the script refuses.
- `typical_miss_ms`: under 2 is good. A single window can miss by several milliseconds because sound takes 3 ms to cross a meter and people move.
- `drift_ppm`: 10 ppm is about 16 ms over 26 minutes. Takes shorter than 5 minutes are treated as having no drift.
- A sync error over about one frame, 33 ms at 30 fps, is visible on close-ups. A clap or a slammed drawer is the best thing to check by eye.

## When it fails

- The recorder may hold several tracks. Phone voice memos can carry a second spatial track that FFmpeg cannot decode. Try `--track`.
- For a video whose camera sound is not the first track, pass `--video-track`.
- Under 6 seconds of overlap is too little to match.
- If the camera recorded no sound, find one clap in both by hand.

## Traps

- Audio encoders add a few hundredths of a second of silence at the start of a file. Splitting and rejoining files, or timing one file against another, can shift sound by one or two frames. Take every time from the master itself.
- Limiters and denoisers can delay sound. `mix.py` compensates for its limiter, and `check.py` measures the result.
- Rejoining lossless parts: write `file 'part0.mov'` lines to a text file, then `ffmpeg -f concat -safe 0 -i list.txt -map 0 -c copy full.mov`.

## Without a separate recording

Use the original video as the master. Pass `--camera-track 0` to `check.py`.
