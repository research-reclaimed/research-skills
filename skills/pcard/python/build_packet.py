#!/usr/bin/env python3
"""Combine receipts into the single receipts PDF the department administrator asks for.

Usage: build_packet.py "<out.pdf>" <receipt1> <receipt2> ...

Files are added in the order given (give them in statement order, refund evidence last).
PDFs are appended as they are; images (jpg/png/heic...) become one Letter page each, turned
upright and downsized so the packet stays small enough to email. Completely blank PDF pages
are dropped. Prints which pages each file ended up on.
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile

import pymupdf
from PIL import Image, ImageOps

IMG = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".gif", ".webp", ".heic")
LETTER = (612, 792)
MARGIN = 28


def image_bytes(path):
    src = path
    tmp = None
    if path.lower().endswith(".heic"):  # iPhone photo format
        try:
            import pillow_heif  # optional: pip install pillow-heif
            pillow_heif.register_heif_opener()
        except ImportError:
            if not shutil.which("sips"):  # sips is built into macOS only
                sys.exit(f"Cannot read {os.path.basename(path)} (HEIC). Either run "
                         "'pip install pillow-heif' or convert the photo to JPG first.")
            tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False).name
            subprocess.run(["sips", "-s", "format", "jpeg", path, "--out", tmp], check=True,
                           stdout=subprocess.DEVNULL)
            src = tmp
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    im.thumbnail((2200, 2200))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    if tmp:
        os.unlink(tmp)
    return buf.getvalue(), im.size


def is_blank(page):
    return not page.get_text().strip() and not page.get_images() and not page.get_drawings()


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out, inputs = sys.argv[1], sys.argv[2:]
    missing = [p for p in inputs if not os.path.isfile(p)]
    if missing:
        sys.exit("Not found:\n  " + "\n  ".join(missing))
    packet = pymupdf.open()
    for path in inputs:
        start = len(packet)
        dropped = 0
        if path.lower().endswith(IMG):
            data, (w, h) = image_bytes(path)
            page = packet.new_page(width=LETTER[0], height=LETTER[1])
            scale = min((LETTER[0] - 2 * MARGIN) / w, (LETTER[1] - 2 * MARGIN) / h)
            rw, rh = w * scale, h * scale
            x0, y0 = (LETTER[0] - rw) / 2, MARGIN
            page.insert_image(pymupdf.Rect(x0, y0, x0 + rw, y0 + rh), stream=data)
        else:
            src = pymupdf.open(path, filetype="pdf")
            for i, pg in enumerate(src):
                if is_blank(pg):
                    dropped += 1
                    continue
                packet.insert_pdf(src, from_page=i, to_page=i)
        end = len(packet)
        pages = f"p{start + 1}" if end - start == 1 else f"p{start + 1}-{end}"
        note = f"  ({dropped} blank page(s) dropped)" if dropped else ""
        print(f"{pages:9} {os.path.basename(path)}{note}")
    packet.save(out, garbage=3, deflate=True)
    size = os.path.getsize(out) / 1e6
    print(f"\nWrote {out}\n{len(packet)} pages, {size:.1f} MB" + ("  (large - Gmail limit is 25 MB)" if size > 20 else ""))


if __name__ == "__main__":
    main()
