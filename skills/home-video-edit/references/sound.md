# Sound

## Voices

`clean_voice.py` does this:

1. A speech model removes room noise.
2. About 18% of the original goes back in, so voices do not turn thin or watery. Change it with `--keep`.
3. Where the original is loud and the cleaned version is not, that is usually laughter the model removed, so the original comes back there.
4. A slow leveler lifts people who stood far from the microphone.

The model is `dpdfnet2_48khz_hr.onnx`, described in the [sherpa-onnx docs](https://k2-fsa.github.io/sherpa/onnx/speech-enhancement/index.html). To use another denoiser, run it on the full master sound and pass the result as `--denoised`.

Always start from the master. Cleaning a cleaned file stacks the damage.

## Levels

| What | Target | Where it comes from |
| --- | --- | --- |
| Music under talking | 17 dB below | Measured on the approved cut |
| Music with nobody talking | about 11 dB below talking | Measured on the approved cut |
| Effect at its loudest | 1 to 2 dB above the talking around it | Approved. 8 to 9 dB was too loud |
| Whole mix | about -14.5 LUFS, peaks near -1 dB | Common level for phones and web video |

Levels use the broadcast loudness weighting in 0.4 second windows, so they follow what ears notice better than peak meters do. They are still not ears.

## Music

- A light comic instrumental suits kitchen chaos. Kevin MacLeod's [Incompetech](https://incompetech.com/music/royalty-free/faq.html) library is CC BY 4.0. The credit is `"Title" Kevin MacLeod (incompetech.com), Licensed under Creative Commons: By Attribution 4.0, https://creativecommons.org/licenses/by/4.0/`.
- If the person names a song, use that one. Say when its license would block a public post.
- Start the song on a strong beat, and cut it on the punchline.

## Effects

- When someone asks for "the" sound from a trend, find out which one. Offer two named candidates or ask for a clip that has it. Do not substitute one you synthesized without saying so.
- Many soundboard sites block automated downloads. Ask the person to download the file and send it.
- Look at where a viral sound came from. Leave out recordings of real people being hurt, and say why.
- Use a real recording for a laugh track. CC0 ones exist. Start it right after the line and fade it under the next one.
- For an effect that includes a scream or a voice, set `duck_voice_db` to 30 so it has the moment to itself.
- Write down the source and license of every sound in your notes.
