"""
image_tools.py
==============
All of the image-processing and number-crunching code for Image Explorer.

This file contains NO Tkinter code. Keeping the maths separate from the
user interface (main.py) has two benefits:
  1. main.py stays short and easy to read.
  2. These functions can be tested on their own, without opening a window.

Libraries used:
  * Pillow  - opening, resizing and saving images
  * NumPy   - pixel-level calculations (averages, histograms, differences)
"""

import io
import os

import numpy as np
from PIL import Image, ImageDraw, ImageOps

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# File types the app accepts.
SUPPORTED_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp")

# The three colour channels. In a NumPy array of shape (height, width, 3),
# the last index 0 = Red, 1 = Green, 2 = Blue.
CHANNEL_INDEX = {"R": 0, "G": 1, "B": 2}
CHANNEL_NAMES = {"R": "Red", "G": "Green", "B": "Blue"}

# Weights used to turn (R, G, B) into ONE "perceived brightness" number.
# Human eyes are most sensitive to green and least sensitive to blue.
# (These are the standard ITU-R BT.601 "luma" weights.)
LUMA_WEIGHTS = (0.299, 0.587, 0.114)


class ImageLoadError(Exception):
    """Raised when an image cannot be opened. The message is user-friendly."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def format_bytes(num_bytes):
    """Turn a number of bytes into readable text, e.g. 1536 -> '1.5 KB'."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    kilobytes = num_bytes / 1024
    if kilobytes < 1024:
        return f"{kilobytes:.1f} KB"
    return f"{kilobytes / 1024:.2f} MB"


def pixel_hex(r, g, b):
    """Return an (R, G, B) colour as a hex string such as '#FF8800'."""
    return f"#{r:02X}{g:02X}{b:02X}"


def describe_brightness(value):
    """Describe an average brightness value (0-255) in plain words."""
    if value < 60:
        return "Very dark"
    if value < 100:
        return "Dark"
    if value < 160:
        return "Medium"
    if value < 200:
        return "Bright"
    return "Very bright"


def percent_reduction(original_size, new_size):
    """Percentage by which new_size is smaller than original_size.
    A negative result means the new file is LARGER."""
    if original_size <= 0:
        return 0.0
    return (original_size - new_size) / original_size * 100.0


# ---------------------------------------------------------------------------
# 1. Loading an image
# ---------------------------------------------------------------------------

def load_image(path):
    """
    Open an image file and return (rgb_image, info_dict).

    * The returned image is always in plain 'RGB' mode, so every other
      function can assume exactly three channels per pixel.
    * Transparent PNGs are placed on a white background (JPEG cannot store
      transparency, and RGB has no transparency channel).
    * Problems raise ImageLoadError with a clear message.
    """
    if not os.path.isfile(path):
        raise ImageLoadError("The file could not be found:\n" + path)

    extension = os.path.splitext(path)[1].lower()
    if extension not in SUPPORTED_EXTENSIONS:
        shown = extension if extension else "(no extension)"
        raise ImageLoadError(
            f"Files of type {shown} are not supported.\n"
            "Please choose a JPG, JPEG, PNG or BMP image."
        )

    try:
        with Image.open(path) as opened:
            original_mode = opened.mode          # e.g. 'RGB', 'RGBA', 'L', 'P'
            original_format = opened.format      # e.g. 'JPEG', 'PNG'
            has_alpha = original_mode in ("RGBA", "LA", "PA") or (
                original_mode == "P" and "transparency" in opened.info
            )
            opened.load()                        # read ALL pixels now, so a damaged file fails here
            # Phone photos store a rotation flag; apply it so the picture is upright.
            img = ImageOps.exif_transpose(opened)

            if original_mode.startswith("I") or original_mode == "F":
                # 16-bit or 32-bit greyscale PNGs: scale values down to 0-255.
                data = np.asarray(img).astype(np.float64)
                top = 65535.0 if data.max() > 255 else 255.0
                data = np.round(data / top * 255.0).astype(np.uint8)
                rgb = Image.fromarray(data).convert("RGB")
            elif has_alpha:
                rgba = img.convert("RGBA")
                rgb = Image.new("RGB", rgba.size, (255, 255, 255))
                rgb.paste(rgba, mask=rgba.split()[3])     # use the alpha channel as a mask
            else:
                rgb = img.convert("RGB")

    except ImageLoadError:
        raise
    except Image.UnidentifiedImageError:
        raise ImageLoadError(
            "This file could not be recognised as an image.\n"
            "It may be damaged, or it may have been renamed from another file type."
        )
    except Image.DecompressionBombError:
        raise ImageLoadError("This image is extremely large and was rejected for safety.")
    except MemoryError:
        raise ImageLoadError("This image is too large to fit in your computer's memory.")
    except (OSError, ValueError, SyntaxError) as error:
        raise ImageLoadError(f"The image could not be read (it may be damaged or incomplete).\n\nDetails: {error}")

    width, height = rgb.size
    file_size = os.path.getsize(path)
    info = {
        "path": path,
        "filename": os.path.basename(path),
        "width": width,
        "height": height,
        "pixels": width * height,
        "mode": original_mode,
        "format": original_format or extension.strip(".").upper(),
        "file_size": file_size,
        "file_size_text": format_bytes(file_size),
        "has_alpha": has_alpha,
    }
    return rgb, info


