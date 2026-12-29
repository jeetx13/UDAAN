"""Automated local quality-control & contact-sheet generator for EduMotion AI."""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("bahnschrift.ttf", "segoeuib.ttf", "arialbd.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def build_contact_sheet(preview_dir: Path, lesson: dict[str, Any], out_path: Path) -> bool:
    """Create a labeled contact sheet PNG across all scene preview frames."""
    scenes = lesson.get("scenes") or []
    thumbs: list[tuple[dict[str, Any], Image.Image]] = []
    for sc in scenes:
        p = preview_dir / f"scene_{sc.get('scene_number')}.png"
        if p.exists():
            try:
                im = Image.open(p).convert("RGB").resize((400, 225), Image.Resampling.LANCZOS)
                thumbs.append((sc, im))
            except Exception:
                continue
    if not thumbs:
        return False

    cols = min(3, len(thumbs))
    rows = (len(thumbs) + cols - 1) // cols
    pad, gap, head_h, label_h = 24, 18, 66, 42
    w = pad * 2 + cols * 400 + (cols - 1) * gap
    h = head_h + pad + rows * (225 + label_h) + (rows - 1) * gap + pad

    sheet = Image.new("RGB", (w, h), (16, 16, 15))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 24), str(lesson.get("title", "EduMotion AI"))[:72], font=_load_font(22), fill=(243, 240, 233))
    d.text(
        (w - pad, 34),
        f"{len(thumbs)} scenes  |  {lesson.get('subject', 'general').replace('_', ' ').title()}",
        font=_load_font(14),
        fill=(181, 175, 164),
        anchor="rm",
    )

    acc_t = 0.0
    for idx, (sc, im) in enumerate(thumbs):
        r, c = divmod(idx, cols)
        x = pad + c * (400 + gap)
        y = head_h + r * (225 + label_h + gap)
        sheet.paste(im, (x, y))
        d.rectangle((x, y, x + 399, y + 224), outline=(65, 62, 58), width=1)
        mm, ss = divmod(int(round(acc_t)), 60)
        d.text((x + 2, y + 233), f"{sc.get('scene_number'):02d}  {str(sc.get('title', ''))[:30]}", font=_load_font(14), fill=(243, 240, 233))
        d.text((x + 398, y + 235), f"{mm}:{ss:02d}", font=_load_font(13), fill=(223, 160, 66), anchor="ra")
        acc_t += float(sc.get("actual_duration_seconds") or sc.get("duration_seconds") or 0)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, "PNG", optimize=True)
    return True


