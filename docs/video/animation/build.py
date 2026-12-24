"""Render every scene and join them into one video.

    build.py OUT_DIR [--draft] [scenes ...]

Needs the narration in $NARRATION (see narrate.py). Finished clips are kept in
OUT_DIR/clips and rendered again only when their source or narration changes.
With scene names, such as S07 or Part3, only those clips are rendered.
OUT_DIR gets video.mp4, with chapters, and video.srt.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).parent
AUDIO = Path(os.environ["NARRATION"])
RATE = 24000


def clips():
    """(source file, scene class) in playing order."""
    for n in range(1, 8):
        for name in re.findall(r"^class (Part\d|S\d\d)\(", (HERE / f"part{n}.py").read_text(), re.M):
            yield f"part{n}.py", name


def narration(name, kind):
    return AUDIO / f"scene{name[1:]}.{kind}" if name[0] == "S" else None


def key(source, name, draft):
    h = hashlib.sha256(str(draft).encode())
    text = (HERE / source).read_text()
    own = re.search(rf"^class {name}\(.*?(?=^class |\Z)", text, re.M | re.S).group()
    shared = re.sub(r"^class (S\d\d|Part\d)\(.*?(?=^class |^def |\Z)", "", text, flags=re.M | re.S)
    for part in (own, shared, (HERE / "kit.py").read_text(), (HERE / "counter.json").read_text() if "6" in source else ""):
        h.update(part.encode())
    if name == "S30":
        for picture in sorted((HERE / "core").glob("*.png")):
            h.update(picture.read_bytes())
    if name[0] == "S":
        h.update(narration(name, "json").read_bytes())
    return h.hexdigest()[:16]


def render(job):
    source, name, out, draft = job
    clip = out / "clips" / f"{name}-{key(source, name, draft)}.mp4"
    if not clip.exists():
        size = ["-r", "640,360", "--fps", "10"] if draft else ["-r", "1920,1080", "--fps", "30"]
        media = out / "media" / name
        cmd = [sys.executable, "-m", "manim", "-v", "WARNING", "--progress_bar", "none", "--disable_caching", *size, "--media_dir", str(media), "-o", name, source, name]
        r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
        made = [p for p in media.rglob(f"{name}.mp4") if "partial" not in str(p)]
        late = re.findall(r"LATE.*", r.stdout)
        if r.returncode or not made:
            sys.exit(f"{name} failed\n{r.stdout[-2000:]}{r.stderr[-3000:]}")
        for old in clip.parent.glob(f"{name}-*.mp4"):
            old.unlink()
        made[0].replace(clip)
        print(name, *late, flush=True)
    return clip


def seconds(clip):
    q = ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=nb_frames,r_frame_rate", "-of", "json", str(clip)]
    s = json.loads(subprocess.check_output(q))["streams"][0]
    a, b = map(int, s["r_frame_rate"].split("/"))
    return int(s["nb_frames"]) * b / a


def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def split(text, limit=84):
    """Pieces of a sentence short enough for a subtitle, cut at punctuation if possible."""
    if len(text) <= limit:
        return [text]
    mid = len(text) / 2
    marks = [m.end() for m in re.finditer(r"[,:;] ", text)] or [m.end() for m in re.finditer(" ", text)]
    near = [m for m in marks if abs(m - mid) < len(text) / 4] or [m.end() for m in re.finditer(" ", text)]
    cut = min(near, key=lambda m: abs(m - mid))
    return split(text[:cut].strip()) + split(text[cut:].strip())


def join(names, files, out):
    t, audio, subs, chapters = 0.0, [], [], [";FFMETADATA1"]
    for name, clip in zip(names, files):
        length = seconds(clip)
        samples = np.zeros(round((t + length) * RATE) - round(t * RATE), "float32")
        title = None
        if name[0] == "S":
            info = json.loads(narration(name, "json").read_text())
            title = info["title"]
            voice, rate = sf.read(narration(name, "wav"), dtype="float32")
            assert rate == RATE
            n = min(len(voice), len(samples))
            samples[:n] = voice[:n]
            for s in info["sentences"]:
                pieces, at = split(s["text"]), t + s["start"]
                per = (s["end"] - s["start"]) / sum(map(len, pieces))
                for p in pieces:
                    subs.append((at, at + per * len(p), p))
                    at += per * len(p)
        if title:
            chapters.append(f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={round(t * 1000)}\nEND={round((t + length) * 1000)}\ntitle={title}")
        audio.append(samples)
        t += length
    sf.write(out / "voice.wav", np.concatenate(audio), RATE)
    (out / "video.srt").write_text("".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{x}\n\n" for i, (a, b, x) in enumerate(subs, 1)))
    (out / "chapters.txt").write_text("\n".join(chapters) + "\n")
    # A clip's own sound is a little longer than its picture; without the durations
    # those gaps add up and the picture falls behind the voice.
    (out / "list.txt").write_text("".join(f"file '{f.resolve()}'\nduration {seconds(f):.6f}\n" for f in files))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", out / "list.txt", "-i", out / "voice.wav", "-i", out / "chapters.txt",
                    "-map", "0:v", "-map", "1:a", "-map_metadata", "2", "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "48000", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out / "video.mp4"], check=True)
    print(f"{out / 'video.mp4'}: {int(t // 60)} min {t % 60:.0f} s")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("out", type=Path)
    p.add_argument("scenes", nargs="*")
    p.add_argument("--draft", action="store_true", help="small and fast")
    p.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    a = p.parse_args()
    (a.out / "clips").mkdir(parents=True, exist_ok=True)
    todo = [(s, n) for s, n in clips() if not a.scenes or n in a.scenes]
    with ThreadPoolExecutor(a.jobs) as pool:
        files = list(pool.map(render, [(s, n, a.out, a.draft) for s, n in todo]))
    if not a.scenes:
        join([n for _, n in todo], files, a.out)


if __name__ == "__main__":
    main()