# ---------------------------------------------------------------------------
# Resizing helpers used only to DISPLAY pictures on screen
# ---------------------------------------------------------------------------

def scale_image(img, scale):
    """Return a copy of img resized by a scale factor (1.0 = same size)."""
    new_size = (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
    if new_size == img.size:
        return img.copy()
    # reducing_gap makes shrinking very large photos much faster.
    return img.resize(new_size, Image.Resampling.LANCZOS, reducing_gap=2.0)


def fit_to_box(img, max_width, max_height):
    """Shrink img (never enlarge) so it fits inside a box, keeping its shape.
    Returns (smaller_image, scale_used)."""
    scale = min(max_width / img.width, max_height / img.height, 1.0)
    return scale_image(img, scale), scale


def common_display_scale(size_a, size_b, box_width, box_height):
    """One scale factor that lets BOTH sizes fit in the box. Using the same
    scale for both pictures keeps their relative sizes honest."""
    widest = max(size_a[0], size_b[0])
    tallest = max(size_a[1], size_b[1])
    return min(box_width / widest, box_height / tallest, 1.0)


def center_crop(img, box_width, box_height):
    """Cut a box_width x box_height piece from the middle of the image at its
    real size (1 image pixel = 1 screen pixel). Used for the '100% zoom' view."""
    crop_w = min(box_width, img.width)
    crop_h = min(box_height, img.height)
    left = (img.width - crop_w) // 2
    top = (img.height - crop_h) // 2
    return img.crop((left, top, left + crop_w, top + crop_h))


# ---------------------------------------------------------------------------
# 2. Pixel-level analysis
# ---------------------------------------------------------------------------

def get_pixel(img, x, y):
    """Return the (R, G, B) values (each 0-255) of the pixel at column x, row y."""
    r, g, b = img.getpixel((x, y))
    return int(r), int(g), int(b)


def pixel_zoom(img, x, y, radius=4, cell=20):
    """
    Make a magnified view of the pixels around (x, y).
    The area is (2*radius+1) pixels wide, and every pixel is drawn as a
    cell x cell square so you can literally see individual pixels.
    """
    patch = img.crop((x - radius, y - radius, x + radius + 1, y + radius + 1))
    side = (2 * radius + 1) * cell
    # NEAREST keeps hard square edges instead of blurring them.
    big = patch.resize((side, side), Image.Resampling.NEAREST)
    # Outline the centre pixel (black + white so it is visible on any colour).
    draw = ImageDraw.Draw(big)
    start = radius * cell
    draw.rectangle([start, start, start + cell - 1, start + cell - 1], outline=(0, 0, 0), width=3)
    draw.rectangle([start + 1, start + 1, start + cell - 2, start + cell - 2], outline=(255, 255, 255), width=1)
    return big


# ---------------------------------------------------------------------------
# 3. RGB channel separation
# ---------------------------------------------------------------------------

def get_channel_image(img, channel):
    """
    Return one colour channel ('R', 'G' or 'B') as a greyscale image.
    Each pixel's grey level equals that channel's value: 0 = black = none of
    that colour, 255 = white = the maximum amount of that colour.
    """
    pixels = np.asarray(img)                       # shape: (height, width, 3)
    one_channel = pixels[:, :, CHANNEL_INDEX[channel]]   # shape: (height, width)
    return Image.fromarray(np.ascontiguousarray(one_channel))


# ---------------------------------------------------------------------------
# 4. Brightness
# ---------------------------------------------------------------------------

def channel_means(img):
    """Average value (0-255) of the Red, Green and Blue channels."""
    pixels = np.asarray(img).reshape(-1, 3)        # one row per pixel: [R, G, B]
    means = pixels.mean(axis=0, dtype=np.float64)  # average down each column
    return float(means[0]), float(means[1]), float(means[2])


def average_brightness(img):
    """
    Average perceived brightness of the whole image, from 0 (black) to 255 (white).

    For every pixel:  brightness = 0.299*R + 0.587*G + 0.114*B
    then we average over all pixels. Because this formula is a simple weighted
    sum, 'average of the weighted values' equals 'weighted sum of the channel
    averages' - so we only need the three channel means (fast, low memory).
    """
    mean_r, mean_g, mean_b = channel_means(img)
    wr, wg, wb = LUMA_WEIGHTS
    return wr * mean_r + wg * mean_g + wb * mean_b


def adjust_brightness(img, offset):
    """
    Make the image brighter (positive offset) or darker (negative offset).
    new value = old value + offset, then clipped so it stays between 0 and 255.
    """
    pixels = np.asarray(img).astype(np.int16)      # int16 so 250 + 100 doesn't overflow
    pixels = np.clip(pixels + int(offset), 0, 255)
    return Image.fromarray(pixels.astype(np.uint8))


# ---------------------------------------------------------------------------
# 5. Histograms
# ---------------------------------------------------------------------------

def channel_histograms(img):
    """
    Count how many pixels have each intensity value 0..255, for R, G and B.
    Returns {'R': array_of_256_counts, 'G': ..., 'B': ...}.
    """
    pixels = np.asarray(img)
    histograms = {}
    for name, index in CHANNEL_INDEX.items():
        # np.bincount counts how many times each integer 0..255 appears.
        histograms[name] = np.bincount(pixels[:, :, index].ravel(), minlength=256)
    return histograms


def histogram_mean(counts):
    """Average intensity described by a 256-bin histogram."""
    total = counts.sum()
    if total == 0:
        return 0.0
    return float((np.arange(256) * counts).sum() / total)


def compute_basic_stats(img):
    """Gather the numbers the app needs once per loaded image."""
    return {
        "means": channel_means(img),
        "brightness": average_brightness(img),
        "histograms": channel_histograms(img),
    }


# ---------------------------------------------------------------------------
# 6. Resizing
# ---------------------------------------------------------------------------

def resize_image(img, percent):
    """
    Resize an image to `percent` % of its original width and height.
    LANCZOS is a high-quality method for shrinking; BICUBIC is smooth for enlarging.
    """
    new_width = max(1, round(img.width * percent / 100))
    new_height = max(1, round(img.height * percent / 100))
    if percent < 100:
        method = Image.Resampling.LANCZOS
    else:
        method = Image.Resampling.BICUBIC
    return img.resize((new_width, new_height), method)


# ---------------------------------------------------------------------------
# 7. JPEG compression
# ---------------------------------------------------------------------------

def compress_to_jpeg_bytes(img, quality):
    """
    Encode the image as a JPEG *in memory* and return the raw bytes.
    The number of bytes is exactly the file size we would get if we saved it.
    """
    rgb = img if img.mode == "RGB" else img.convert("RGB")   # JPEG has no transparency / palette
    buffer = io.BytesIO()
    rgb.save(buffer, format="JPEG", quality=int(quality), optimize=True)
    return buffer.getvalue()


def decode_image_bytes(data):
    """Turn encoded image bytes back into pixels (what a viewer would show)."""
    decoded = Image.open(io.BytesIO(data))
    decoded.load()
    return decoded.convert("RGB")


def psnr(img_a, img_b):
    """
    Peak Signal-to-Noise Ratio in decibels (dB) - a standard number that says
    how close two same-sized images are. Higher = more similar.
    Returns None if the sizes differ and infinity if the images are identical.
    """
    a = np.asarray(img_a)
    b = np.asarray(img_b)
    if a.shape != b.shape:
        return None
    # Work through the image 256 rows at a time to keep memory use small.
    squared_error_total = 0.0
    for start in range(0, a.shape[0], 256):
        diff = a[start:start + 256].astype(np.float64) - b[start:start + 256].astype(np.float64)
        squared_error_total += float((diff * diff).sum())
    mse = squared_error_total / a.size             # mean squared error
    if mse == 0:
        return float("inf")
    return float(10 * np.log10(255.0 ** 2 / mse))


def psnr_description(value):
    """Turn a PSNR value (or None / infinity) into a short sentence."""
    if value is None:
        return "not available (the two images have different sizes)"
    if value == float("inf"):
        return "identical (no difference at all)"
    if value >= 40:
        verdict = "excellent - differences are very hard to see"
    elif value >= 30:
        verdict = "good - small differences"
    elif value >= 20:
        verdict = "noticeable differences"
    else:
        verdict = "large differences"
    return f"{value:.1f} dB  ({verdict})"


def difference_image(img_a, img_b, gain=10):
    """
    Picture of how different two same-sized images are: |a - b| * gain.
    Black = identical. Brighter = bigger change. Returns None if sizes differ.
    """
    if img_a.size != img_b.size:
        return None
    diff = np.abs(np.asarray(img_a).astype(np.int16) - np.asarray(img_b).astype(np.int16))
    diff = np.clip(diff * gain, 0, 255).astype(np.uint8)
    return Image.fromarray(diff)


# ---------------------------------------------------------------------------
# Saving
# ---------------------------------------------------------------------------

def save_image(img, path):
    """Save an image; the format is chosen from the file extension.
    Raises ValueError for an unsupported extension."""
    extension = os.path.splitext(path)[1].lower()
    if extension in (".jpg", ".jpeg"):
        img.convert("RGB").save(path, quality=95)
    elif extension in (".png", ".bmp"):
        img.save(path)
    else:
        raise ValueError("Please save with a .png, .jpg, .jpeg or .bmp file name.")
