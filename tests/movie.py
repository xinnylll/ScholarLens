"""Encode browser captures with local narration. No external material."""

from pathlib import Path
import wave, subprocess, shutil, json, sys

root = Path(".local/movie")
ffmpeg = shutil.which("ffmpeg") or next(Path(".local/video").rglob("ffmpeg*.exe"))
parts = json.loads((root / "parts.json").read_text())
cuts = Path("tests/narration.txt").read_text("utf8").strip().splitlines()
out = wave.open(str(root / "voice.wav"), "wb")
lines = ["ffconcat version 1.0"]
shutil.copyfile("C:/Windows/Fonts/segoeui.ttf", root / "ui.ttf")
shutil.copyfile("C:/Windows/Fonts/seguisb.ttf", root / "semibold.ttf")
fx = [
    "fps=24",
    "pad=1440:964:0:0:color=0x122f48",
    "drawbox=x=0:y=900:w=1440:h=3:color=0x0baf9e:t=fill",
]
doc = [
    "# ScholarLens demonstration",
    "",
    "Edited desktop capture. The three interactive studies replay saved model outputs. Chapters 07, 08, 12 and 13 use screen captures of separate live browser tests. Provider waits are shortened. Narration uses Windows Zira speech synthesis.",
    "",
]
t = 0
for idx, line in enumerate(cuts):
    name, chapter, words = line.split("|")
    doc.extend([f"## {int(t//60):02d}:{int(t%60):02d}  {chapter}", "", words, ""])
    with wave.open(str(Path(".local/audio") / (name + ".wav")), "rb") as voice:
        if not idx:
            out.setparams(voice.getparams())
        rate = voice.getframerate()
        out.writeframes(voice.readframes(voice.getnframes()))
        out.writeframes(bytes(int(0.58 * rate) * voice.getsampwidth() * voice.getnchannels()))
        duration = voice.getnframes() / rate + 0.58
    frames = parts[name]
    total = sum(w for f, w in frames)
    for f, w in frames:
        lines.extend([f"file '{f}'", f"duration {w*duration/total:.7f}"])
    label = chapter.replace("   ", "  ")
    fx.append(
        f"drawtext=fontfile=.local/movie/semibold.ttf:text='{label}':fontsize=23:fontcolor=white:x=30:y=922:enable='between(t,{t:.3f},{t+duration-.001:.3f})'"
    )
    t += duration
out.close()
fx.append(
    "drawtext=fontfile=.local/movie/ui.ttf:text='SCHOLARLENS    /    PROJECT 1':fontsize=17:fontcolor=0x9be2d7:x=w-tw-35:y=925"
)
lines.append(f"file '{f}'")
(root / "show.txt").write_text("\n".join(lines) + "\n", encoding="utf8")
Path("docs/demo.md").write_text("\n".join(doc), encoding="utf8")
print("Seconds", t, flush=True)
assert t < 300
subprocess.run(
    [
        str(ffmpeg),
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(root / "show.txt"),
        "-i",
        str(root / "voice.wav"),
        "-vf",
        ",".join(fx),
        "-c:v",
        "libx264",
        "-threads",
        "5",
        "-crf",
        "17",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        "-shortest",
        "docs/ScholarLens-Demo.mp4",
    ],
    check=True,
)
