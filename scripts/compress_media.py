"""Re-encode every site/media/*.mp4 to compressed 720p (720x1280), overwriting in place."""
import subprocess, sys
from pathlib import Path
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
media = Path(r"d:\AInews\site\media")
before = after = 0
for i, p in enumerate(sorted(media.glob("*.mp4")), 1):
    tmp = p.with_suffix(".tmp.mp4")
    b = p.stat().st_size
    cmd = [ff, "-y", "-i", str(p), "-vf", "scale=720:1280:flags=lanczos",
           "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-maxrate", "700k", "-bufsize", "1400k",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-ac", "1",
           "-movflags", "+faststart", str(tmp)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not tmp.exists() or tmp.stat().st_size < 100_000:
        print("FAIL", p.name, r.stderr[-200:], flush=True); tmp.unlink(missing_ok=True); continue
    a = tmp.stat().st_size
    if a < b:
        tmp.replace(p); before += b; after += a
    else:
        tmp.unlink(); before += b; after += b
    print(f"[{i}] {p.name}: {b/1e6:.2f} -> {min(a,b)/1e6:.2f} MB", flush=True)
print(f"TOTAL {before/1e6:.1f} -> {after/1e6:.1f} MB", flush=True)
