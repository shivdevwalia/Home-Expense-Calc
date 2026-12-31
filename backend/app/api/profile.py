import asyncio
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from PIL import Image, UnidentifiedImageError

from app.core.security import authenticated

router = APIRouter(prefix="/profile", tags=["profile"])

FORMATS = ("JPEG", "PNG", "WEBP")
# A separate small pool limits how many decoded images are in memory at once and keeps uploads
# from using up the threads that serve every other request.
_workers = ThreadPoolExecutor(max_workers=2, thread_name_prefix="avatar")


@router.get("/avatar")
def avatar(context=Depends(authenticated, scope="function")):
    user, _ = context
    if not user.avatar:
        raise HTTPException(404, "No avatar saved")
    return Response(user.avatar, media_type="image/webp", headers={"Cache-Control": "no-store"})


def reencode(contents: bytes) -> bytes:
    # Open reads only the header, so the size check rejects an oversized image before any pixel is
    # decoded. It is far below Pillow's own bomb warning, which therefore needs no handling here.
    image = Image.open(BytesIO(contents), formats=FORMATS)
    # Multi-picture JPEGs report their own format, so check it again.
    if image.format not in FORMATS or image.width * image.height > 4_000_000:
        raise ValueError
    image.load()
    image.thumbnail((512, 512))
    buffer = BytesIO()
    image.convert("RGB").save(buffer, format="WEBP", quality=85)
    return buffer.getvalue()


@router.put("/avatar")
async def upload(file: UploadFile, context=Depends(authenticated, scope="function")):
    user, _ = context
    contents = await file.read(2 * 1024 * 1024 + 1)
    if len(contents) > 2 * 1024 * 1024:
        raise HTTPException(413, "Choose an image under 2 MB")
    try:
        cleaned = await asyncio.get_running_loop().run_in_executor(_workers, reencode, contents)
    except (ValueError, UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise HTTPException(422, "Choose a valid JPG, PNG or WebP under four megapixels") from None
    user.avatar, user.avatar_mime = cleaned, "image/webp"
    return {"ok": True}


@router.delete("/avatar")
def remove(context=Depends(authenticated, scope="function")):
    user, _ = context
    user.avatar, user.avatar_mime = None, None
    return {"ok": True}
