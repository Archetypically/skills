# The edit list

One JSON file describes a cut. Every script reads it, so picture, sound and subtitles stay together. Times are seconds in the master. Paths are relative to the JSON file.

```json
{
  "source": "../master/master.mov",
  "fps": 30,
  "faces": "faces.json",
  "look": {"gamma": 0.95, "contrast": 0.01, "saturation": 1.05},
  "clips": [
    {"id": "setup", "in": 61.2, "out": 65.0,
     "shots": [{"at": 61.2, "x": 1100, "y": 590, "zoom": 1.3}]},
    {"id": "stare", "in": 70.4, "out": 77.0,
     "shots": [{"at": 70.4},
               {"at": 73.1, "face": "ana-stare", "zoom": 4.2, "zoom_end": 4.5, "push": 0.12}],
     "fx": [{"at": 73.15, "file": "../sfx/hit.mp3", "above_voice_db": 1.5}]}
  ],
  "music": [
    {"file": "../sfx/song.mp3", "offset": 0.4, "end": "stare@73.1"},
    {"file": "../sfx/song.mp3", "offset": 48, "start": "stare@76.5", "fade_out": 0.3}
  ]
}
```

## Clips

| Key | Meaning |
| --- | --- |
| `id`, `in`, `out` | Name and source range. Cut in just before the first word and out after the reaction. |
| `shots` | Framings inside the clip. The first one starts at `in`. Leave it out for the full frame. |
| `fx` | Sound effects. |
| `slow` | 3 plays the clip at a third of the speed. |
| `gray` | `true` drains the color over the first third of a second. |
| `overlay` | `{"png": "gag.png", "from": 0.75, "fade": 0.1}`. A full-frame PNG with transparency. Times are seconds into the finished clip. Add `to` to fade it out early. |
| `voice_gain_db` | Turns this clip's voices up or down. |
| `captions` | `false` leaves the clip without subtitles. |
| `note` | Your own reminder. The scripts ignore it. |

## Shots

- `x`, `y`: the point to center, in source pixels. The default is the middle of the frame.
- `zoom`: 1 is the full frame. `zoom_end` drifts slowly to a second value.
- `face`: a track made by `faces.py --track`. The eyes sit 40% down the frame.
- `push`: seconds of quick move in from the previous framing. 0.1 to 0.16 feels like a snap. 0 is a hard jump.

## Effects

- `at`, `file`, and optional `length` and `fade` in seconds.
- `above_voice_db`: loudest moment of the effect against the talking around it. The default is 1.5.
- `duck_music_db` (14), `duck_voice_db` (0) and `duck_for` (up to 0.9 s) clear space for it.

## Music

- `start` and `end` take a clip id, or `clip@time` with a master time inside that clip. Without them a cue runs from the first frame or to the last.
- `offset` is where in the song to begin. `gain_db`, `fade_in` and `fade_out` are optional.
