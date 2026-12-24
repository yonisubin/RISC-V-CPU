"""Speaks the narration in ../script.md and records when each sentence starts.

    narrate.py OUT_DIR [scene...]      e.g. narrate.py build/video/audio 1 2 3

Writes sceneNN.wav and sceneNN.json. The json lists every sentence with its start and
end, which the animations use as cues, and it also becomes the subtitles. Needs the
Kokoro model files in $KOKORO (see README.md). Sentences are cached.
"""

import hashlib
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

SCRIPT = Path(__file__).resolve().parents[1] / "script.md"
VOICE, SPEED, RATE = "am_michael", 1.0, 24000
LEAD, GAP, PARAGRAPH, TAIL = 0.8, 0.28, 0.75, 1.4  # seconds of silence

# Words the voice would otherwise read wrongly.
SAY = {
    "RISC-V": "risk five",
    "VAX-11/780": "VAX eleven seven eighty",
    "SystemVerilog": "System Verilog",
    "RTL": "R T L",
    "IHP": "I H P",
    "NAND": "nand",
    "Exclusive-OR": "Exclusive or",
    "exclusive-OR": "exclusive or",
}


def narration(text=None):
    """{scene number: (title, [[sentence, ...] per paragraph])}"""
    text = text or SCRIPT.read_text()
    out = {}
    pattern = r"^## (\d+)\. ([^\n(]*?)(?: \([\d:]+\))?\n\n\*\*Narration\*\*\n(.*?)\*\*Picture\*\*"
    for number, title, body in re.findall(pattern, text, re.S | re.M):
        paragraphs = [" ".join(p.split()) for p in body.strip().split("\n\n")]
        out[int(number)] = (title, [re.split(r"(?<=[.?!])\s+(?=[\"A-Z])", p) for p in paragraphs])
    return out


def speak(kokoro, sentence, cache):
    import soundfile as sf

    said = sentence
    for word, spoken in SAY.items():
        said = said.replace(word, spoken)
    path = cache / (hashlib.sha1(f"{VOICE}{SPEED}{said}".encode()).hexdigest() + ".wav")
    if not path.exists():
        samples, rate = kokoro.create(said, voice=VOICE, speed=SPEED, lang="en-us")
        assert rate == RATE
        loud = np.flatnonzero(np.abs(samples) > 0.01)
        sf.write(path, samples[max(loud[0] - 600, 0) : loud[-1] + 1800], RATE)
    return sf.read(path, dtype="float32")[0]


def main():
    import soundfile as sf
    from kokoro_onnx import Kokoro

    out = Path(sys.argv[1])
    cache = out / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    models = Path(os.environ["KOKORO"])
    kokoro = Kokoro(str(models / "kokoro-v1.0.onnx"), str(models / "voices-v1.0.bin"))
    scenes = narration()
    for number in map(int, sys.argv[2:] or scenes):
        title, paragraphs = scenes[number]
        audio, marks, t = [np.zeros(int(LEAD * RATE), "float32")], [], LEAD
        for paragraph in paragraphs:
            for i, sentence in enumerate(paragraph):
                samples = speak(kokoro, sentence, cache)
                length = len(samples) / RATE
                marks.append({"text": sentence, "start": round(t, 3), "end": round(t + length, 3)})
                pause = PARAGRAPH if i == len(paragraph) - 1 else GAP
                audio += [samples, np.zeros(int(pause * RATE), "float32")]
                t += length + int(pause * RATE) / RATE
        audio.append(np.zeros(int(TAIL * RATE), "float32"))
        whole = np.concatenate(audio)
        sf.write(out / f"scene{number:02d}.wav", whole, RATE)
        info = {"title": title, "length": len(whole) / RATE, "sentences": marks}
        (out / f"scene{number:02d}.json").write_text(json.dumps(info, indent=1))
        print(f"scene {number:2d}  {info['length']:6.1f} s  {title}", flush=True)


if __name__ == "__main__":
    main()
