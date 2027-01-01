"""Fixed neutral report presentation presets; no resource or template input."""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True,slots=True)
class Preset:
    title: str
    heading: str
    ink: str
    muted: str
    table: str
    table_text: str
    alternate: str
    rule: str
    frame: str
    title_size: int
    heading_size: int
    body_size: int
    leading: int
    gap: int
    word_font: str


# Colors are six-digit fixed RGB. No caller-supplied style attributes.
PRESETS=MappingProxyType({
    "classic":Preset("202020","333333","252525","595959","E9E9E9","202020","FFFFFF","AAAAAA","rule",21,13,11,16,6,"Times New Roman"),
    "minimal_print":Preset("111111","222222","111111","555555","FFFFFF","111111","FFFFFF","888888","plain",20,12,10,15,5,"Calibri"),
    "technical":Preset("663421","9A472E","292929","66605B","743D28","FFFFFF","F5EFEA","C8B2A5","bar",22,13,10,15,5,"Calibri"),
    "sidebar":Preset("16414A","006B73","25373B","526C70","006B73","FFFFFF","EFF6F5","A8C6C5","rail",23,14,10,15,6,"Calibri"),
    "executive":Preset("17364B","244F72","243746","52687A","17364B","FFFFFF","F0F5F8","B3C4D0","bar",24,15,11,17,8,"Calibri"),
    "audit":Preset("463F59","625675","34313C","66616D","E6E2EA","342D42","F4F2F6","B9B0C7","rule",21,13,10,15,6,"Calibri"),
    "modern_editorial":Preset("3D4648","746251","343A3B","6B6660","EAE5DC","3D4648","F7F4EE","CBBFB0","rule",25,14,11,17,7,"Calibri"),
    "compact_engineering":Preset("34414A","415C6B","30363A","596770","DFE7EA","263841","F3F6F7","AAB9C0","plain",20,12,10,13,3,"Calibri"),
})


def select_preset(template_id):
    """None is the exact legacy format; explicit IDs are neutral presets."""
    if template_id is None:return None
    if type(template_id) is not str or template_id not in PRESETS:
        raise ValueError("TEMPLATE")
    return PRESETS[template_id]
