"""Minimalist solid-color post & profile picture generator for @mildlynotable."""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
FACTS_PATH = BASE_DIR / "facts.json"
POSTS_DIR = BASE_DIR / "posts"
ASSETS_DIR = BASE_DIR / "assets"
PS_RENDERER = BASE_DIR / "render_card.ps1"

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


def generate_post(fact_id: int | None = None, mark_posted: bool = False) -> dict:
    facts = load_facts()
    target = None
    if fact_id is not None:
        for f in facts:
            if f["id"] == fact_id:
                target = f
                break
        if target is None:
            raise ValueError(f"Fact id {fact_id} not found.")
    else:
        posted_count = sum(1 for f in facts if f.get("posted"))
        want_gaming = (posted_count % 7) < 5
        unposted = [f for f in facts if not f.get("posted")]
        if not unposted:
            raise RuntimeError("All facts in facts.json have already been posted. Add more facts first.")
        preferred = [
            f
            for f in unposted
            if (f.get("category", "").upper() == "GAMING") == want_gaming
        ]
        target = preferred[0] if preferred else unposted[0]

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
    target["image_path"] = str(out_path)
    save_facts(facts)

    public_url = (
        f"https://raw.githubusercontent.com/Dreth-Ma5ter/mildlynotable-posts/main/posts/fact_{target['id']:03d}.png"
    )

    return {
        "id": target["id"],
        "category": target["category"],
        "palette": palette["name"],
        "image_path": str(out_path),
        "public_url": public_url,
        "caption": target["caption"],
        "posted": target["posted"],
    }


def push_to_github(fact_id: int) -> None:
    subprocess.run(["git", "-C", str(BASE_DIR), "add", f"posts/fact_{fact_id:03d}.png", "facts.json"], check=True)
    status = subprocess.run(
        ["git", "-C", str(BASE_DIR), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    )
    if status.stdout.strip():
        subprocess.run(
            ["git", "-C", str(BASE_DIR), "commit", "-m", f"Add fact #{fact_id:03d}"],
            check=True,
        )
        subprocess.run(["git", "-C", str(BASE_DIR), "push", "origin", "main"], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate @mildlynotable.daily visuals.")
    parser.add_argument("--profile", action="store_true", help="Render the 1024x1024 profile picture.")
    parser.add_argument("--id", type=int, default=None, help="Specific fact ID to render (defaults to next unposted).")
    parser.add_argument("--mark-posted", action="store_true", help="Mark the rendered fact as posted in facts.json.")
    parser.add_argument("--push", action="store_true", help="Commit and push the rendered post to GitHub.")
    args = parser.parse_args()

    result: dict = {}
    if args.profile:
        result["profile_picture"] = str(generate_profile())
    if not args.profile or args.id is not None:
        post_info = generate_post(fact_id=args.id, mark_posted=args.mark_posted)
        if args.push:
            push_to_github(post_info["id"])
        result["post"] = post_info
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
