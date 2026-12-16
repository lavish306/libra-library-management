from base64 import b64encode
from io import BytesIO
from typing import NamedTuple

from PIL import Image, ImageOps


class Jacket(NamedTuple):
    title: str
    author: str
    file: str
    source: str
    credit: str


JACKETS = {
    "9781774200742": Jacket(
        "Basic Motor Control",
        "Aaron Lee and Chad Flinn",
        "basicmotorcontrol.webp",
        "https://opentextbc.ca/basicmotorcontrol/",
        "Aaron Lee and Chad Flinn",
    ),
    "9781774200124": Jacket(
        "Project Management – 2nd Edition",
        "Adrienne Watt",
        "projectmanagement.webp",
        "https://opentextbc.ca/projectmanagement/",
        "Adrienne Watt · photo by Shashank Gupta",
    ),
    "9781989623664": Jacket(
        "Graphic Design and Print Production Fundamentals",
        "Graphic Communications Open Textbook Collective",
        "graphicdesign.webp",
        "https://opentextbc.ca/graphicdesign/",
        "Ken Jeffery · photos by Simon Hattinga Verschure and Amador Loureiro (Unsplash)",
    ),
}


def thumbnail(upload):
    from .services import ValidationError

    raw = upload.read(500001)
    if len(raw) > 500000:
        raise ValidationError("Choose a cover up to 500 KB.")
    try:
        formats = ["PNG", "JPEG", "WEBP"]
        with Image.open(BytesIO(raw), formats=formats) as image:
            if (
                image.width * image.height > 8000000
                or max(image.size) > 8192
                or getattr(image, "is_animated", False)
            ):
                raise ValidationError(
                    "Choose a still cover image under 8 megapixels and 8192 pixels per side."
                )
            image.verify()
        with Image.open(BytesIO(raw), formats=formats) as image:
            image.load()
            image.thumbnail((240, 360))
            out = BytesIO()
            ImageOps.exif_transpose(image).convert("RGB").save(out, format="JPEG", quality=85)
            return "data:image/jpeg;base64," + b64encode(out.getvalue()).decode()
    except ValidationError:
        raise
    except (OSError, ValueError, SyntaxError, EOFError, Image.DecompressionBombError):
        raise ValidationError("Choose a valid PNG, JPEG or WebP cover.") from None
