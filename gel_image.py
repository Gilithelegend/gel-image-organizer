from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


PREVIEW_CACHE_DIRECTORY = ".gel-image-organizer-preview-cache"
BAND_MARGIN_WIDTH = 160


# Make a short lane label from the annotation fields.
def make_lane_label(lane: dict, lane_number: int) -> str:
    if lane.get("lane_role") != "sample":
        return lane.get("lane_role") or f"Lane {lane_number}"

    minicircle = lane.get("minicircle", "")
    if lane.get("minicircle_label") == "fluorescein-labeled" and minicircle:
        minicircle = f"{minicircle} (F)"
    parts = [
        minicircle,
        lane.get("enzyme", ""),
        lane.get("final_dilution") or lane.get("s1_dilution", ""),
    ]
    time = lane.get("time_min", "")
    if time:
        parts.append(f"{time} min")
    return " ".join(str(part) for part in parts if part) or "sample"


# Create a small cached JPEG copy of a TIFF without changing its source.
def make_tiff_preview(source_path: Path) -> str:
    if source_path.is_symlink():
        raise ValueError("Refusing to read a symlinked TIFF.")
    cache_folder = source_path.parent / PREVIEW_CACHE_DIRECTORY
    if cache_folder.is_symlink():
        raise ValueError("Refusing to write through a symlinked preview folder.")
    cache_folder.mkdir(exist_ok=True)
    if not cache_folder.is_dir():
        raise ValueError("The preview cache path is not a folder.")

    cache_path = cache_folder / f"{source_path.name}.preview.jpg"
    if cache_path.is_symlink():
        raise ValueError("Refusing to overwrite a symlinked preview.")
    if (
        cache_path.is_file()
        and cache_path.stat().st_mtime_ns >= source_path.stat().st_mtime_ns
    ):
        return cache_path.relative_to(source_path.parent).as_posix()

    with Image.open(source_path) as source_image:
        if source_image.format != "TIFF":
            raise ValueError("The preview source is not a TIFF image.")
        source_image.load()
        preview = source_image.convert("RGB")
        preview.thumbnail((640, 640), Image.Resampling.LANCZOS)
        preview.save(cache_path, format="JPEG", quality=80, optimize=True)
    return cache_path.relative_to(source_path.parent).as_posix()


# Save a labeled PNG copy while leaving the source image untouched.
def create_annotated_image(
    source_path: Path,
    output_path: Path,
    annotation: dict,
    display_name: str,
    original_filename: str,
) -> None:
    if source_path.is_symlink() or output_path.is_symlink():
        raise ValueError("Refusing to read or write a symlinked image.")
    allowed_source_folders = {
        output_path.parent,
        output_path.parent / PREVIEW_CACHE_DIRECTORY,
    }
    if source_path.parent not in allowed_source_folders:
        raise ValueError(
            "The preview and annotated copy must belong to the same project."
        )

    gel_values = annotation["gel"]
    first_position = float(gel_values["first_lane_position"])
    last_position = float(gel_values["last_lane_position"])
    if not 0 <= first_position < last_position <= 100:
        raise ValueError("Lane positions must be increasing percentages from 0 to 100.")

    with Image.open(source_path) as source_image:
        if source_image.format not in {"JPEG", "PNG", "TIFF"}:
            raise ValueError("The original preview is not a supported image.")
        source_image.load()
        original = source_image.convert("RGB")

    font = ImageFont.load_default(size=max(14, round(original.width / 45)))
    labels = [
        make_lane_label(lane, index)
        for index, lane in enumerate(annotation["lanes"], start=1)
    ]
    draw_sample = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    widest_label = 0
    for label in labels:
        bounds = draw_sample.textbbox((0, 0), label, font=font)
        widest_label = max(widest_label, bounds[2] - bounds[0])
    strip_height = max(100, widest_label + 28)
    bands = annotation.get("bands", [])
    widest_band_name = max(
        (
            draw_sample.textbbox((0, 0), band["name"], font=font)[2]
            for band in bands
        ),
        default=0,
    )
    band_margin = max(BAND_MARGIN_WIDTH, widest_band_name + 36)
    canvas = Image.new(
        "RGB",
        (original.width + band_margin, original.height + strip_height),
        "white",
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

    for band in bands:
        y_position = strip_height + round(
            original.height * float(band["position"]) / 100
        )
        tick_start = original.width + 6
        draw.line(
            (tick_start, y_position, tick_start + 12, y_position),
            fill="black",
            width=1,
        )
        band_name_height = draw.textbbox((0, 0), band["name"], font=font)[3]
        draw.text(
            (tick_start + 18, y_position - band_name_height // 2),
            band["name"],
            font=font,
            fill="black",
        )

    footer = f"{display_name} | {original_filename}"
    footer_font = ImageFont.load_default(size=8)
    draw.text(
        (4, strip_height - 14), footer, font=footer_font, fill="black"
    )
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
