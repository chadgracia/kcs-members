"""Member avatars (public, site bucket /media/avatars/) and admin-only private photos (private bucket).

Images arrive base64-encoded, already resized/cropped square in the browser. The server checks the real
type from the file's magic bytes (JPEG, PNG, WebP only) and the size (<= 5 MB).
"""
import base64
import hashlib
import os
import time

MAX_BYTES = 5 * 1024 * 1024
PRESETS = ["projectionist", "usher", "director", "critic", "screenwriter", "starlet", "cinematographer", "popcorn"]
_s3 = None


class BadImage(Exception):
    pass


def s3():
    global _s3
    if _s3 is None:
        import boto3
        _s3 = boto3.client("s3")
    return _s3


def decode(data):
    if not isinstance(data, str) or not data:
        raise BadImage("no_image")
    if data.startswith("data:"):
        data = data.split(",", 1)[-1]
    if len(data) > MAX_BYTES * 4 // 3 + 16:
        raise BadImage("too_large")
    try:
        raw = base64.b64decode(data, validate=True)
    except ValueError:
        raise BadImage("bad_image")
    if len(raw) > MAX_BYTES:
        raise BadImage("too_large")
    if raw[:3] == b"\xff\xd8\xff":
        return raw, "image/jpeg", "jpg"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return raw, "image/png", "png"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return raw, "image/webp", "webp"
    raise BadImage("bad_type")


def default_preset(sub):
    return PRESETS[int(hashlib.sha256(sub.encode()).hexdigest()[:8], 16) % len(PRESETS)]


def avatar_view(profile):
    if profile.get("avatarKey"):
        return {"kind": "upload", "url": "/" + profile["avatarKey"]}
    preset = profile.get("avatarPreset")
    return {"kind": "preset", "id": preset if preset in PRESETS else default_preset(profile.get("sub", "")), "chosen": preset in PRESETS}


def put_avatar(sub, data):
    raw, ctype, ext = decode(data)
    # Unguessable, unlinkable key: not derived from the member id.
    key = f"media/avatars/{hashlib.sha256(os.urandom(16)).hexdigest()[:24]}.{ext}"
    s3().put_object(Bucket=os.environ["MEDIA_BUCKET"], Key=key, Body=raw, ContentType=ctype,
                    CacheControl="public, max-age=31536000, immutable")
    return key


def put_recap_image(data):
    """Recap link-preview image (drawn by the owner's browser): public, unguessable key."""
    raw, ctype, ext = decode(data)
    if ext == "webp":
        raise BadImage("bad_type")  # some link-preview crawlers skip webp
    key = f"media/recaps/{hashlib.sha256(os.urandom(16)).hexdigest()[:24]}.{ext}"
    s3().put_object(Bucket=os.environ["MEDIA_BUCKET"], Key=key, Body=raw, ContentType=ctype,
                    CacheControl="public, max-age=31536000, immutable")
    return key


def site_index_html():
    """The SPA's index.html from the site bucket (for /recap/* pages with Open Graph tags)."""
    return s3().get_object(Bucket=os.environ["MEDIA_BUCKET"], Key="index.html")["Body"].read().decode("utf-8")


def delete_avatar(key):
    if key and key.startswith("media/avatars/"):
        try:
            s3().delete_object(Bucket=os.environ["MEDIA_BUCKET"], Key=key)
        except Exception as e:  # an orphaned file is harmless
            print("avatar delete failed:", type(e).__name__)


def private_key(sub):
    return f"members/{sub}/photo"


def put_private(sub, data):
    raw, ctype, _ = decode(data)
    s3().put_object(Bucket=os.environ["PRIVATE_BUCKET"], Key=private_key(sub), Body=raw, ContentType=ctype,
                    Metadata={"uploaded": str(int(time.time()))})


def get_private(sub):
    """Returns a data: URL or None. Admin-only; never served from a public URL."""
    try:
        r = s3().get_object(Bucket=os.environ["PRIVATE_BUCKET"], Key=private_key(sub))
    except Exception as e:
        if "NoSuchKey" in str(e) or "Not Found" in str(e) or "404" in str(e):
            return None
        raise
    return f"data:{r.get('ContentType', 'image/jpeg')};base64," + base64.b64encode(r["Body"].read()).decode()


def delete_private(sub):
    s3().delete_object(Bucket=os.environ["PRIVATE_BUCKET"], Key=private_key(sub))
