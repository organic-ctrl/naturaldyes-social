"""Turn a square/portrait greeting image into a 9:16 video with gentle motion and ORIGINAL generated music
(soft pad + bell melody, no licensing). Added 25 Dec 2026 for the user's Christmas post.

  python3 tools/greeting_video.py IMAGE.jpg OUT.mp4 [seconds=15] [--snow]
"""
import sys, wave, subprocess
import numpy as np
from PIL import Image, ImageFilter

W, H, FPS = 1080, 1920, 30


def bells(path, seconds, seed=7):
    sr = 44100
    n = int(sr * seconds)
    t = np.arange(n) / sr
    out = np.zeros(n)
    rng = np.random.default_rng(seed)
    # I - vi - IV - V in C, 2 s per chord: warm pad
    chords = [[48, 55, 60, 64], [45, 52, 57, 60], [41, 48, 53, 57], [43, 50, 55, 59]]
    for i in range(int(seconds / 2) + 1):
        s0 = int(i * 2 * sr)
        seg = min(n - s0, int(3 * sr))
        if seg <= 0:
            break
        tt = np.arange(seg) / sr
        env = np.minimum(1, tt / 0.8) * np.exp(-np.maximum(0, tt - 2) * 3)
        for m in chords[i % 4]:
            f = 440 * 2 ** ((m - 69) / 12)
            out[s0:s0 + seg] += 0.035 * env * (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * 2.001 * f * tt))
    # original bell melody (pentatonic-ish, chord tones), eighth = 0.25 s
    scale = {0: [72, 76, 79, 84, 81], 1: [69, 72, 76, 81, 79], 2: [65, 69, 72, 77, 76], 3: [67, 71, 74, 79, 74]}
    step = 0.5
    for k in range(int(seconds / step)):
        if rng.random() < 0.25 and k % 4:
            continue
        note = scale[(k // 4) % 4][rng.integers(0, 5)]
        p0 = int(k * step * sr)
        pl = min(n - p0, int(1.8 * sr))
        pt = np.arange(pl) / sr
        f = 440 * 2 ** ((note - 69) / 12)
        tone = (np.sin(2 * np.pi * f * pt) * np.exp(-pt * 2.5) + 0.5 * np.sin(2 * np.pi * 2.76 * f * pt) * np.exp(-pt * 5)
                + 0.25 * np.sin(2 * np.pi * 5.4 * f * pt) * np.exp(-pt * 8))
        out[p0:p0 + pl] += 0.09 * tone
    fade = np.clip(np.minimum(t / 0.8, (seconds - t) / 1.5), 0, 1)
    out = out * fade
    out = out / (np.max(np.abs(out)) + 1e-9) * 0.6
    st = np.stack([out, np.roll(out, 400)], axis=1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


def main():
    src, out = sys.argv[1], sys.argv[2]
    seconds = float(next((a for a in sys.argv[3:] if not a.startswith("--")), 15))
    snow = "--snow" in sys.argv
    img = Image.open(src).convert("RGB")
    fg = img.resize((W, int(img.height * W / img.width)), Image.LANCZOS)
    # plain background in the image's own edge colour (a blurred copy smears logos/text)
    edge = np.asarray(img)[int(img.height * .22): int(img.height * .26), int(img.width * .05): int(img.width * .25)].reshape(-1, 3).mean(0)
    bg = Image.new("RGB", (W, H), tuple(int(c) for c in edge))
    audio = out + ".wav"
    bells(audio, seconds)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", audio, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    rng = np.random.default_rng(3)
    flakes = np.column_stack([rng.uniform(0, W, 70), rng.uniform(0, H, 70), rng.uniform(1.5, 4, 70), rng.uniform(40, 110, 70)])
    nf = int(seconds * FPS)
    yy, xx = np.mgrid[0:H, 0:W]
    for i in range(nf):
        tt = i / nf
        z = 1.0 + 0.05 * tt
        fw, fh = int(fg.width * z), int(fg.height * z)
        f2 = fg.resize((fw, fh), Image.BILINEAR)
        fr = bg.copy()
        fr.paste(f2, ((W - fw) // 2, (H - fh) // 2))
        a = np.asarray(fr).astype(np.float32)
        if snow:
            for x0, y0, r, v in flakes:
                y = (y0 + v * i / FPS) % H
                x = x0 + 12 * np.sin(i / FPS + y0)
                y1, y2, x1, x2 = int(max(0, y - 6)), int(min(H, y + 6)), int(max(0, x - 6)), int(min(W, x + 6))
                d = ((yy[y1:y2, x1:x2] - y) ** 2 + (xx[y1:y2, x1:x2] - x) ** 2) / r ** 2
                al = (np.clip(1 - d, 0, 1) * 0.7)[..., None]
                a[y1:y2, x1:x2] = a[y1:y2, x1:x2] * (1 - al) + 255 * al
        fade = min(1, i / 12, (nf - i) / 18)
        p.stdin.write((a * fade).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()
    print(out)


if __name__ == "__main__":
    main()
