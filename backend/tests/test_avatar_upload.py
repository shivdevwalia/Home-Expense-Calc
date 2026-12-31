"""Hostile and concurrent avatar uploads. Images are synthetic; no database is needed."""

import asyncio
import struct
import threading
import warnings
import zlib
from io import BytesIO
from types import SimpleNamespace

import httpx
import pytest
from PIL import Image, ImageFile, WebPImagePlugin

from app.api import profile
from app.core.security import authenticated
from app.main import app


def encoded(format, size=(64, 48), **options):
    buffer = BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buffer, format, **options)
    return buffer.getvalue()


def jpeg_claiming(width, height):
    data = encoded("JPEG")
    at = data.index(b"\xff\xc0") + 5
    return data[:at] + struct.pack(">HH", height, width) + data[at + 4 :]


def png_chunk(kind, data):
    checksum = struct.pack(">I", zlib.crc32(kind + data))
    return struct.pack(">I", len(data)) + kind + data + checksum


def png_claiming(*sizes):
    headers = (png_chunk(b"IHDR", struct.pack(">IIBBBBB", *size, 8, 2, 0, 0, 0)) for size in sizes)
    pixels = png_chunk(b"IDAT", zlib.compress(bytes(100)))
    return b"\x89PNG\r\n\x1a\n" + b"".join(headers) + pixels + png_chunk(b"IEND", b"")


def webp_claiming(width, height):
    data = encoded("WEBP")
    at = data.index(b"\x9d\x01\x2a") + 3
    return data[:at] + struct.pack("<HH", width, height) + data[at + 4 :]


def animated_webp(width, height):
    """Two real 64x48 frames on a canvas of any claimed size."""

    def u24(number):
        return struct.pack("<I", number)[:3]

    def chunk(kind, data):
        return kind + struct.pack("<I", len(data)) + data + bytes(len(data) % 2)

    frame = bytes(6) + u24(63) + u24(47) + u24(100) + b"\0" + encoded("WEBP")[12:]
    body = chunk(b"VP8X", b"\x02\0\0\0" + u24(width - 1) + u24(height - 1))
    body += chunk(b"ANIM", bytes(6)) + chunk(b"ANMF", frame) * 2
    return b"RIFF" + struct.pack("<I", len(body) + 4) + b"WEBP" + body


CLAIMS = {
    "jpeg": jpeg_claiming,
    "png": lambda width, height: png_claiming((width, height)),
    "webp": webp_claiming,
    "animated-webp": animated_webp,
}


@pytest.fixture
def user():
    user = SimpleNamespace(avatar=b"before", avatar_mime="image/webp")
    app.dependency_overrides[authenticated] = lambda: (user, None)
    yield user
    app.dependency_overrides.clear()


def client():
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app),
        base_url="http://localhost",
        headers={"origin": "http://localhost:3000"},
    )


def put(contents):
    async def send():
        async with client() as http:
            return await http.put("/api/profile/avatar", files={"file": ("photo", contents)})

    return asyncio.run(send())


@pytest.mark.parametrize(
    "contents",
    [
        encoded("JPEG"),
        encoded("JPEG", progressive=True),
        encoded("PNG"),
        encoded("WEBP"),
        encoded("WEBP", lossless=True),
        animated_webp(64, 48),
        encoded("PNG", size=(2000, 2000)),
    ],
    ids=["jpeg", "progressive", "png", "webp", "lossless", "animated-webp", "exactly-4mp"],
)
def test_allowed_images_are_reencoded(user, contents):
    assert put(contents).json() == {"ok": True}
    assert user.avatar != contents
    saved = Image.open(BytesIO(user.avatar))
    assert saved.format == "WEBP" and max(saved.size) <= 512 and saved.n_frames == 1


@pytest.mark.parametrize("kind", CLAIMS)
# Just over the limit, above Pillow's warning (89 MP) and above Pillow's error (179 MP).
@pytest.mark.parametrize("size", [(2001, 2000), (10_000, 9_000), (16_000, 12_500)])
def test_oversized_claims_are_refused_before_decoding(user, monkeypatch, kind, size):
    def decoded(*_):
        pytest.fail("Pixels were decoded before the size check")

    monkeypatch.setattr(ImageFile.ImageFile, "load", decoded)
    monkeypatch.setattr(WebPImagePlugin.WebPImageFile, "load", decoded)
    with warnings.catch_warnings():
        # The refusal must not depend on the warning, whatever filter another thread installs.
        warnings.simplefilter("ignore", Image.DecompressionBombWarning)
        assert put(CLAIMS[kind](*size)).status_code == 422
    assert user.avatar == b"before"


BROKEN = {
    "empty": b"",
    "text": b"<svg/>",
    "jpeg-cut-in-header": encoded("JPEG")[:200],
    "jpeg-cut-in-pixels": encoded("JPEG")[:-60],
    "png-cut-in-header": encoded("PNG")[:20],
    "png-cut-in-pixels": encoded("PNG")[:-40],
    "webp-cut-in-header": encoded("WEBP")[:25],
    "webp-cut-in-pixels": encoded("WEBP")[:-30],
    "animated-webp-cut": animated_webp(64, 48)[:-40],
    "png-with-too-few-pixels": png_claiming((2000, 2000)),
    "png-with-two-headers": png_claiming((64, 48), (10_000, 9_000)),
    "gif": encoded("GIF"),
    "bmp": encoded("BMP"),
    "tiff": encoded("TIFF"),
    "multi-picture-jpeg": encoded("MPO", save_all=True, append_images=[Image.new("RGB", (64, 48))]),
}


@pytest.mark.filterwarnings("ignore::PIL.Image.DecompressionBombWarning")
@pytest.mark.parametrize("contents", BROKEN.values(), ids=BROKEN)
def test_broken_and_disallowed_images_are_refused(user, contents):
    assert put(contents).status_code == 422
    assert user.avatar == b"before"


def test_file_size_limit(user):
    limit = 2 * 1024 * 1024
    assert put(encoded("PNG").ljust(limit, b"\0")).status_code == 200
    user.avatar = b"before"
    assert put(encoded("PNG").ljust(limit + 1, b"\0")).status_code == 413
    assert user.avatar == b"before"


def test_other_requests_are_answered_while_a_bounded_number_of_images_is_processed(
    user, monkeypatch
):
    release, lock, running, peak = threading.Event(), threading.Lock(), 0, 0

    def slow(contents):
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        assert release.wait(20)
        with lock:
            running -= 1
        return contents

    monkeypatch.setattr(profile, "reencode", slow)

    async def scenario():
        async with client() as http:
            uploads = [
                asyncio.create_task(
                    http.put("/api/profile/avatar", files={"file": ("photo", b"image")})
                )
                # More than the 40 threads shared by ordinary requests.
                for _ in range(50)
            ]
            try:
                async with asyncio.timeout(10):
                    while running < 2:
                        await asyncio.sleep(0.01)
                    assert (await http.get("/api/health")).status_code == 200
                assert not any(upload.done() for upload in uploads)
            finally:
                release.set()
            return await asyncio.gather(*uploads)

    assert {response.status_code for response in asyncio.run(scenario())} == {200}
    assert peak == 2
