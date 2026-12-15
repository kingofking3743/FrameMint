"""Foreground detection and colour sampling. No remote image processing."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
from urllib.request import urlopen
import cv2
import numpy as np
from PIL import Image, ImageOps

MODEL = Path(__file__).resolve().parent / ".models/u2netp.onnx"
URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx"
DIGEST = "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8"
cv2.setNumThreads(3)
_net = None


def available():
    return MODEL.is_file() and sha256(MODEL.read_bytes()).hexdigest() == DIGEST


def segment(rgb):
    global _net
    if _net is None:
        if not available():
            return None
        _net = cv2.dnn.readNetFromONNX(str(MODEL))
    small = cv2.resize(rgb, (320, 320), interpolation=cv2.INTER_AREA)
    tensor = small.astype(np.float32) / max(int(small.max()), 1)
    tensor -= np.float32([.485, .456, .406])
    tensor /= np.float32([.229, .224, .225])
    _net.setInput(tensor.transpose(2, 0, 1)[None])
    mask = _net.forward()[0, 0]
    if mask.max() < .45 or np.ptp(mask) < .3:
        return None
    mask = np.clip((mask - .1) / .8, 0, 1)
    if not .025 < (mask > .5).mean() < .91:
        return None
    mask = cv2.resize(mask, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_LINEAR)
    return Image.fromarray(np.uint8(mask * 255))


def prepare(data, cutout=True):
    with Image.open(BytesIO(data), formats=['JPEG','PNG','WEBP']) as src:
        if src.width * src.height > 32000000 or min(src.size) < 32:
            raise ValueError("请使用边长至少 32 像素、总像素不超过 3200 万的图片")
        src.draft('RGB', (1600, 1600))
        im = ImageOps.exif_transpose(src).convert("RGBA")
    im.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
    status = "原图"
    if im.getchannel("A").getextrema()[0] < 128:
        status = "透明图"
    elif cutout:
        alpha = segment(np.asarray(im.convert("RGB")))
        if alpha:
            im.putalpha(alpha)
            status = "AI 抠图"
    box = im.getchannel('A').point(lambda a: 255 if a > 20 else 0).getbbox()
    if not box:
        raise ValueError("图片完全透明，请换一张产品图")
    im = im.crop(box)
    px = np.asarray(im.resize((72, 72)))
    pixels = px[px[:, :, 3] > 150, :3]
    if len(pixels) == 0:
        return im, (110, 125, 180), status
    vivid = pixels[np.ptp(pixels, axis=1) > 38]
    color = np.median(vivid if len(vivid) > len(pixels) * .07 else pixels, axis=0)
    return im, tuple(map(int, color)), status


if __name__ == '__main__':
    if not available():
        MODEL.parent.mkdir(exist_ok=True)
        with urlopen(URL, timeout=60) as response:
            raw = response.read(5000000)
        if sha256(raw).hexdigest() != DIGEST:
            raise SystemExit("Model checksum failed")
        MODEL.write_bytes(raw)
    print("U2NetP ready")
