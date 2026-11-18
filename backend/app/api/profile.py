import warnings
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from PIL import Image, UnidentifiedImageError

from app.core.security import authenticated

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("/avatar")
def avatar(context=Depends(authenticated, scope="function")):
    user, _ = context
    if not user.avatar:
        raise HTTPException(404, "No avatar saved")
    return Response(user.avatar, media_type="image/webp", headers={"Cache-Control": "no-store"})


@router.put("/avatar")
async def upload(file: UploadFile, context=Depends(authenticated, scope="function")):
    user, _ = context
    contents = await file.read(2 * 1024 * 1024 + 1)
    if len(contents) > 2 * 1024 * 1024:
        raise HTTPException(413, "Choose an image under 2 MB")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(BytesIO(contents))
            if (
                image.format not in {"JPEG", "PNG", "WEBP"}
                or image.width * image.height > 4_000_000
            ):
                raise ValueError
            image.load()
            image.thumbnail((512, 512))
            cleaned = image.convert("RGB")
            buffer = BytesIO()
            cleaned.save(buffer, format="WEBP", quality=85)
    except (
        ValueError,
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        raise HTTPException(422, "Choose a valid JPG, PNG or WebP under four megapixels") from None
    user.avatar, user.avatar_mime = buffer.getvalue(), "image/webp"
    return {"ok": True}


@router.delete("/avatar")
def remove(context=Depends(authenticated, scope="function")):
    user, _ = context
    user.avatar, user.avatar_mime = None, None
    return {"ok": True}
