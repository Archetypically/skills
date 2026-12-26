# Subtitles

## The cue file

Every line is written once, in master time, so re-cutting the edit never means re-captioning it.

```
start|end|speaker|en|es
@name|es|Dad|Papá
12.40|14.10|Ana|Is it supposed to smell like that?|¿Se supone que huela así?
14.60|15.90|-|I'm sure//it's fine.|Seguro que//está bien.
16.20|17.00|Dad?|It is not fine.|No está bien.
```

`captions.py EDIT.json CUES.txt out/cut` writes `out/cut.en.srt` and `out/cut.es.srt`. Add `--full` for the whole master. No cue crosses a cut. It lists cues too fast to read and names marked as guesses.

- Lines hold 42 characters, or 20 for Chinese, Japanese and Korean, two lines at most.
- Give the `.srt` the same base name as the video so players find it.

## Who is speaking

A name appears when the speaker changes, as `[Ana] line`. A line with no name can read as the last person named, so after one the next known speaker is named again.

To work out speakers:

1. Look at who is on screen with their mouth moving. This settles most lines.
2. For a long take, group lines by voice with a speaker embedding model. sherpa-onnx runs several. Name a few long, certain lines by eye, then compare the rest with those.
3. Trust voice alone only on lines over about a second. Short and overlapping lines are guesses.
4. Mark a guess with `?`. Use `-` when you cannot tell. In the edit this came from, a quarter of the lines stayed unnamed, and that was fine.

Check pronouns and names with the person. Do not infer them.

## Translation

- Translate from the corrected transcript with the picture in mind, and keep the joke. Write what that person would say.
- Ask or state which variety you used. Traditional Chinese for Taiwan needs Taiwan's everyday words, so converting characters from Simplified is not enough. The same goes for Spanish or Portuguese in different countries.
- List jokes that do not carry over and what you did instead.
- Text on screen, such as a one-word gag, may need a cue in the other languages.
- Suggest that a native reader skims it.

## Tracks phones can show

`mux.py` stores each language as a soft track. FFmpeg alone does not write everything the menu needs, so the script also sets:

- a full language tag, such as `zh-Hans` or `zh-Hant`, because the older three-letter code cannot tell them apart
- one shared alternate group, so picking one language turns off the other
- every track off until chosen

It then reads the file back and prints each track. That proves what is in the file. It does not prove how a given phone shows it, so ask the person to try the menu once.

Send the file itself or a link to it. Chat apps often recompress video, and that can drop the tracks. Social apps usually drop them too, so a public post needs the `.srt` uploaded separately or captions burned in.
