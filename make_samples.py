"""
make_samples.py
===============
Creates a small set of test images in a folder called "samples".

Run it once with:      python make_samples.py

Every image is drawn from scratch with NumPy and Pillow, so there are no
copyright issues - you may use them freely. Each one is designed to show
off a particular feature of Image Explorer.
"""

import os

import numpy as np
from PIL import Image, ImageDraw

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")


def to_image(array):
    """Convert a float array (0-255) into a Pillow RGB image."""
    return Image.fromarray(np.clip(array, 0, 255).astype(np.uint8), "RGB")


def make_gradient():
    """Rainbow left-to-right, fading to black at the bottom.
    Good for: RGB channels (each channel has a clear, smooth shape)."""
    width, height = 600, 400
    x = np.linspace(0, 1, width)[None, :]            # 0..1 across
    y = np.linspace(1, 0, height)[:, None]           # 1..0 down
    red = (0.5 + 0.5 * np.cos(2 * np.pi * (x + 0.00))) * 255
    green = (0.5 + 0.5 * np.cos(2 * np.pi * (x - 0.33))) * 255
    blue = (0.5 + 0.5 * np.cos(2 * np.pi * (x - 0.66))) * 255
    pixels = np.stack([red * y, green * y, blue * y], axis=-1)
    return to_image(pixels)


def make_test_pattern():
    """Colour bars, a grey ramp and a checkerboard.
    Good for: pixel explorer (exact, known colour values)."""
    size = 512
    img = Image.new("RGB", (size, size), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    colors = [(255, 255, 255), (255, 255, 0), (0, 255, 255), (0, 255, 0),
              (255, 0, 255), (255, 0, 0), (0, 0, 255), (0, 0, 0)]
    bar = size // len(colors)
    for i, color in enumerate(colors):                       # top: 8 colour bars
        draw.rectangle([i * bar, 0, (i + 1) * bar - 1, 200], fill=color)
    for i in range(size):                                    # middle: grey ramp 0..255
        value = round(i / (size - 1) * 255)
        draw.line([(i, 201), (i, 280)], fill=(value, value, value))
    cell = 16                                                # bottom: checkerboard
    for row in range(14):
        for col in range(size // cell):
            if (row + col) % 2 == 0:
                top = 281 + row * cell
                draw.rectangle([col * cell, top, col * cell + cell - 1, top + cell - 1], fill=(20, 40, 90))
    return img


def make_sunset():
    """Sky gradient, sun, layered mountains and water. Looks like a photo.
    Good for: brightness, histograms, JPEG compression."""
    width, height = 900, 600
    rng = np.random.default_rng(7)
    y = np.linspace(0, 1, height)[:, None]
    x = np.linspace(0, 1, width)[None, :]

    horizon = 0.62
    t = np.clip(y / horizon, 0, 1)                         # 0 at the top, 1 at the horizon
    top_color = np.array([20, 30, 90])
    low_color = np.array([255, 150, 60])
    sky = top_color[None, None, :] * (1 - t[..., None]) + low_color[None, None, :] * t[..., None]
    sky = np.broadcast_to(sky, (height, width, 3)).copy()

    # Sun with a soft glow
    dist = np.sqrt(((x - 0.68) * width) ** 2 + ((y - 0.52) * height) ** 2)
    glow = np.exp(-(dist / 120.0) ** 2)[..., None]
    sky = sky * (1 - glow * 0.7) + np.array([255, 235, 170]) * glow * 0.7
    sky[dist < 38] = [255, 248, 220]

    # Mountains: smooth wavy silhouettes
    def ridge(base, amp, seed):
        phases = np.random.default_rng(seed).uniform(0, 6.28, 3)
        wave = (np.sin(x[0] * 5 + phases[0]) * 0.5 + np.sin(x[0] * 11 + phases[1]) * 0.3
                + np.sin(x[0] * 23 + phases[2]) * 0.2)
        return (base - amp * wave) * height

    rows = np.arange(height)[:, None]
    for base, amp, color in [(0.55, 0.06, (90, 60, 110)), (0.60, 0.05, (50, 35, 80)), (0.64, 0.03, (22, 18, 45))]:
        edge = ridge(base, amp, int(base * 100))[None, :]
        sky[(rows > edge) & (rows < horizon * height + 8)] = color

    # Water with reflection of the sky colours
    water_rows = rows >= horizon * height + 8
    ripple = np.sin(rows * 0.9 + x * 40) * 12
    reflect = low_color * (1 - (rows - horizon * height) / (height * 0.38)).clip(0.15, 1)[..., None] * 0.55
    water = reflect + ripple[..., None]
    sky = np.where(water_rows[..., None], np.broadcast_to(water, sky.shape), sky)

    sky += rng.normal(0, 2.5, sky.shape)                   # a little camera-like noise
    return to_image(sky)


def make_detail_texture():
    """Fine lines, circles and text-like strokes.
    Good for: resizing and JPEG compression, where fine detail is easily damaged."""
    width, height = 800, 600
    img = Image.new("RGB", (width, height), (245, 245, 235))
    draw = ImageDraw.Draw(img)
    for r in range(10, 300, 6):                            # concentric circles
        draw.ellipse([400 - r, 300 - r, 400 + r, 300 + r], outline=(20, 40, 120), width=1)
    for i in range(0, width, 8):                           # thin diagonal lines
        draw.line([(i, 0), (i - 200, height)], fill=(200, 60, 60), width=1)
    for row in range(8):                                   # sharp black/white bars
        for col in range(40):
            if (row + col) % 2 == 0:
                draw.rectangle([20 + col * 4, 20 + row * 4, 23 + col * 4, 23 + row * 4], fill=(0, 0, 0))
    draw.text((560, 540), "Fine detail test", fill=(0, 0, 0))
    return img


def make_low_contrast():
    """A dark, flat image whose pixel values only span a narrow range.
    Good for: histograms (all the pixels bunch up on the left)."""
    width, height = 600, 400
    x = np.linspace(0, 1, width)[None, :]
    y = np.linspace(0, 1, height)[:, None]
    base = 25 + 70 * (0.5 + 0.5 * np.sin(6 * x) * np.cos(4 * y))
    pixels = np.stack([base * 1.0, base * 0.9, base * 1.2], axis=-1)
    return to_image(pixels)


def make_transparent_logo():
    """A PNG with a transparent background (RGBA).
    Good for: checking how the app handles transparency."""
    img = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([40, 40, 360, 360], fill=(37, 99, 235, 255))
    draw.ellipse([100, 100, 300, 300], fill=(255, 255, 255, 200))
    draw.ellipse([150, 150, 250, 250], fill=(11, 31, 58, 255))
    return img


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    make_gradient().save(os.path.join(OUT_DIR, "gradient_colors.png"))
    make_test_pattern().save(os.path.join(OUT_DIR, "test_pattern.bmp"))
    make_sunset().save(os.path.join(OUT_DIR, "sunset_landscape.jpg"), quality=92)
    make_detail_texture().save(os.path.join(OUT_DIR, "detail_texture.png"))
    make_low_contrast().save(os.path.join(OUT_DIR, "low_contrast_dark.png"))
    make_transparent_logo().save(os.path.join(OUT_DIR, "transparent_logo.png"))
    print("Sample images created in:", OUT_DIR)
    for name in sorted(os.listdir(OUT_DIR)):
        print("  -", name)


if __name__ == "__main__":
    main()