def run_qa_checks(
    mp4_path: Path,
    preview_dir: Path,
    lesson: dict[str, Any],
    expect_audio: bool,
) -> dict[str, Any]:
    """Run technical, audio, visual, and structural QA checks on a rendered MP4."""
    checks: list[dict[str, str]] = []
    metrics: dict[str, Any] = {}

    if not mp4_path.exists() or mp4_path.stat().st_size < 10_000:
        return {
            "overall_status": "fail",
            "checked_at": datetime.now().isoformat(timespec="seconds"),
            "checks": [{"name": "MP4 file", "category": "technical", "status": "fail", "detail": "Output file missing or empty."}],
            "metrics": {},
            "contact_sheet_available": False,
            "manual_checks_note": "Automated QA cannot certify scientific truth or natural pronunciation.",
        }

    file_size = mp4_path.stat().st_size
    metrics["file_size_bytes"] = file_size

    # 1. ffprobe stream & codec check
    probe_cmd = [
        "ffprobe", "-v", "error", "-show_format", "-show_streams",
        "-of", "json", str(mp4_path),
    ]
    probe_res = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=20, check=False)
    if probe_res.returncode != 0:
        checks.append({"name": "MP4 container", "category": "technical", "status": "fail", "detail": "ffprobe could not parse MP4."})
    else:
        pdata = json.loads(probe_res.stdout or "{}")
        streams = pdata.get("streams") or []
        vstream = next((s for s in streams if s.get("codec_type") == "video"), None)
        astream = next((s for s in streams if s.get("codec_type") == "audio"), None)
        fmt_dur = float((pdata.get("format") or {}).get("duration") or 0)
        metrics["duration_seconds"] = round(fmt_dur, 2)

        if vstream:
            w = int(vstream.get("width") or 0)
            h = int(vstream.get("height") or 0)
            vc = str(vstream.get("codec_name") or "")
            metrics.update({"width": w, "height": h, "video_codec": vc})
            fps_raw = str(vstream.get("r_frame_rate") or "0/1")
            try:
                num, den = fps_raw.split("/")
                metrics["fps"] = round(float(num) / max(1.0, float(den)), 1)
            except Exception:
                metrics["fps"] = 0
            ok_v = (w == 1280 and h == 720 and vc == "h264" and fmt_dur >= 5.0)
            checks.append({
                "name": "Video stream",
                "category": "technical",
                "status": "pass" if ok_v else "warn",
                "detail": f"{w}×{h} {vc} {metrics['fps']}fps, {fmt_dur:.1f}s",
            })
        else:
            checks.append({"name": "Video stream", "category": "technical", "status": "fail", "detail": "No video stream found."})

        if astream:
            metrics["audio_codec"] = str(astream.get("codec_name") or "")
            checks.append({
                "name": "Audio stream",
                "category": "audio",
                "status": "pass",
                "detail": f"{metrics['audio_codec']} {astream.get('sample_rate', '')}Hz",
            })
        elif expect_audio:
            checks.append({"name": "Audio stream", "category": "audio", "status": "warn", "detail": "Narration requested but no audio stream present."})
        else:
            checks.append({"name": "Audio stream", "category": "audio", "status": "pass", "detail": "Silent mode as requested"})

    # 2. Loudness / clipping check (when audio expected)
    if expect_audio and metrics.get("audio_codec"):
        vd = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", str(mp4_path), "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, timeout=45, check=False,
        )
        m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vd.stderr or "")
        m_max = re.search(r"max_volume:\s*([-\d.]+)\s*dB", vd.stderr or "")
        mean_db = float(m_mean.group(1)) if m_mean else None
        max_db = float(m_max.group(1)) if m_max else None
        metrics["mean_volume_db"] = mean_db
        metrics["max_volume_db"] = max_db
        if mean_db is None:
            checks.append({"name": "Loudness", "category": "audio", "status": "warn", "detail": "Could not measure volume."})
        elif mean_db < -40:
            checks.append({"name": "Loudness", "category": "audio", "status": "warn", "detail": f"Very quiet/silent ({mean_db:.1f} dB mean)"})
        elif max_db is not None and max_db > -0.1:
            checks.append({"name": "Loudness", "category": "audio", "status": "warn", "detail": f"Possible peak clipping ({max_db:.1f} dB max)"})
        else:
            checks.append({"name": "Loudness", "category": "audio", "status": "pass", "detail": f"{mean_db:.1f} dB mean, {max_db:.1f} dB peak"})

    # 3. Black-frame detection
    bd = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(mp4_path), "-vf", "blackdetect=d=0.6:pix_th=0.04", "-an", "-f", "null", "-"],
        capture_output=True, text=True, timeout=60, check=False,
    )
    blacks = re.findall(r"black_duration:([0-9.]+)", bd.stderr or "")
    metrics["black_frames_detected"] = len(blacks)
    checks.append({
        "name": "Blank frames",
        "category": "visual",
        "status": "pass" if len(blacks) == 0 else "warn",
        "detail": "None detected" if not blacks else f"{len(blacks)} dark segment(s)",
    })

    # 4. Raw LaTeX leak check inside narration/display
    scenes = lesson.get("scenes") or []
    latex_leaks = sum(1 for sc in scenes if "$" in str(sc.get("narration", "")))
    checks.append({
        "name": "Math formatting",
        "category": "educational",
        "status": "pass" if latex_leaks == 0 else "warn",
        "detail": "Clean spoken text" if latex_leaks == 0 else f"{latex_leaks} scene(s) had raw '$'",
    })

    # 5. Lesson structure, accuracy & Captain Spark host check
    has_quiz = bool((lesson.get("quick_check") or {}).get("options"))
    has_recap = bool(lesson.get("recap"))
    acc_status = (lesson.get("accuracy_review") or {}).get("status", "needs_manual_verification")
    spark_scenes = sum(1 for sc in scenes if sc.get("spark_pose") not in (None, "", "none"))
    checks.append({
        "name": "Lesson structure",
        "category": "educational",
        "status": "pass" if (len(scenes) >= 4 and has_quiz and has_recap) else "warn",
        "detail": f"{len(scenes)} scenes, recap={'yes' if has_recap else 'no'}, quiz={'yes' if has_quiz else 'no'}",
    })
    checks.append({
        "name": "Accuracy status",
        "category": "educational",
        "status": "pass" if acc_status in ("deterministically_verified", "cross_checked_local", "passed") else "warn",
        "detail": acc_status.replace("_", " "),
    })
    checks.append({
        "name": "Captain Spark",
        "category": "visual",
        "status": "pass" if spark_scenes >= 1 else "warn",
        "detail": f"Hosted {spark_scenes}/{len(scenes)} scene(s)",
    })

    # 6. Build contact sheet PNG
    contact_path = preview_dir / "contact_sheet.png"
    sheet_ok = build_contact_sheet(preview_dir, lesson, contact_path)

    has_fail = any(c["status"] == "fail" for c in checks)
    has_warn = any(c["status"] == "warn" for c in checks)
    overall = "fail" if has_fail else ("warn" if has_warn else "pass")

    return {
        "overall_status": overall,
        "checked_at": datetime.now().isoformat(timespec="seconds"),
        "checks": checks,
        "metrics": metrics,
        "contact_sheet_available": sheet_ok,
        "manual_checks_note": (
            "Automated QA checks container, streams, loudness, blank frames, and formatting. "
            "Scientific accuracy, analogy caveats, and pronunciation nuance remain manual checks."
        ),
    }
