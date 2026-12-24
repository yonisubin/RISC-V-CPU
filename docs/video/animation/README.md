# Explainer video

The scenes of [the script](../script.md), drawn with [Manim](https://www.manim.community) and
narrated by a synthetic voice. Each picture waits for the words it belongs to, so changing a
sentence of the narration moves the animation with it.

| File | Contents |
| --- | --- |
| `kit.py` | Colours, shapes and the base class that follows the narration |
| `part1.py` … `part7.py` | One class per scene (`S01` … `S32`), and a title card per part |
| `narrate.py` | Reads the narration in `script.md` and records it, sentence by sentence |
| `layout.py` | Takes the counter's cells and wires out of a finished layout run |
| `counter.json` | Its result: the real counter layout shown in scenes 26, 27 and 29 |
| `core_layout.py` | Draws the processor's layout from its finished run |
| `core/` | Its result: the transparent layers of scene 30 |
| `build.py` | Renders the scenes and joins them, with chapters and subtitles |

Colours keep one meaning throughout: `lw` blue, `add` green, `addi` yellow, `bne` pink; processor
blue, memory purple, devices teal, clock and power orange; green is right, red is wrong.

## Building it

On Ubuntu 24.04:

```sh
sudo apt-get install ffmpeg fonts-cmu libcairo2-dev libpango1.0-dev
python3 -m venv ~/video && . ~/video/bin/activate
pip install manim==0.22.1 kokoro-onnx soundfile

# The voice: kokoro-v1.0.onnx and voices-v1.0.bin, from the release "model-files-v1.0" of
# https://github.com/thewh1teagle/kokoro-onnx
export KOKORO=~/kokoro

export NARRATION=~/narration
python narrate.py $NARRATION           # all scenes, or: narrate.py $NARRATION 7 12
python build.py ~/out --draft          # small and quick
python build.py ~/out                  # 1080p, 30 frames a second
```

`build.py` prints `LATE` if a picture falls behind its words. To work on one scene, name it:
`python build.py ~/out --draft S07`. Without a recording, a scene can still be previewed with
`manim -ql part3.py S07`; its timing is then estimated from the number of words.

To update `counter.json` after `make gds-smoke`:

```sh
python layout.py ../../../asic/smoke/runs/smoke \
  $RV_TOOLS/pdk/ihp-sg13g2/libs.ref/sg13g2_stdcell/lef/sg13g2_stdcell.lef
```
