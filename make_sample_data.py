import json
from pathlib import Path
import shutil

from PIL import Image, ImageDraw, ImageFont

from gel_image import create_annotated_image


ROOT = Path(__file__).parent
SAMPLE_DATA = ROOT / "sample_data"
S1_TEMPLATE = ROOT / "settings_templates" / "s1_minicircle.json"
GENERIC_TEMPLATE = ROOT / "settings_templates" / "generic.json"


# Draw a clearly synthetic gel using only grey rectangles.
def draw_fake_gel(image_path: Path, pattern: int) -> None:
    image = Image.new("RGB", (900, 600), (245, 245, 245))
    draw = ImageDraw.Draw(image)
    draw.text(
        (22, 18),
        "SYNTHETIC DEMO - NOT LAB DATA",
        fill=(35, 35, 35),
        font=ImageFont.load_default(size=22),
    )
    draw.rectangle((55, 62, 845, 575), fill=(72, 72, 72))
    for lane in range(10):
        left = 92 + lane * 73
        draw.rectangle((left, 92, left + 42, 545), fill=(105, 105, 105))
        upper_band = 235 + ((lane + pattern) % 3) * 13
        lower_band = 385 + ((lane * 2 + pattern) % 4) * 10
        draw.rectangle((left - 3, upper_band, left + 45, upper_band + 9), fill=(215, 215, 215))
        draw.rectangle((left - 3, lower_band, left + 45, lower_band + 8), fill=(185, 185, 185))
    image.save(image_path, format="JPEG", quality=92)


# Write a complete sample annotation to demonstrate the gel and lane fields.
def write_sample_annotation(notes_path: Path) -> dict:
    details = "S1 time course demo"
    gel = {
        "details": details,
        "experiment_type": "S1 time course",
        "gel_type": "denaturing",
        "acrylamide_percent": 10,
        "thickness_mm": 1,
        "running_buffer": "TBE",
        "pre_run": "1 hour",
        "power": "450 V",
        "run_time": "35 min",
        "stain": "SYBR Gold",
        "lane_count": 10,
        "loading_dye": "F dye ++",
        "volume_per_lane_ul": 10,
        "ladder": "100 bp ladder",
        "quality_flags": ["smile"],
        "after_run": ["quantified"],
        "after_run_reference": "demo-quantification.csv",
        "notebook_page": "Demo notebook, page 1",
        "conclusion": "Synthetic example only; no real lab results.",
        "next_step": "Use the form to explore gel and lane annotations.",
        "first_lane_position": 8,
        "last_lane_position": 92,
    }
    lanes = []
    times = ["0", "1", "3", "5", "7", "10", "15", "20"]
    for lane_number in range(1, 11):
        if lane_number == 1:
            role = "ladder"
        elif lane_number == 10:
            role = "water control"
        else:
            role = "sample"
        lanes.append(
            {
                "lane_role": role,
                "minicircle": "HA_5" if role == "sample" else "",
                "minicircle_label": (
                    "fluorescein-labeled" if lane_number in {3, 5, 7, 9} else "unlabeled"
                ),
                "circle_size": "110 bp" if role == "sample" else "",
                "dna_concentration_nm": 10 if role == "sample" else "",
                "enzyme": "S1" if role == "sample" else "none",
                "s1_dilution": "1:10" if role == "sample" else "",
                "final_dilution": "1:100" if role == "sample" else "",
                "time_min": times[lane_number - 2] if 2 <= lane_number <= 9 else "",
            }
        )
    annotation = {
        "title": details,
        "gel": gel,
        "lanes": lanes,
        "bands": [
            {"name": "DS MC", "position": 39, "lanes": [3, 5, 7, 9]},
            {"name": "SS MC", "position": 65, "lanes": [2, 3, 4, 5, 6, 7, 8, 9]},
        ],
        "tags": ["demo", "time-course"],
    }
    notes_path.write_text(
        json.dumps(annotation, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return annotation


# Build sample projects with fake scan images and one annotated gel.
def make_sample_data() -> None:
    project_a = SAMPLE_DATA / "Project A"
    project_b = SAMPLE_DATA / "Project B"
    project_a.mkdir(parents=True, exist_ok=True)
    project_b.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(S1_TEMPLATE, project_a / "gel_settings.json")
    shutil.copyfile(GENERIC_TEMPLATE, project_b / "gel_settings.json")

    scans = [
        (project_a, "AFEK 2026-12-23 15h29m01s(Fluorescein).jpg", 0),
        (project_a, "AFEK_2026-12-22_14h00m58sFluorescein.jpg", 1),
        (project_b, "LAB_2026-12-24_09h10m11s.jpg", 2),
    ]
    for project, filename, pattern in scans:
        draw_fake_gel(project / filename, pattern)

    original_filename = scans[0][1]
    notes_path = project_a / "AFEK 2026-12-23 15h29m01s.json"
    annotation = write_sample_annotation(notes_path)
    create_annotated_image(
        project_a / original_filename,
        project_a / "AFEK 2026-12-23 15h29m01s.annotated.png",
        annotation,
        annotation["gel"]["details"],
        original_filename,
    )
    print(f"Sample demo data created in {SAMPLE_DATA}")


if __name__ == "__main__":
    make_sample_data()
