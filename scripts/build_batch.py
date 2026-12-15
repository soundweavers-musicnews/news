"""Generic batch builder: python scripts/build_batch.py <articles.json> <illustration_map.json>
TTS (GPT-SoVITS) + hand-drawn video (compressed 720p, Lo-Fi BGM) for each scheduled article,
saving news.json incrementally."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.tts_gptsovits import _configure_v5turbo_weights, _is_api_ready, _start_gptsovits_server, synthesize_tts
from pipeline.video_handdrawn import render_handdrawn_video


def main(articles_path: str, map_path: str) -> None:
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    articles = json.loads(Path(articles_path).read_text(encoding="utf-8"))
    ill_map = json.loads(Path(map_path).read_text(encoding="utf-8"))
    data_file = ROOT / cfg["site"]["data_file"]
    media_dir = ROOT / cfg["site"]["media_dir"]
    cache_dir = ROOT / ".cache"

    existing = json.loads(data_file.read_text(encoding="utf-8")).get("items", [])
    by_id = {it["id"]: it for it in existing}

    api_url = cfg["tts"].get("api_url", "http://127.0.0.1:9880")
    proc = None
    if not _is_api_ready(api_url):
        proc = _start_gptsovits_server(cfg["tts"])
    _configure_v5turbo_weights(cfg["tts"])
    try:
        built = []
        for idx, art in enumerate(articles, 1):
            stem = f"{art['publish_at'][:10].replace('-', '')}_{art['id']}"
            wav_path = cache_dir / f"{stem}.wav"
            mp4_path = media_dir / f"{stem}.mp4"
            art["illustrations"] = [p for p in ill_map.get(art["id"], []) if Path(p).exists()]
            print(f"\n=== [{idx}/{len(articles)}] {art['publish_at'][:10]} :: {art['title_zh']} (imgs={len(art['illustrations'])}) ===", flush=True)
            if mp4_path.exists() and mp4_path.stat().st_size > 200_000:
                dur = round(float(subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(mp4_path)], text=True).strip()), 1)
                print("[skip] exists", flush=True)
            else:
                wav_out, used = synthesize_tts(art["broadcast_script"], wav_path, cfg["tts"], cache_dir, skip_tts=False)
                assert used, f"GPT-SoVITS failed for {art['id']}"
                _, dur = render_handdrawn_video(art, wav_out, mp4_path, cfg["video"])
            item = {k: v for k, v in art.items() if k != "illustrations"}
            item.update(fetched_at=datetime.now(timezone.utc).isoformat(), video_url=f"./media/{mp4_path.name}",
                        audio_url=None, video_duration=dur, tts_engine="GPT-SoVITS-v2ProPlus")
            built.append(item)
            merged = dict(by_id)
            merged.update({b["id"]: b for b in built})
            items = sorted(merged.values(), key=lambda x: x.get("publish_at") or x.get("published_at") or "", reverse=True)
            data_file.write_text(json.dumps({
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "site": {"title": cfg["site"]["title"], "subtitle": cfg["site"]["subtitle"]},
                "items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[saved] {len(items)} items", flush=True)
    finally:
        if proc is not None:
            try:
                proc.terminate()
            except Exception:
                pass
    print("\n=== BATCH COMPLETE ===", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
