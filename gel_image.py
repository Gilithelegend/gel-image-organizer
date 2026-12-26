from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


# Make a short lane label from the annotation fields.
def make_lane_label(lane: dict, lane_number: int) -> str:
    if lane.get("lane_role") != "sample":
        return lane.get("lane_role") or f"Lane {lane_number}"

    parts = [
        lane.get("minicircle", ""),
        lane.get("enzyme", ""),
        lane.get("final_dilution") or lane.get("s1_dilution", ""),
    ]
    time = lane.get("time_min", "")
    if time:
        parts.append(f"{time} min")
    return " ".join(str(part) for part in parts if part) or "sample"


# Save a labeled PNG copy while leaving the source JPEG untouched.
def create_annotated_image(
    source_path: Path,
    output_path: Path,
    annotation: dict,
    display_name: str,
) -> None:
    if source_path.is_symlink() or output_path.is_symlink():
        raise ValueError("Refusing to read or write a symlinked image.")
    if source_path.parent != output_path.parent:
        raise ValueError("The annotated copy must be saved beside its source.")

    gel_values = annotation["gel"]
    first_position = float(gel_values["first_lane_position"])
    last_position = float(gel_values["last_lane_position"])
    if not 0 <= first_position < last_position <= 100:
        raise ValueError("Lane positions must be increasing percentages from 0 to 100.")

    with Image.open(source_path) as source_image:
        if source_image.format != "JPEG":
            raise ValueError("The original preview is not a JPEG image.")
        source_image.load()
        original = source_image.convert("RGB")

    font = ImageFont.load_default()
    labels = [
        make_lane_label(lane, index)
        for index, lane in enumerate(annotation["lanes"], start=1)
    ]
    draw_sample = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    widest_label = max(
        (draw_sample.textbbox((0, 0), label, font=font)[2] for label in labels),
        default=0,
    )
    strip_height = max(100, widest_label + 28)
    canvas = Image.new(
        "RGB", (original.width, original.height + strip_height), "white"
    )
    canvas.paste(original, (0, strip_height))
    draw = ImageDraw.Draw(canvas)
    lane_count = len(labels)
    for index, label in enumerate(labels):
        bounds = draw.textbbox((0, 0), label, font=font)
        label_image = Image.new(
            "RGBA",
            (max(1, bounds[2]), max(1, bounds[3] - bounds[1])),
            (255, 255, 255, 0),
        )
        ImageDraw.Draw(label_image).text(
            (0, -bounds[1]), label, font=font, fill="black"
        )
        rotated_label = label_image.rotate(90, expand=True)
        if lane_count == 1:
            percentage = (first_position + last_position) / 2
        else:
            percentage = first_position + (
                (last_position - first_position) * index / (lane_count - 1)
            )
        x_position = round(original.width * percentage / 100)
        x_position = min(
            max(0, x_position - rotated_label.width // 2),
            original.width - rotated_label.width,
        )
        canvas.paste(rotated_label, (x_position, 4), rotated_label)

    draw.text((4, strip_height - 18), display_name, font=font, fill="black")
    canvas.save(output_path, format="PNG")


# Convert a user's PNG or JPG upload into the gel's own annotated PNG file.
def save_uploaded_annotated_image(upload, output_path: Path) -> None:
    extension = Path(upload.filename or "").suffix.lower()
    if extension not in {".png", ".jpg", ".jpeg"}:
        raise ValueError("Upload a PNG or JPG image.")
    if output_path.is_symlink():
        raise ValueError("Refusing to overwrite a symlinked annotated image.")

    with Image.open(upload.stream) as uploaded_image:
        if uploaded_image.format not in {"PNG", "JPEG"}:
            raise ValueError("The uploaded file is not a PNG or JPG image.")
        uploaded_image.load()
        copied_image = uploaded_image.convert("RGB")
    copied_image.save(output_path, format="PNG")
