from io import BytesIO

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError


ALLOWED_IMAGE_TYPES = {
    "image/png": "PNG",
    "image/jpeg": "JPEG",
    "image/webp": "WEBP",
}


def normalize_uploaded_image(
    contents: bytes,
    content_type: str | None,
    max_size: int,
    max_pixels: int = 20_000_000,
) -> bytes:
    expected_format = ALLOWED_IMAGE_TYPES.get(content_type or "")
    if not expected_format:
        raise HTTPException(415, "Utilisez une image PNG, JPEG ou WebP.")
    if not contents:
        raise HTTPException(400, "Le fichier image est vide.")
    if len(contents) > max_size:
        raise HTTPException(413, "Le fichier image dépasse la taille maximale autorisée.")

    try:
        with Image.open(BytesIO(contents)) as image:
            if image.format != expected_format:
                raise HTTPException(415, "Le contenu ne correspond pas au type d’image annoncé.")
            if image.width * image.height > max_pixels:
                raise HTTPException(413, "Les dimensions de l’image sont trop importantes.")
            image.load()
            normalized = image.convert("RGBA" if "A" in image.getbands() else "RGB")
            output = BytesIO()
            normalized.save(output, format="PNG", optimize=True)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise HTTPException(400, "Le fichier image est invalide.") from error

    normalized_contents = output.getvalue()
    if len(normalized_contents) > max_size:
        raise HTTPException(413, "L’image convertie dépasse la taille maximale autorisée.")
    return normalized_contents
