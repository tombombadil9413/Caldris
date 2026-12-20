"""Read-only image direction for a DM. No game database, image service or persistent preferences."""
import hashlib
import json
from pathlib import Path
import re

from .resolution import fields, label, require

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = "caldris_default"
PROFILE = "dm/styles/caldris_default.json"
TECHNICAL = {
    "map": "Use the disclosed map projection and preserve its geometry, distances and labels. Leave unknown areas blank.",
    "diagram": "Use a legible schematic with precise relationships and unambiguous labels.",
    "ui": "Use a readable interface layout with clear hierarchy, aligned elements and accurate text.",
}
FORMATS = ("illustration", "scene", "portrait", "landscape", "item", "creature", *TECHNICAL)

# The DM classifies intent. These shortcuts cover common direct requests without
# treating depicted objects (a portrait of someone reading a map) as output types.
_OUTPUT = re.compile(
    r"(?:^(?:please\s+)?(?:(?:draw|make|render|generate|create|show|give|design|sketch)"
    r"(?:\s+me)?\s+)?|\bas\s+)(?:(?:a|an|the|this|my|our|simple|labeled|labelled|regional|"
    r"world|city|battle|route|technical|inventory|character|skill|quest|status|stats|equipment)\s+)*"
    r"(?:(?P<map>map|floor plan)|(?P<diagram>diagram|schematic|flowchart|chart)|"
    r"(?P<ui>ui|user interface|interface|dashboard|panel|screen|sheet|menu|hud|mockup|table|card))\b", re.I)
_STYLE = re.compile(
    r"(?:\bstyle\s*:\s*|\bin the style of\s+)(.+)|"
    r"\bin (?:an? )?([^,.\n]{1,80}?) style\b|"
    r"(?:^(?:(?:paint|draw|generate|make|create|render)\s+)?|\b(?:as|in|using|use|make it)\s+)(?:an?\s+)?"
    r"((?:watercolou?r|charcoal|pen and ink|ink wash|pixel art|anime|manga|oil painting|"
    r"woodcut|pencil sketch|photorealistic|photorealism|cel[- ]shaded|comic book)\b)", re.I)


def read_profile(data):
    profile = json.loads(data)
    fields(profile, ("name", "primary_anchor", "reference_description", "brief", "reference_use"))
    require(profile["name"] == DEFAULT, "wrong image style profile")
    for key in ("brief", "reference_use", "reference_description"):
        label(profile[key], 2048)
    anchor = profile["primary_anchor"]
    if anchor is not None:
        fields(anchor, ("path", "sha256"))
        require(anchor["path"] in [f"dm/styles/{DEFAULT}.{ext}" for ext in ("jpg", "jpeg", "png", "webp")],
                "invalid style anchor path")
        require(isinstance(anchor["sha256"], str) and re.fullmatch("[0-9a-f]{64}", anchor["sha256"]),
                "invalid style anchor digest")
    return profile


def build(q):
    """Accept a player request and optional already disclosed visual facts only."""
    fields(q, ("request",), ("scene", "format", "style"))
    request = label(q["request"], 4096).strip()
    parts = [request]
    if "scene" in q:
        parts.append("Visible scene\n" + label(q["scene"], 8192).strip())
    output = _OUTPUT.search(request)
    kind = q.get("format", output.lastgroup if output else "illustration")
    require(kind in FORMATS, "unknown image format")
    if kind in TECHNICAL:
        parts.append(TECHNICAL[kind])

    style = None
    if "style" in q:
        style = label(q["style"], 1024).strip()
    else:
        match = _STYLE.search(request)
        if match:
            style = match[match.lastindex].strip().rstrip(".!")
    if style is None and kind not in TECHNICAL:
        style = DEFAULT

    anchor = None
    if style == DEFAULT:
        profile = read_profile((ROOT / PROFILE).read_bytes())
        parts.append(profile["brief"])
        anchor = profile["primary_anchor"]
        if anchor:
            data = (ROOT / anchor["path"]).read_bytes()
            require(hashlib.sha256(data).hexdigest() == anchor["sha256"], "style anchor checksum mismatch")
            parts.append(profile["reference_use"])
    elif style and style != "none" and "style" in q:
        parts.append("Requested treatment\n" + style)
    return dict(format=kind, style=style, primary_anchor=anchor, prompt="\n\n".join(parts))
