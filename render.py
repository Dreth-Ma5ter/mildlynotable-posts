"""Minimalist solid-color post & profile picture generator for @mildlynotable."""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
FACTS_PATH = BASE_DIR / "facts.json"
POSTS_DIR = BASE_DIR / "posts"
REELS_DIR = BASE_DIR / "reels"
MUSIC_DIR = BASE_DIR / "music"
ASSETS_DIR = BASE_DIR / "assets"
PS_RENDERER = BASE_DIR / "render_card.ps1"
IST = timezone(timedelta(hours=5, minutes=30))


def pick_custom_music(fact_id: int) -> Path | None:
    if not MUSIC_DIR.exists():
        return None
    tracks = sorted(
        p for p in MUSIC_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in {".mp3", ".wav", ".m4a", ".aac"}
    )
    if not tracks:
        return None
    return tracks[(fact_id - 1) % len(tracks)]

# Curated flat solid-color palettes (Swiss editorial aesthetic, zero gradients)
PALETTES = [
    {
        "name": "Warm Paper",
        "bg": "#F4F1EA",
        "text": "#141413",
        "accent": "#D95D39",
        "muted": "#6B675E",
        "pill_bg": "#E7E2D6",
        "pill_text": "#141413",
        "rule": "#D8D2C5",
    },
    {
        "name": "Ink & Lime",
        "bg": "#141517",
        "text": "#F5F4F0",
        "accent": "#C8FF3D",
        "muted": "#9397A0",
        "pill_bg": "#222429",
        "pill_text": "#C8FF3D",
        "rule": "#2A2D34",
    },
    {
        "name": "Sage Editorial",
        "bg": "#DCE4D5",
        "text": "#17241C",
        "accent": "#2C5E3B",
        "muted": "#516356",
        "pill_bg": "#CCD7C3",
        "pill_text": "#17241C",
        "rule": "#C0CCB6",
    },
    {
        "name": "Deep Cobalt",
        "bg": "#1536A0",
        "text": "#F7F7F4",
        "accent": "#FFD23F",
        "muted": "#B8C7F0",
        "pill_bg": "#10297C",
        "pill_text": "#FFD23F",
        "rule": "#2A4BB8",
    },
    {
        "name": "Terracotta",
        "bg": "#C75A3A",
        "text": "#FAF7F2",
        "accent": "#161615",
        "muted": "#F2D4CA",
        "pill_bg": "#B04C2E",
        "pill_text": "#FAF7F2",
        "rule": "#D66E4F",
    },
    {
        "name": "Butter Cream",
        "bg": "#F2E6B1",
        "text": "#191815",
        "accent": "#26406E",
        "muted": "#69624B",
        "pill_bg": "#E5D79B",
        "pill_text": "#191815",
        "rule": "#D8CA8C",
    },
    {
        "name": "Slate Stone",
        "bg": "#232931",
        "text": "#F2F4F7",
        "accent": "#4ECCA3",
        "muted": "#9BA4B0",
        "pill_bg": "#2E3640",
        "pill_text": "#4ECCA3",
        "rule": "#36404D",
    },
    {
        "name": "Forest Ink",
        "bg": "#152B20",
        "text": "#F3F4EE",
        "accent": "#E9B44C",
        "muted": "#9BB1A4",
        "pill_bg": "#1E3B2D",
        "pill_text": "#E9B44C",
        "rule": "#264938",
    },
]


