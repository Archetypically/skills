# Picture

## Face zooms

Get Google's Face Landmarker model, `face_landmarker.task`, from the [MediaPipe guide](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker). On a Linux server, MediaPipe also needs the system packages `libegl1` and `libgles2`.

1. `faces.py MASTER --model face_landmarker.task --at 73.1 --picture look.jpg` lists the faces and suggests a close-up zoom. Open the picture and pick the person. It sometimes marks a hand.
2. `faces.py MASTER --model face_landmarker.task --track ana-stare 73.0 77.0 1214 519 --out faces.json` follows that face. Track from a moment when the face is visible.
3. Use the name as `face` in a shot.

What to aim for:

- **Size:** a face about 35 to 45% of the picture height is a proper close-up. In 1080p with people across a kitchen, that was a zoom of 4 to 5.
- **Softness:** a zoom of 4 on 1080p uses 480 by 270 real pixels. The renderer sharpens a little, and it will still look slightly soft. In the cut this came from, nobody minded the softness, but several holds were too short.
- **Edges:** a face near the edge of the source cannot be centered. Use a lower zoom, or leave before the person walks to the edge.
- **Lost faces:** the tracker loses people who turn away. If it warns, check the middle of the shot, or give the shot a fixed `x` and `y`.
- **Holds:** `render.py` prints how long each reaction is held and flags the ones under 2.5 seconds. The number is a starting guess from viewer notes. The real test is whether the expression has finished.

Vary the ordinary framing too. A change from 1.3 to 1.6 on a new line keeps a fixed camera from feeling like security footage.

## Color

Correct, do not style. Indoor phone footage is usually a little yellow and flat. `look` takes `red`, `green`, `blue`, `gamma` (under 1 brightens), `contrast` (0 to 0.03) and `saturation`. Compare a frame before and after, and check skin first.

## HDR footage

`render.py` refuses HDR, because its colors would come out gray. Many phones record HDR by default. Convert once, then use the result as the video from step 1:

```
ffmpeg -i in.mov -map 0:v:0 -map 0:a? -vf "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p" -c:v libx264 -crf 14 -preset slow -c:a copy sdr.mov
```

This needs an FFmpeg built with zimg. It was tested on a generated clip only, and it comes out a little dark, so compare a frame with the original on a phone and lift `gamma` if needed.

## Text gags

Make a transparent PNG the size of the video with Pillow or any drawing tool, and use it as `overlay`. For the game-over gag, take the second after the roast lands, set `slow` to 3, `gray` to true, and bring the word in at 0.75 seconds. Lower `voice_gain_db` by about 14. Check the font's license.

## Speed

There is no graphics card in most sandboxes. Four cores rendered 25 seconds of 1080p edit in about 67 seconds. Use `--draft` until the cut is settled.
