import re


FILENAME_PATTERN = re.compile(
    r"^(?P<account>\w+)[ _]+"
    r"(?P<date>\d{4}-\d{2}-\d{2})[ _]+"
    r"(?P<time>\d{2}h\d{2}m\d{2}s)"
    r"(?:[ _]*\((?P<channel>[^()]+)\))?"
    r"(?P<ending>\.raw16\.tif|\.jpg|\.tif|\.scn)$",
    re.IGNORECASE,
)


# Return the parts of a recognized export filename, or None if it does not match.
def parse_filename(filename: str) -> dict[str, str] | None:
    match = FILENAME_PATTERN.fullmatch(filename)
    if match is None:
        return None

    parts = match.groupdict()
    parts["channel"] = (parts["channel"] or "").strip()
    return parts
