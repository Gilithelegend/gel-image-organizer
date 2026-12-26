import re
import unicodedata


FILENAME_PATTERN = re.compile(
    r"^(?P<account>\w+)[ _]+"
    r"(?P<date>\d{4}-\d{2}-\d{2})[ _]+"
    r"(?P<time>\d{2}h\d{2}m\d{2}s)"
    r"(?:[ _]*\((?P<parenthesized_channel>[^()]+)\)"
    r"|(?P<plain_channel>[\w®Â]+(?:[ _-]+[\w®Â]+)*))?"
    r"(?P<ending>\.annotated\.png|\.raw16\.png|\.raw16\.tif"
    r"|\.jpg|\.png|\.tif|\.scn)$",
    re.IGNORECASE,
)


# Return the parts of a recognized export filename, or None if it does not match.
def parse_filename(filename: str) -> dict[str, str] | None:
    filename = unicodedata.normalize("NFC", filename)
    match = FILENAME_PATTERN.fullmatch(filename)
    if match is None:
        return None

    parts = match.groupdict()
    parenthesized_channel = parts.pop("parenthesized_channel")
    plain_channel = parts.pop("plain_channel")
    channel = parenthesized_channel or plain_channel
    channel = (channel or "").replace("Â®", "").replace("®", "")
    parts["channel"] = " ".join(channel.replace("_", " ").split())
    return parts