def run_ps_renderer(spec: dict) -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        spec_path = Path(tmp_dir) / "spec.json"
        spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        cmd = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(PS_RENDERER),
            "-SpecPath",
            str(spec_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise RuntimeError(
                f"Renderer failed (code {result.returncode}): {result.stderr or result.stdout}"
            )


def load_facts() -> list[dict]:
    return json.loads(FACTS_PATH.read_text(encoding="utf-8"))


def save_facts(facts: list[dict]) -> None:
    FACTS_PATH.write_text(json.dumps(facts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def generate_profile() -> Path:
    out = ASSETS_DIR / "profile_picture.png"
    spec = {
        "mode": "profile",
        "width": 1024,
        "height": 1024,
        "output_path": str(out),
        "bg": "#141517",
        "text": "#F4F1EA",
        "accent": "#D95D39",
        "muted": "#8F939B",
    }
    run_ps_renderer(spec)
    return out


def choose_font_size(fact_text: str) -> int:
    length = len(fact_text)
    if length <= 70:
        return 70
    if length <= 105:
        return 60
    if length <= 140:
        return 54
    return 48


def select_fact(facts: list[dict], fact_id: int | None) -> dict:
    if fact_id is not None:
        for f in facts:
            if f["id"] == fact_id:
                return f
        raise ValueError(f"Fact id {fact_id} not found.")

    unposted = [f for f in facts if not f.get("posted")]
    if not unposted:
        raise RuntimeError("All facts in facts.json have already been posted. Add more facts first.")

    # Mon-Fri (5 days/week): GAMING; Sat-Sun (2 days/week): other topics.
    want_gaming = datetime.now(IST).weekday() < 5
    preferred = [
        f
        for f in unposted
        if (f.get("category", "").upper() == "GAMING") == want_gaming
    ]
    return preferred[0] if preferred else unposted[0]


def generate_post(fact_id: int | None = None, mark_posted: bool = False) -> dict:
    facts = load_facts()
    target = select_fact(facts, fact_id)

    palette = PALETTES[(target["id"] - 1) % len(PALETTES)]
    out_path = POSTS_DIR / f"fact_{target['id']:03d}.png"

    spec = {
        "mode": "post",
        "width": 1080,
        "height": 1350,
        "output_path": str(out_path),
        "category": target.get("category", "TRIVIA").upper(),
        "fact_num": f"NO. {target['id']:03d}",
        "fact": target["fact"],
        "note": target.get("note", ""),
        "fact_font_size": choose_font_size(target["fact"]),
        **palette,
    }
    run_ps_renderer(spec)

    if mark_posted:
        target["posted"] = True
        target["posted_at"] = datetime.now(timezone.utc).isoformat()
        target["media_type"] = "image"
    target["image_path"] = str(out_path)
    save_facts(facts)

    rel_path = f"posts/fact_{target['id']:03d}.png"
    public_url = f"https://raw.githubusercontent.com/Dreth-Ma5ter/mildlynotable-posts/main/{rel_path}"

    return {
        "id": target["id"],
        "category": target["category"],
        "palette": palette["name"],
        "media_type": "image",
        "image_path": str(out_path),
        "rel_path": rel_path,
        "public_url": public_url,
        "caption": target["caption"],
        "posted": target["posted"],
    }


def generate_reel(fact_id: int | None = None, mark_posted: bool = False) -> dict:
    import imageio_ffmpeg
    import music_gen

    facts = load_facts()
    target = select_fact(facts, fact_id)
    palette = PALETTES[(target["id"] - 1) % len(PALETTES)]
    REELS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REELS_DIR / f"reel_{target['id']:03d}.mp4"

    base_spec = {
        "mode": "reel_stage",
        "width": 1080,
        "height": 1920,
        "category": target.get("category", "TRIVIA").upper(),
        "fact_num": f"NO. {target['id']:03d}",
        "fact": target["fact"],
        "note": target.get("note", ""),
        "fact_font_size": choose_font_size(target["fact"]),
        **palette,
    }

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        s1, s2, s3 = tmp / "s1.png", tmp / "s2.png", tmp / "s3.png"
        audio_m4a = tmp / "bg.m4a"
        run_ps_renderer({**base_spec, "output_path": str(s1), "show_fact": False, "show_note": False})
        run_ps_renderer({**base_spec, "output_path": str(s2), "show_fact": True, "show_note": False})
        run_ps_renderer({**base_spec, "output_path": str(s3), "show_fact": True, "show_note": True})

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        music_gen.prepare_audio_m4a(
            ffmpeg_exe=ffmpeg,
            out_m4a=audio_m4a,
            duration=7.30,
            variant=(target["id"] - 1),
            custom_track=pick_custom_music(target["id"]),
        )
        # 1.2s intro + 3.4s fact + 3.4s fact+note, with 0.35s crossfades -> 7.3s smooth 1080x1920 Reel
        filter_complex = (
            "[0:v][1:v]xfade=transition=fade:duration=0.35:offset=0.95[v01];"
            "[v01][2:v]xfade=transition=fade:duration=0.35:offset=4.00,format=yuv420p[vout]"
        )
        cmd = [
            ffmpeg,
            "-y",
            "-loop", "1", "-t", "1.30", "-i", str(s1),
            "-loop", "1", "-t", "3.40", "-i", str(s2),
            "-loop", "1", "-t", "3.30", "-i", str(s3),
            "-i", str(audio_m4a),
            "-filter_complex", filter_complex,
            "-map", "[vout]",
            "-map", "3:a",
            "-c:v", "libx264",
            "-r", "30",
            "-crf", "20",
            "-preset", "medium",
            "-c:a", "copy",
            "-movflags", "+faststart",
            "-shortest",
            str(out_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not out_path.exists():
            raise RuntimeError(f"ffmpeg failed (code {res.returncode}): {res.stderr}")

    if mark_posted:
        target["posted"] = True
        target["posted_at"] = datetime.now(timezone.utc).isoformat()
        target["media_type"] = "reel"
    target["reel_path"] = str(out_path)
    save_facts(facts)

    rel_path = f"reels/reel_{target['id']:03d}.mp4"
    public_url = f"https://raw.githubusercontent.com/Dreth-Ma5ter/mildlynotable-posts/main/{rel_path}"

    return {
        "id": target["id"],
        "category": target["category"],
        "palette": palette["name"],
        "media_type": "reel",
        "reel_path": str(out_path),
        "rel_path": rel_path,
        "public_url": public_url,
        "caption": target["caption"],
        "posted": target["posted"],
    }


def remux_reel_music(fact_id: int) -> Path:
    """Fast-mux royalty-free background music onto an already rendered Reel without re-encoding video."""
    import imageio_ffmpeg
    import music_gen

    reel_path = REELS_DIR / f"reel_{fact_id:03d}.mp4"
    if not reel_path.exists():
        raise FileNotFoundError(f"Missing Reel file: {reel_path}")

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        audio_m4a = tmp / "bg.m4a"
        tmp_mp4 = tmp / "out.mp4"
        music_gen.prepare_audio_m4a(
            ffmpeg_exe=ffmpeg,
            out_m4a=audio_m4a,
            duration=7.30,
            variant=(fact_id - 1),
            custom_track=pick_custom_music(fact_id),
        )
        cmd = [
            ffmpeg, "-y",
            "-i", str(reel_path),
            "-i", str(audio_m4a),
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "copy",
            "-movflags", "+faststart",
            "-shortest",
            str(tmp_mp4),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not tmp_mp4.exists():
            raise RuntimeError(f"Remux failed for {reel_path.name}: {res.stderr}")
        reel_path.write_bytes(tmp_mp4.read_bytes())
    return reel_path


def push_to_github(rel_path: str, commit_msg: str) -> None:
    subprocess.run(["git", "-C", str(BASE_DIR), "add", rel_path, "facts.json"], check=True)
    status = subprocess.run(
        ["git", "-C", str(BASE_DIR), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    )
    if status.stdout.strip():
        subprocess.run(
            ["git", "-C", str(BASE_DIR), "commit", "-m", commit_msg],
            check=True,
        )
        subprocess.run(["git", "-C", str(BASE_DIR), "push", "origin", "main"], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate @mildlynotable.daily visuals.")
    parser.add_argument("--profile", action="store_true", help="Render the 1024x1024 profile picture.")
    parser.add_argument("--reel", action="store_true", help="Render a 1080x1920 MP4 Reel instead of a static image.")
    parser.add_argument("--id", type=int, default=None, help="Specific fact ID to render (defaults to next unposted).")
    parser.add_argument("--mark-posted", action="store_true", help="Mark the rendered fact as posted in facts.json.")
    parser.add_argument("--push", action="store_true", help="Commit and push the rendered media to GitHub.")
    args = parser.parse_args()

    result: dict = {}
    if args.profile:
        result["profile_picture"] = str(generate_profile())
    if not args.profile or args.id is not None:
        if args.reel:
            info = generate_reel(fact_id=args.id, mark_posted=args.mark_posted)
            if args.push:
                push_to_github(info["rel_path"], f"Add reel #{info['id']:03d}")
            result["reel"] = info
        else:
            info = generate_post(fact_id=args.id, mark_posted=args.mark_posted)
            if args.push:
                push_to_github(info["rel_path"], f"Add fact #{info['id']:03d}")
            result["post"] = info
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
