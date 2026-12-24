"""
Image Explorer: Understanding Digital Images Through Computation
================================================================
main.py  -  the graphical user interface (GUI).

Run this file to start the program:      python main.py

How the project is organised
----------------------------
  main.py         (this file)  Windows, buttons, sliders, layout.
  image_tools.py  All image maths (Pillow + NumPy). No GUI code.
  charts.py       Matplotlib histogram drawing.
  make_samples.py Creates test images (optional).

How this file is organised
--------------------------
  1. Colours, fonts and small reusable widgets (Card, ImageBox, ...)
  2. A `Page` base class. Every sidebar item is one Page.
  3. One class per page (Home, Image Overview, Pixel Explorer, ...).
  4. The `App` class: the main window, sidebar and image loading.

The loaded image lives in ONE place (App.original). Every page reads it
from there, so all features always work on the same picture.
"""

import os
import tkinter as tk
from tkinter import filedialog, messagebox

from PIL import ImageTk
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import charts
import image_tools as it

# ===========================================================================
# 1. LOOK AND FEEL
# ===========================================================================

# Colour scheme: dark navy, blue and light neutrals.
NAVY = "#0B1F3A"          # sidebar, image backgrounds
NAVY_LIGHT = "#16335E"    # sidebar hover
BLUE = "#2563EB"          # main accent colour
BLUE_DARK = "#1D4ED8"     # button hover
BG = "#EEF2F8"            # page background (light neutral)
CARD = "#FFFFFF"          # white panels
TEXT = "#0F2342"          # main text
MUTED = "#5B6B84"         # secondary text
BORDER = "#D5DDEA"
SOFT_BLUE = "#E3EAF6"     # secondary buttons
SIDEBAR_TEXT = "#C9D6EE"

CHANNEL_COLORS = charts.CHANNEL_COLORS

FONT_FAMILY = "Segoe UI"  # the standard Windows font

SAMPLES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")

# Plain-English names for Pillow colour modes (shown on the overview page).
MODE_TEXT = {
    "RGB": "RGB (3 channels: red, green, blue)",
    "RGBA": "RGBA (red, green, blue + transparency)",
    "L": "L (greyscale, 1 channel)",
    "LA": "LA (greyscale + transparency)",
    "P": "P (palette: each pixel points to a colour in a table)",
    "PA": "PA (palette + transparency)",
    "1": "1 (black and white only)",
    "CMYK": "CMYK (cyan, magenta, yellow, black - used for printing)",
    "I": "I (32-bit greyscale)",
    "I;16": "I;16 (16-bit greyscale)",
    "F": "F (floating-point greyscale)",
}

# Largest picture the resize experiment will create (to protect your memory).
MAX_RESIZE_PIXELS = 60_000_000


def font(size=10, weight="normal"):
    """Shortcut for building a Tkinter font tuple."""
    return (FONT_FAMILY, size, weight)


# ---------------------------------------------------------------------------
# Small reusable widgets
# ---------------------------------------------------------------------------

class WrapLabel(tk.Label):
    """A label whose text re-wraps automatically when the window is resized."""

    def __init__(self, parent, text="", size=10, color=TEXT, bg=CARD, weight="normal"):
        super().__init__(parent, text=text, font=font(size, weight), fg=color, bg=bg,
                         justify="left", anchor="w", wraplength=300)
        self.bind("<Configure>", self._rewrap)

    def _rewrap(self, event):
        self.configure(wraplength=max(120, event.width - 4))


class Card(tk.Frame):
    """A white panel with a thin border and an optional heading.
    Put your widgets inside `card.body`."""

    def __init__(self, parent, title=None):
        super().__init__(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        self.body = tk.Frame(self, bg=CARD)
        self.body.pack(fill="both", expand=True, padx=16, pady=14)
        if title:
            tk.Label(self.body, text=title, font=font(12, "bold"), fg=NAVY, bg=CARD,
                     anchor="w").pack(fill="x", pady=(0, 6))


def make_button(parent, text, command, kind="primary"):
    """A flat, modern-looking button. kind = 'primary' (blue) or 'secondary' (pale)."""
    if kind == "primary":
        bg, fg, active = BLUE, "white", BLUE_DARK
    else:
        bg, fg, active = SOFT_BLUE, NAVY, "#CBD8EE"
    return tk.Button(parent, text=text, command=command, font=font(10, "bold"), bg=bg, fg=fg,
                     activebackground=active, activeforeground=fg, relief="flat", bd=0,
                     padx=14, pady=7, cursor="hand2")


def make_radio(parent, text, variable, value, command):
    """A radio button styled to match the white cards."""
    return tk.Radiobutton(parent, text=text, variable=variable, value=value, command=command,
                          font=font(10), bg=CARD, fg=TEXT, activebackground=CARD,
                          selectcolor="white", highlightthickness=0, bd=0, cursor="hand2")


def make_slider(parent, low, high, command, length=420):
    """A horizontal slider (tk.Scale) styled to match the app."""
    return tk.Scale(parent, from_=low, to=high, orient="horizontal", length=length,
                    resolution=1, command=command, bg=CARD, fg=TEXT, troughcolor="#CFE0FB",
                    highlightthickness=0, bd=0, sliderrelief="flat", activebackground=BLUE,
                    font=font(9))


class InfoTable(tk.Frame):
    """A simple two-column table:  label | value."""

    def __init__(self, parent, keys, wrap=420):
        super().__init__(parent, bg=CARD)
        self.columnconfigure(1, weight=1)
        self.value_labels = []
        for row, key in enumerate(keys):
            tk.Label(self, text=key, font=font(10), fg=MUTED, bg=CARD, anchor="nw").grid(
                row=row, column=0, sticky="nw", pady=3, padx=(0, 16))
            value = tk.Label(self, text="-", font=font(10, "bold"), fg=TEXT, bg=CARD,
                             anchor="nw", justify="left", wraplength=wrap)
            value.grid(row=row, column=1, sticky="nw", pady=3)
            self.value_labels.append(value)

    def set(self, values):
        for label, value in zip(self.value_labels, values):
            label.configure(text=value)


class ImageBox(tk.Frame):
    """A navy box of fixed size that shows one picture, centred."""

    def __init__(self, parent, width, height):
        super().__init__(parent, bg=NAVY, width=width, height=height)
        self.pack_propagate(False)           # keep the box at its fixed size
        self.box_width = width
        self.box_height = height
        self.label = tk.Label(self, bg=NAVY, bd=0)
        self.label.pack(expand=True)
        self._photo = None                   # we MUST keep a reference, or Tk shows nothing

    def show(self, pil_image):
        self._photo = ImageTk.PhotoImage(pil_image)
        self.label.configure(image=self._photo)

    def show_fitted(self, pil_image):
        """Shrink the picture to fit the box (never enlarge). Returns the scale used."""
        small, scale = it.fit_to_box(pil_image, self.box_width, self.box_height)
        self.show(small)
        return scale


class PairViewer(tk.Frame):
    """Two ImageBoxes side by side ('Original' | 'Altered') with captions.
    Used by the Brightness, Resize, Compression and Comparison pages."""

    BOX_W = 380
    BOX_H = 290

    def __init__(self, parent, bg=CARD):
        super().__init__(parent, bg=bg)
        self.boxes = []
        self.titles = []
        self.captions = []
        for column in (0, 1):
            self.columnconfigure(column, weight=1, uniform="pair")
            holder = tk.Frame(self, bg=bg)
            holder.grid(row=0, column=column, padx=6, sticky="n")
            title = tk.Label(holder, font=font(10, "bold"), fg=NAVY, bg=bg)
            title.pack(pady=(0, 4))
            box = ImageBox(holder, self.BOX_W, self.BOX_H)
            box.pack()
            caption = tk.Label(holder, font=font(9), fg=MUTED, bg=bg)
            caption.pack(pady=(4, 0))
            self.boxes.append(box)
            self.titles.append(title)
            self.captions.append(caption)

    def show(self, left, right, left_title, right_title, view="fit"):
        """
        Display two PIL images.
          view = 'fit'    -> shrink both by the SAME amount so they fit in the boxes
          view = 'actual' -> show the centre of each at 100% (1 image pixel = 1 screen pixel)
          view = 'diff'   -> right box shows how much the two images differ
        Returns False if 'diff' was requested but the images have different sizes.
        """
        diff_ok = True
        right_image = right
        if view == "diff":
            difference = it.difference_image(left, right, gain=10)
            if difference is None:
                diff_ok = False
                view = "fit"
            else:
                right_image = difference
                right_title = "Difference (x10 brighter)"

        self.titles[0].configure(text=left_title)
        self.titles[1].configure(text=right_title)

        if view == "actual":
            shown_left = it.center_crop(left, self.BOX_W, self.BOX_H)
            shown_right = it.center_crop(right_image, self.BOX_W, self.BOX_H)
            note = "centre at 100% zoom"
            self.boxes[0].show(shown_left)
            self.boxes[1].show(shown_right)
        else:
            scale = it.common_display_scale(left.size, right_image.size, self.BOX_W, self.BOX_H)
            self.boxes[0].show(it.scale_image(left, scale))
            self.boxes[1].show(it.scale_image(right_image, scale))
            note = f"drawn at {scale * 100:.0f}% zoom"

        self.captions[0].configure(text=f"{left.width} x {left.height} px  ({note})")
        self.captions[1].configure(text=f"{right_image.width} x {right_image.height} px  ({note})")
        return diff_ok


class ScrollFrame(tk.Frame):
    """A frame that gets a vertical scrollbar when its content is too tall.
    Put widgets inside `scrollframe.inner`."""

    def __init__(self, parent, bg=BG):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, yscrollincrement=30)
        scrollbar = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._update_scroll_region)
        self.canvas.bind("<Configure>", self._match_width)

    def _update_scroll_region(self, _event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _match_width(self, event):
        # Make the inner frame always as wide as the visible area.
        self.canvas.itemconfigure(self._window, width=event.width)

    def scroll_to_top(self):
        self.canvas.yview_moveto(0)

    def on_wheel(self, event):
        """Scroll with the mouse wheel (called by the App)."""
        if not self.winfo_ismapped():
            return
        if event.num == 4:
            step = -2
        elif event.num == 5:
            step = 2
        else:
            step = -2 if event.delta > 0 else 2
        if self.inner.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(step, "units")


# ===========================================================================
# 2. PAGE BASE CLASS
# ===========================================================================

class Page(tk.Frame):
    """
    Base class for every screen. A subclass sets `title` / `subtitle`,
    builds its widgets in build(), and fills them with data in refresh().

    * refresh() is called when the page is shown AND a new image was loaded
      since the last time (so pages never show stale data).
    * Pages that need an image show a friendly 'Open an image first' message
      until one is loaded.
    """

    title = ""
    subtitle = ""
    needs_image = True
    show_header = True

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.dirty = True            # True = needs refresh() before being shown
        self._after_id = None
        self._silent = False         # True while we set a slider from code

        self.scroll = ScrollFrame(self)
        self.content = tk.Frame(self.scroll.inner, bg=BG)
        self.content.pack(fill="both", expand=True, padx=28, pady=22)

        self.empty = tk.Frame(self, bg=BG)
        tk.Label(self.empty, text="No image loaded yet", font=font(18, "bold"),
                 fg=NAVY, bg=BG).pack(pady=(160, 6))
        tk.Label(self.empty, text="Open a JPG, PNG or BMP image to use this section.",
                 font=font(11), fg=MUTED, bg=BG).pack(pady=(0, 16))
        make_button(self.empty, "Open an image...", self.app.open_image).pack()

        if self.show_header:
            tk.Label(self.content, text=self.title, font=font(20, "bold"), fg=NAVY, bg=BG,
                     anchor="w").pack(fill="x")
            if self.subtitle:
                WrapLabel(self.content, self.subtitle, size=11, color=MUTED, bg=BG).pack(
                    fill="x", pady=(2, 16))
        self.build()

    # ---- to be provided by each page ----
    def build(self):
        """Create the widgets (runs once, before any image exists)."""

    def refresh(self):
        """Fill the widgets using the current image (runs when a new image is loaded)."""

    # ---- shared behaviour ----
    def on_show(self):
        if self.needs_image and self.app.original is None:
            self.scroll.pack_forget()
            self.empty.pack(fill="both", expand=True)
            return
        self.empty.pack_forget()
        self.scroll.pack(fill="both", expand=True)
        if self.dirty:
            self.dirty = False
            self.refresh()
        self.scroll.scroll_to_top()

    def schedule(self, function, delay=150):
        """Run `function` after a short pause. If called again before then, the
        earlier call is cancelled. This stops heavy work from running on every
        tiny slider movement."""
        if self._after_id is not None:
            self.after_cancel(self._after_id)
        self._after_id = self.after(delay, lambda: self._run_scheduled(function))

    def _run_scheduled(self, function):
        self._after_id = None
        function()

    def set_slider(self, slider, value):
        """Move a slider from code without triggering its callback."""
        self._silent = True
        slider.set(value)
        self._silent = False

    def ask_save_path(self, default_name, kinds):
        """Open a 'Save as' dialog. Returns '' if the user cancels."""
        first_pattern = kinds[0][1].split()[0]          # e.g. "*.png"
        return filedialog.asksaveasfilename(parent=self.app, title="Save image as",
                                            initialfile=default_name,
                                            defaultextension=first_pattern.replace("*", ""),
                                            filetypes=kinds)

    def stem(self):
        """Original filename without its extension (for suggesting save names)."""
        return os.path.splitext(self.app.info["filename"])[0]


# ===========================================================================
# 3. THE PAGES
# ===========================================================================

# ---------------------------------------------------------------------------
# Home / welcome
# ---------------------------------------------------------------------------

class HomePage(Page):
    needs_image = False
    show_header = False

    FEATURES = [
        ("image", "Image Overview", "Load a picture and see its size, colour mode and format."),
        ("pixel", "Pixel Explorer", "Hover over any pixel to read its exact RGB values."),
        ("channels", "RGB Channels", "Split an image into its red, green and blue layers."),
        ("brightness", "Brightness", "Measure average brightness, then change it with a slider."),
        ("histogram", "Histograms", "See how pixel intensities are spread from 0 to 255."),
        ("resize", "Resizing", "Scale an image and watch the pixel count change."),
        ("compress", "JPEG Compression", "Trade file size against picture quality."),
        ("compare", "Comparison", "Put the original next to an altered version."),
        ("learn", "Learn: How It Works", "Plain-language explanations of every idea."),
    ]

    def build(self):
        hero = tk.Frame(self.content, bg=NAVY)
        hero.pack(fill="x")
        inner = tk.Frame(hero, bg=NAVY)
        inner.pack(fill="x", padx=36, pady=34)
        tk.Label(inner, text="IMAGE EXPLORER", font=font(10, "bold"), fg="#7FA8F5",
                 bg=NAVY, anchor="w").pack(fill="x")
        tk.Label(inner, text="Understanding Digital Images\nThrough Computation",
                 font=font(26, "bold"), fg="white", bg=NAVY, anchor="w",
                 justify="left").pack(fill="x", pady=(4, 10))
        WrapLabel(inner, "A computer does not see a picture - it sees a grid of numbers. "
                         "This app lets you open any image and explore those numbers: read single "
                         "pixels, split colour channels, measure brightness, plot histograms, "
                         "resize and compress, and compare the results.",
                  size=11, color="#D5E2FA", bg=NAVY).pack(fill="x", pady=(0, 18))
        tk.Button(inner, text="Open an image to begin", command=self.app.open_image,
                  font=font(12, "bold"), bg=BLUE, fg="white", activebackground=BLUE_DARK,
                  activeforeground="white", relief="flat", bd=0, padx=22, pady=10,
                  cursor="hand2").pack(anchor="w")

        tk.Label(self.content, text="What you can explore", font=font(14, "bold"), fg=NAVY,
                 bg=BG, anchor="w").pack(fill="x", pady=(24, 8))

        grid = tk.Frame(self.content, bg=BG)
        grid.pack(fill="x")
        for column in range(3):
            grid.columnconfigure(column, weight=1, uniform="features")
        for index, (key, name, description) in enumerate(self.FEATURES):
            card = Card(grid)
            card.grid(row=index // 3, column=index % 3, sticky="nsew", padx=6, pady=6)
            tk.Label(card.body, text=name, font=font(11, "bold"), fg=NAVY, bg=CARD,
                     anchor="w").pack(fill="x")
            WrapLabel(card.body, description, size=10, color=MUTED).pack(fill="x", pady=(3, 8))
            make_button(card.body, "Open  >", lambda k=key: self.app.show_page(k),
                        kind="secondary").pack(anchor="w")

        tip = Card(self.content)
        tip.pack(fill="x", pady=(14, 0), padx=6)
        WrapLabel(tip.body, "Tip: no image handy? Run  python make_samples.py  once to create a "
                            "folder of test images, then choose one with 'Open an image'.",
                  size=10, color=MUTED).pack(fill="x")


# ---------------------------------------------------------------------------
# Image overview (upload + file details)
# ---------------------------------------------------------------------------

class ImagePage(Page):
    title = "Image Overview"
    subtitle = "The original image and the facts about it. Every other section works on this picture."

    def build(self):
        row = tk.Frame(self.content, bg=BG)
        row.pack(fill="x")

        left = Card(row, "Original image")
        left.pack(side="left", anchor="n")
        self.box = ImageBox(left.body, 520, 380)
        self.box.pack()
        self.shown_label = tk.Label(left.body, font=font(9), fg=MUTED, bg=CARD)
        self.shown_label.pack(pady=(6, 8))
        make_button(left.body, "Open another image...", self.app.open_image).pack(anchor="w")

        right = Card(row, "File details")
        right.pack(side="left", fill="both", expand=True, padx=(16, 0), anchor="n")
        self.table = InfoTable(right.body, [
            "Filename", "Dimensions", "Total pixels", "Colour mode", "File format",
            "File size", "Raw pixel data"], wrap=260)
        self.table.pack(fill="x")

        stats = Card(self.content, "Quick measurements")
        stats.pack(fill="x", pady=(16, 0))
        self.stats_label = tk.Label(stats.body, font=font(11), fg=TEXT, bg=CARD,
                                    justify="left", anchor="w")
        self.stats_label.pack(fill="x")

        note = Card(self.content, "What am I looking at?")
        note.pack(fill="x", pady=(16, 0))
        WrapLabel(note.body,
                  "To a computer this picture is a table of numbers. 'Dimensions' tells you how many "
                  "columns and rows of pixels the table has. 'Raw pixel data' is the memory needed to "
                  "store every pixel as 3 numbers (red, green, blue) of 1 byte each - compare it with "
                  "the file size to see how much the file format has compressed the image. "
                  "Whatever the original colour mode, Image Explorer converts the picture to RGB so "
                  "that every feature can work with exactly three channels.").pack(fill="x")

    def refresh(self):
        info = self.app.info
        image = self.app.original
        scale = self.box.show_fitted(image)
        self.shown_label.configure(text=f"Shown at {scale * 100:.0f}% of its real size")

        mode_text = str(MODE_TEXT.get(info["mode"], info["mode"]))
        if info["has_alpha"]:
            mode_text += "\nTransparent areas are placed on white."
        raw_bytes = info["width"] * info["height"] * 3
        self.table.set([
            info["filename"],
            f"{info['width']:,} x {info['height']:,} pixels",
            f"{info['pixels']:,}  ({info['pixels'] / 1_000_000:.2f} megapixels)",
            mode_text,
            info["format"],
            f"{info['file_size_text']}  ({info['file_size']:,} bytes)",
            it.format_bytes(raw_bytes),
        ])
        mean_r, mean_g, mean_b = self.app.stats["means"]
        self.stats_label.configure(
            text=f"Average Red: {mean_r:.1f}      Average Green: {mean_g:.1f}      "
                 f"Average Blue: {mean_b:.1f}      "
                 f"Average brightness: {self.app.stats['brightness']:.1f} / 255")


# ---------------------------------------------------------------------------
# Pixel explorer
# ---------------------------------------------------------------------------

class PixelPage(Page):
    title = "Pixel Explorer"
    subtitle = "Move the mouse over the picture to read a pixel. Click to pin the selection; click again to release it."

    CW = 480      # canvas width
    CH = 360      # canvas height
    BAR_W = 250

    def build(self):
        self.scale = 1.0
        self.off_x = 0
        self.off_y = 0
        self.photo = None
        self.zoom_photo = None
        self.shown_size = (self.CW, self.CH)
        self.pinned = False

        row = tk.Frame(self.content, bg=BG)
        row.pack(fill="x")

        left = Card(row, "Image")
        left.pack(side="left", anchor="n")
        self.canvas = tk.Canvas(left.body, width=self.CW, height=self.CH, bg=NAVY,
                                highlightthickness=0, cursor="crosshair")
        self.canvas.pack()
        self.canvas.bind("<Motion>", self.on_move)
        self.canvas.bind("<Button-1>", self.on_click)
        self.status = tk.Label(left.body, font=font(9, "bold"), fg=BLUE, bg=CARD, anchor="w")
        self.status.pack(fill="x", pady=(6, 0))

        right = Card(row, "Selected pixel")
        right.pack(side="left", fill="both", expand=True, padx=(16, 0), anchor="n")
        self.coord_label = tk.Label(right.body, font=font(12, "bold"), fg=NAVY, bg=CARD, anchor="w")
        self.coord_label.pack(fill="x")
        self.rgb_label = tk.Label(right.body, font=font(11), fg=TEXT, bg=CARD, anchor="w")
        self.rgb_label.pack(fill="x", pady=(4, 0))
        self.hex_label = tk.Label(right.body, font=font(10), fg=MUTED, bg=CARD, anchor="w")
        self.hex_label.pack(fill="x")
        self.luma_label = tk.Label(right.body, font=font(10), fg=MUTED, bg=CARD, anchor="w")
        self.luma_label.pack(fill="x", pady=(0, 8))

        self.swatch = tk.Label(right.body, bg="#888888", height=2, width=30, relief="solid", bd=1)
        self.swatch.pack(anchor="w", pady=(0, 10))

        self.bars = tk.Canvas(right.body, width=self.BAR_W, height=96, bg=CARD, highlightthickness=0)
        self.bars.pack(anchor="w")

        tk.Label(right.body, text="Magnified neighbourhood (9 x 9 pixels)", font=font(9),
                 fg=MUTED, bg=CARD, anchor="w").pack(fill="x", pady=(10, 2))
        self.zoom_label = tk.Label(right.body, bg=CARD, bd=1, relief="solid")
        self.zoom_label.pack(anchor="w")

        explain = Card(self.content, "What am I looking at?")
        explain.pack(fill="x", pady=(16, 0))
        WrapLabel(explain.body,
                  "A digital image is a grid of tiny squares called pixels. Each pixel has a position: "
                  "x counts columns from the left and y counts rows from the top, so (0, 0) is the "
                  "top-left corner.\n\n"
                  "Each pixel stores three numbers from 0 to 255 - the intensity of Red, Green and "
                  "Blue light. (255, 0, 0) is pure red, (0, 0, 0) is black and (255, 255, 255) is "
                  "white. Mixing the three intensities gives every other colour. The bars show the "
                  "three numbers; the magnified view lets you see individual pixels as squares."
                  ).pack(fill="x")

    def refresh(self):
        image = self.app.original
        shown, self.scale = it.fit_to_box(image, self.CW, self.CH)
        self.photo = ImageTk.PhotoImage(shown)
        self.off_x = (self.CW - shown.width) // 2
        self.off_y = (self.CH - shown.height) // 2
        self.shown_size = shown.size
        self.canvas.delete("all")
        self.canvas.create_image(self.off_x, self.off_y, image=self.photo, anchor="nw")
        self.pinned = False
        self.update_status()
        self.select(image.width // 2, image.height // 2)   # start with the centre pixel

    # ---- mouse handling ----
    def event_to_pixel(self, event):
        """Convert a mouse position on the canvas to image coordinates (or None)."""
        shown_w, shown_h = self.shown_size
        if not (self.off_x <= event.x < self.off_x + shown_w and
                self.off_y <= event.y < self.off_y + shown_h):
            return None
        image = self.app.original
        x = int((event.x - self.off_x) / self.scale)
        y = int((event.y - self.off_y) / self.scale)
        return min(x, image.width - 1), min(y, image.height - 1)

    def on_move(self, event):
        if self.app.original is None or self.pinned:
            return
        position = self.event_to_pixel(event)
        if position is not None:
            self.select(*position)

    def on_click(self, event):
        if self.app.original is None:
            return
        if self.pinned:
            self.pinned = False
        else:
            position = self.event_to_pixel(event)
            if position is None:
                return
            self.pinned = True
            self.select(*position)
        self.update_status()

    def update_status(self):
        if self.pinned:
            self.status.configure(text="PINNED - click the picture again to release")
        else:
            self.status.configure(text="Hovering - click to pin a pixel")

    # ---- showing the pixel ----
    def select(self, x, y):
        image = self.app.original
        red, green, blue = it.get_pixel(image, x, y)
        luma = it.LUMA_WEIGHTS[0] * red + it.LUMA_WEIGHTS[1] * green + it.LUMA_WEIGHTS[2] * blue
        hex_text = it.pixel_hex(red, green, blue)

        self.coord_label.configure(text=f"Position:  x = {x},  y = {y}")
        self.rgb_label.configure(text=f"R = {red}     G = {green}     B = {blue}")
        self.hex_label.configure(text=f"Hex colour code: {hex_text}")
        self.luma_label.configure(text=f"Brightness of this pixel: {luma:.1f} / 255")
        self.swatch.configure(bg=hex_text)
        self.draw_bars(red, green, blue)

        zoom = it.pixel_zoom(image, x, y, radius=4, cell=20)
        self.zoom_photo = ImageTk.PhotoImage(zoom)
        self.zoom_label.configure(image=self.zoom_photo)

        # Marker on the picture: a black square inside a white one.
        self.canvas.delete("marker")
        cx = self.off_x + (x + 0.5) * self.scale
        cy = self.off_y + (y + 0.5) * self.scale
        self.canvas.create_rectangle(cx - 8, cy - 8, cx + 8, cy + 8, outline="white", width=3, tags="marker")
        self.canvas.create_rectangle(cx - 8, cy - 8, cx + 8, cy + 8, outline="black", width=1, tags="marker")

    def draw_bars(self, red, green, blue):
        """Three horizontal bars showing the pixel's R, G and B values (0-255)."""
        canvas = self.bars
        canvas.delete("all")
        bar_start, bar_max = 24, 160
        for row, (name, value) in enumerate((("R", red), ("G", green), ("B", blue))):
            top = 6 + row * 30
            canvas.create_text(4, top + 10, text=name, anchor="w", font=font(10, "bold"), fill=TEXT)
            canvas.create_rectangle(bar_start, top, bar_start + bar_max, top + 20, fill="#E3E9F3", outline="")
            length = value / 255 * bar_max
            if length > 0:
                canvas.create_rectangle(bar_start, top, bar_start + length, top + 20,
                                        fill=CHANNEL_COLORS[name], outline="")
            canvas.create_text(self.BAR_W - 4, top + 10, text=f"{value} / 255", anchor="e",
                               font=font(10), fill=TEXT)


# ---------------------------------------------------------------------------
# RGB channels
# ---------------------------------------------------------------------------

class ChannelPage(Page):
    title = "RGB Channel Separation"
    subtitle = "A colour image is three greyscale images stacked together. Look at each one on its own."

    EXPLANATIONS = {
        "original": ("The full-colour image. Every pixel stores three numbers - how much Red, Green and "
                     "Blue light to mix. Use the buttons above to look at one of those three numbers at a time."),
        "R": ("The Red channel shows how much red is in each pixel, drawn as a greyscale picture. "
              "White means a lot of red (value near 255); black means almost none (near 0). Red, orange, "
              "yellow, pink and white objects look bright here, while blue and green objects look dark."),
        "G": ("The Green channel shows how much green is in each pixel. Green, yellow, cyan and white objects "
              "look bright. Our eyes are most sensitive to green light, so this channel often looks the most "
              "like an ordinary black-and-white photo."),
        "B": ("The Blue channel shows how much blue is in each pixel. Blue, cyan, magenta and white objects look "
              "bright - skies and water usually stand out - while warm colours such as red and orange look dark. "
              "In many photos this channel contains the most noise."),
    }
    BUTTONS = [("original", "Original"), ("R", "Red"), ("G", "Green"), ("B", "Blue")]

    def build(self):
        self.view_key = "original"
        card = Card(self.content, "Choose a view")
        card.pack(fill="x")

        buttons = tk.Frame(card.body, bg=CARD)
        buttons.pack(anchor="w", pady=(0, 10))
        self.buttons = {}
        for key, label in self.BUTTONS:
            button = make_button(buttons, label, lambda k=key: self.show_view(k), kind="secondary")
            button.pack(side="left", padx=(0, 8))
            self.buttons[key] = button

        self.box = ImageBox(card.body, 720, 400)
        self.box.pack()
        self.caption = tk.Label(card.body, font=font(10, "bold"), fg=NAVY, bg=CARD)
        self.caption.pack(pady=(8, 0))

        explain = Card(self.content, "What does this view show?")
        explain.pack(fill="x", pady=(16, 0))
        self.explain_label = WrapLabel(explain.body, "", size=11)
        self.explain_label.pack(fill="x")
        WrapLabel(explain.body,
                  "\nHow it works: the image is stored in a NumPy array with shape (height, width, 3). "
                  "Taking channel 0, 1 or 2 of the last axis gives a 2-D table of numbers 0-255 - and a "
                  "2-D table of numbers is exactly what a greyscale image is.",
                  size=10, color=MUTED).pack(fill="x")

    def refresh(self):
        self.show_view("original")

    def show_view(self, key):
        self.view_key = key
        image = self.app.original
        if key == "original":
            shown = image
            self.caption.configure(text="Original image (all three channels combined)")
        else:
            shown = it.get_channel_image(image, key)
            mean = self.app.stats["means"][it.CHANNEL_INDEX[key]]
            self.caption.configure(
                text=f"{it.CHANNEL_NAMES[key]} channel as greyscale  -  average intensity {mean:.1f} / 255")
        self.box.show_fitted(shown)
        self.explain_label.configure(text=self.EXPLANATIONS[key])
        for button_key, button in self.buttons.items():
            if button_key == key:
                button.configure(bg=BLUE, fg="white", activebackground=BLUE_DARK, activeforeground="white")
            else:
                button.configure(bg=SOFT_BLUE, fg=NAVY, activebackground="#CBD8EE", activeforeground=NAVY)


# ---------------------------------------------------------------------------
# Brightness
# ---------------------------------------------------------------------------

class BrightnessPage(Page):
    title = "Brightness Analysis"
    subtitle = "Turn the whole picture into one brightness number, then change it and compare."

    GAUGE_W = 420

    def build(self):
        self.adjusted = None

        top = Card(self.content, "Average brightness of the original")
        top.pack(fill="x")
        self.value_label = tk.Label(top.body, font=font(26, "bold"), fg=BLUE, bg=CARD, anchor="w")
        self.value_label.pack(fill="x")
        self.word_label = tk.Label(top.body, font=font(11, "bold"), fg=NAVY, bg=CARD, anchor="w")
        self.word_label.pack(fill="x", pady=(0, 6))
        self.gauge = tk.Canvas(top.body, width=self.GAUGE_W, height=46, bg=CARD, highlightthickness=0)
        self.gauge.pack(anchor="w", pady=(0, 8))
        self.means_label = tk.Label(top.body, font=font(10), fg=MUTED, bg=CARD, anchor="w")
        self.means_label.pack(fill="x")
        WrapLabel(top.body,
                  "\nHow it is calculated:\n"
                  "  1. For every pixel:  brightness = 0.299 x Red + 0.587 x Green + 0.114 x Blue\n"
                  "  2. Add up the brightness of all pixels and divide by the number of pixels.\n"
                  "Green has the biggest weight because the human eye is most sensitive to green light "
                  "and least sensitive to blue. The result runs from 0 (completely black) to 255 (completely white).",
                  size=10).pack(fill="x")

        adjust = Card(self.content, "Adjust the brightness")
        adjust.pack(fill="x", pady=(16, 0))
        controls = tk.Frame(adjust.body, bg=CARD)
        controls.pack(fill="x")
        tk.Label(controls, text="Brightness change\n(-100 = darker, +100 = brighter)", font=font(10),
                 fg=MUTED, bg=CARD, justify="left").pack(side="left", padx=(0, 14))
        self.slider = make_slider(controls, -100, 100, self.on_slider)
        self.slider.pack(side="left")
        make_button(controls, "Reset", lambda: self.reset(), kind="secondary").pack(side="left", padx=(14, 8))
        make_button(controls, "Save adjusted image...", self.save).pack(side="left")

        self.viewer = PairViewer(adjust.body)
        self.viewer.pack(pady=(12, 6))
        self.result_label = tk.Label(adjust.body, font=font(11, "bold"), fg=NAVY, bg=CARD, anchor="w",
                                     justify="left")
        self.result_label.pack(fill="x")
        WrapLabel(adjust.body,
                  "How the slider works: the chosen number is added to the Red, Green and Blue value of "
                  "every pixel, and the result is 'clipped' so it stays between 0 and 255. Bright pixels "
                  "that hit 255 cannot get any brighter - that detail is lost (this is called clipping).",
                  size=10, color=MUTED).pack(fill="x", pady=(6, 0))

    def refresh(self):
        brightness = self.app.stats["brightness"]
        mean_r, mean_g, mean_b = self.app.stats["means"]
        self.value_label.configure(text=f"{brightness:.1f} / 255")
        self.word_label.configure(text=f"{it.describe_brightness(brightness)}  ({brightness / 255 * 100:.0f}% of the way from black to white)")
        self.means_label.configure(text=f"Average Red {mean_r:.1f}    Average Green {mean_g:.1f}    Average Blue {mean_b:.1f}")
        self.draw_gauge(brightness)
        self.set_slider(self.slider, 40)
        self.update_adjusted()

    def draw_gauge(self, value):
        """A black-to-white strip with a marker at the average brightness."""
        canvas = self.gauge
        canvas.delete("all")
        left, width = 10, self.GAUGE_W - 20
        steps = 64
        for i in range(steps):
            grey = round(i / (steps - 1) * 255)
            canvas.create_rectangle(left + i * width / steps, 16, left + (i + 1) * width / steps + 1, 38,
                                    fill=f"#{grey:02x}{grey:02x}{grey:02x}", outline="")
        canvas.create_rectangle(left, 16, left + width, 38, outline=BORDER)
        marker_x = left + value / 255 * width
        canvas.create_polygon(marker_x - 6, 2, marker_x + 6, 2, marker_x, 14, fill=BLUE, outline="")
        canvas.create_text(left, 44, text="0", anchor="sw", font=font(8), fill=MUTED)
        canvas.create_text(left + width, 44, text="255", anchor="se", font=font(8), fill=MUTED)

    def on_slider(self, _value):
        if self._silent or self.app.original is None:
            return
        self.schedule(self.update_adjusted, 120)

    def reset(self):
        if self.app.original is None:
            return
        self.set_slider(self.slider, 0)
        self.update_adjusted()

    def update_adjusted(self):
        image = self.app.original
        offset = int(float(self.slider.get()))
        self.adjusted = it.adjust_brightness(image, offset)
        original_brightness = self.app.stats["brightness"]
        new_brightness = it.average_brightness(self.adjusted)
        self.viewer.show(image, self.adjusted, "Original", f"Adjusted ({offset:+d})")
        self.result_label.configure(
            text=f"Average brightness:  original {original_brightness:.1f}   ->   adjusted {new_brightness:.1f}"
                 f"   (change {new_brightness - original_brightness:+.1f})")

    def save(self):
        if self.adjusted is None:
            return
        path = self.ask_save_path(f"{self.stem()}_brightness.png",
                                  [("PNG image", "*.png"), ("JPEG image", "*.jpg"), ("BMP image", "*.bmp")])
        if path:
            self.app.save_image_safely(self.adjusted, path)


# ---------------------------------------------------------------------------
# Histograms
# ---------------------------------------------------------------------------

class HistogramPage(Page):
    title = "Colour Histograms"
    subtitle = "Count how many pixels have each intensity from 0 (none) to 255 (maximum)."

    def build(self):
        card = Card(self.content, "Histograms of the original image")
        card.pack(fill="x")

        options = tk.Frame(card.body, bg=CARD)
        options.pack(fill="x", pady=(0, 6))
        self.log_var = tk.BooleanVar(value=False)
        tk.Checkbutton(options, text="Logarithmic vertical scale (makes small counts easier to see)",
                       variable=self.log_var, command=self.draw, font=font(10), bg=CARD, fg=TEXT,
                       activebackground=CARD, selectcolor="white", highlightthickness=0,
                       cursor="hand2").pack(side="left")

        self.figure = Figure(figsize=(8.6, 6.0), dpi=100, facecolor=CARD, layout="constrained")
        self.figure_canvas = FigureCanvasTkAgg(self.figure, master=card.body)
        self.figure_canvas.get_tk_widget().pack(fill="x")

        stats = Card(self.content, "Numbers behind the graphs")
        stats.pack(fill="x", pady=(16, 0))
        self.stats_label = tk.Label(stats.body, font=font(10), fg=TEXT, bg=CARD, justify="left", anchor="w")
        self.stats_label.pack(fill="x")

        explain = Card(self.content, "How to read a histogram")
        explain.pack(fill="x", pady=(16, 0))
        WrapLabel(explain.body,
                  "A histogram answers the question: 'how many pixels have this intensity?' The horizontal "
                  "axis runs from 0 (dark) to 255 (bright); the height of each bar is the number of pixels "
                  "with that value.\n\n"
                  "  - A hump on the left means a dark image; a hump on the right means a bright one.\n"
                  "  - A narrow hump means low contrast (flat, washed-out look); a wide spread means high contrast.\n"
                  "  - A tall spike at 0 or 255 means pixels are 'clipped' - pure black or pure white with no detail.\n"
                  "  - If the Red histogram sits further right than the Blue one, the picture has a warm colour cast.\n\n"
                  "A histogram says how many pixels have each value, but not where they are - two very different "
                  "pictures can share the same histogram.").pack(fill="x")

    def refresh(self):
        self.draw()
        histograms = self.app.stats["histograms"]
        lines = []
        for channel in ("R", "G", "B"):
            counts = histograms[channel]
            nonzero = counts.nonzero()[0]
            lines.append(f"{it.CHANNEL_NAMES[channel]:<6}  average {it.histogram_mean(counts):6.1f}   "
                         f"most common value {int(counts.argmax()):3d}   "
                         f"lowest {int(nonzero[0]):3d}   highest {int(nonzero[-1]):3d}")
        self.stats_label.configure(text="\n".join(lines), font=("Consolas", 10))

    def draw(self):
        if self.app.original is None:
            return
        charts.draw_histograms(self.figure, self.app.stats["histograms"], self.log_var.get())
        self.figure_canvas.draw()


# ---------------------------------------------------------------------------
# Resizing
# ---------------------------------------------------------------------------

class ResizePage(Page):
    title = "Image Resizing Experiment"
    subtitle = "Change the number of pixels and see what happens to the picture and its data."

    PRESETS = [25, 50, 75, 100, 150, 200]

    def build(self):
        self.resized = None

        controls = Card(self.content, "Resize settings")
        controls.pack(fill="x")

        presets = tk.Frame(controls.body, bg=CARD)
        presets.pack(anchor="w", pady=(0, 6))
        tk.Label(presets, text="Presets:", font=font(10), fg=MUTED, bg=CARD).pack(side="left", padx=(0, 10))
        for percent in self.PRESETS:
            make_button(presets, f"{percent}%", lambda p=percent: self.use_preset(p),
                        kind="secondary").pack(side="left", padx=(0, 6))

        slider_row = tk.Frame(controls.body, bg=CARD)
        slider_row.pack(fill="x")
        tk.Label(slider_row, text="Scale (% of original\nwidth and height)", font=font(10), fg=MUTED,
                 bg=CARD, justify="left").pack(side="left", padx=(0, 14))
        self.slider = make_slider(slider_row, 10, 200, self.on_slider)
        self.slider.pack(side="left")

        view_row = tk.Frame(controls.body, bg=CARD)
        view_row.pack(fill="x", pady=(6, 0))
        tk.Label(view_row, text="View:", font=font(10), fg=MUTED, bg=CARD).pack(side="left", padx=(0, 10))
        self.view_var = tk.StringVar(value="fit")
        make_radio(view_row, "Fit both in the window", self.view_var, "fit", self.update_view).pack(side="left", padx=(0, 14))
        make_radio(view_row, "Actual pixels (centre at 100%)", self.view_var, "actual", self.update_view).pack(side="left")

        result = Card(self.content, "Original vs resized")
        result.pack(fill="x", pady=(16, 0))
        self.viewer = PairViewer(result.body)
        self.viewer.pack(pady=(0, 10))
        self.info_label = tk.Label(result.body, font=font(10), fg=TEXT, bg=CARD, justify="left", anchor="w")
        self.info_label.pack(fill="x")
        make_button(result.body, "Save resized image...", self.save).pack(anchor="w", pady=(10, 0))

        explain = Card(self.content, "What is happening?")
        explain.pack(fill="x", pady=(16, 0))
        WrapLabel(explain.body,
                  "Resizing creates a new grid of pixels. If you scale the width and height by p%, the number of "
                  "pixels changes by (p/100) x (p/100): at 50% you keep only a quarter of the pixels, at 200% you "
                  "need four times as many.\n\n"
                  "When shrinking, each new pixel is a weighted blend of several old pixels, so fine detail is lost "
                  "for good. When enlarging, the computer has to invent new pixels by estimating them from their "
                  "neighbours (interpolation) - the picture gets bigger, but no real detail is added. This app uses "
                  "the LANCZOS method for shrinking and BICUBIC for enlarging. Try the 'Actual pixels' view to see "
                  "the loss of detail.").pack(fill="x")

    def refresh(self):
        self.set_slider(self.slider, 50)
        self.update_resize()

    def use_preset(self, percent):
        if self.app.original is None:
            return
        self.set_slider(self.slider, percent)
        self.update_resize()

    def on_slider(self, _value):
        if self._silent or self.app.original is None:
            return
        self.schedule(self.update_resize, 150)

    def update_resize(self):
        image = self.app.original
        percent = int(float(self.slider.get()))
        new_w = max(1, round(image.width * percent / 100))
        new_h = max(1, round(image.height * percent / 100))
        if new_w * new_h > MAX_RESIZE_PIXELS:
            self.info_label.configure(
                text=f"A {percent}% copy would be {new_w:,} x {new_h:,} pixels - too large for this demo. "
                     "Please choose a smaller percentage.")
            return
        self.resized = it.resize_image(image, percent)
        self.update_view()

        old_pixels = image.width * image.height
        new_pixels = new_w * new_h
        ratio = new_pixels / old_pixels * 100
        self.info_label.configure(
            text=f"Original:  {image.width:,} x {image.height:,} px  =  {old_pixels:,} pixels"
                 f"   (raw data {it.format_bytes(old_pixels * 3)})\n"
                 f"Resized ({percent}%):  {new_w:,} x {new_h:,} px  =  {new_pixels:,} pixels"
                 f"   (raw data {it.format_bytes(new_pixels * 3)})\n"
                 f"The resized image has {ratio:.1f}% of the original pixels  "
                 f"({percent / 100:.2f} x {percent / 100:.2f} = {(percent / 100) ** 2:.2f}).")

    def update_view(self):
        if self.app.original is None or self.resized is None:
            return
        percent = int(float(self.slider.get()))
        self.viewer.show(self.app.original, self.resized, "Original", f"Resized to {percent}%",
                         view=self.view_var.get())

    def save(self):
        if self.resized is None:
            return
        percent = int(float(self.slider.get()))
        path = self.ask_save_path(f"{self.stem()}_{percent}percent.png",
                                  [("PNG image", "*.png"), ("JPEG image", "*.jpg"), ("BMP image", "*.bmp")])
        if path:
            self.app.save_image_safely(self.resized, path)


# ---------------------------------------------------------------------------
# JPEG compression
# ---------------------------------------------------------------------------

class CompressPage(Page):
    title = "Compression and Image Quality"
    subtitle = "Save the image as a JPEG at different quality settings and see what you gain and what you lose."

    PRESETS = [95, 75, 50, 25, 10]

    def build(self):
        self.jpeg_bytes = None
        self.decoded = None

        controls = Card(self.content, "JPEG settings")
        controls.pack(fill="x")
        presets = tk.Frame(controls.body, bg=CARD)
        presets.pack(anchor="w", pady=(0, 6))
        tk.Label(presets, text="Presets:", font=font(10), fg=MUTED, bg=CARD).pack(side="left", padx=(0, 10))
        for quality in self.PRESETS:
            make_button(presets, f"Quality {quality}", lambda q=quality: self.use_preset(q),
                        kind="secondary").pack(side="left", padx=(0, 6))

        slider_row = tk.Frame(controls.body, bg=CARD)
        slider_row.pack(fill="x")
        tk.Label(slider_row, text="JPEG quality\n(1 = smallest file,\n100 = best quality)", font=font(10),
                 fg=MUTED, bg=CARD, justify="left").pack(side="left", padx=(0, 14))
        self.slider = make_slider(slider_row, 1, 100, self.on_slider)
        self.slider.pack(side="left")
        self.busy_label = tk.Label(slider_row, font=font(10, "bold"), fg=BLUE, bg=CARD)
        self.busy_label.pack(side="left", padx=14)

        view_row = tk.Frame(controls.body, bg=CARD)
        view_row.pack(fill="x", pady=(6, 0))
        tk.Label(view_row, text="View:", font=font(10), fg=MUTED, bg=CARD).pack(side="left", padx=(0, 10))
        self.view_var = tk.StringVar(value="fit")
        make_radio(view_row, "Fit both", self.view_var, "fit", self.update_view).pack(side="left", padx=(0, 14))
        make_radio(view_row, "Actual pixels (centre at 100%)", self.view_var, "actual", self.update_view).pack(side="left", padx=(0, 14))
        make_radio(view_row, "Show the difference", self.view_var, "diff", self.update_view).pack(side="left")

        result = Card(self.content, "Original vs compressed")
        result.pack(fill="x", pady=(16, 0))
        self.viewer = PairViewer(result.body)
        self.viewer.pack(pady=(0, 10))
        self.table = InfoTable(result.body, [
            "Original file", "Uncompressed pixel data", "JPEG at chosen quality",
            "Size reduction", "Image similarity (PSNR)"], wrap=600)
        self.table.pack(fill="x")
        self.note_label = WrapLabel(result.body, "", size=10, color=MUTED)
        self.note_label.pack(fill="x", pady=(6, 0))
        make_button(result.body, "Save as JPEG...", self.save).pack(anchor="w", pady=(10, 0))

        explain = Card(self.content, "What is happening?")
        explain.pack(fill="x", pady=(16, 0))
        WrapLabel(explain.body,
                  "JPEG is a 'lossy' format: it makes files smaller by throwing away information that people "
                  "are least likely to notice. Roughly, it (1) separates brightness from colour and stores the "
                  "colour in less detail, (2) cuts the picture into 8 x 8 blocks, (3) describes each block as a "
                  "mixture of smooth and fine patterns, and (4) rounds the fine patterns more aggressively the "
                  "lower the quality setting. Rounding means the original values cannot be recovered.\n\n"
                  "At high quality the loss is invisible; at low quality you may see blocky squares, blurred "
                  "edges and smudged colours. Use 'Show the difference' to see exactly which pixels changed "
                  "(black = unchanged). PSNR is a number that summarises the difference: higher means the two "
                  "images are more alike.\n\n"
                  "PNG and BMP files are saved without discarding pixel data, and they may contain transparency "
                  "or palettes. JPEG supports neither, so before saving, the picture is converted to plain RGB "
                  "(transparent areas are already placed on white).").pack(fill="x")

    def refresh(self):
        self.set_slider(self.slider, 75)
        self.update_compression()

    def use_preset(self, quality):
        if self.app.original is None:
            return
        self.set_slider(self.slider, quality)
        self.update_compression()

    def on_slider(self, _value):
        if self._silent or self.app.original is None:
            return
        self.schedule(self.update_compression, 250)

    def update_compression(self):
        image = self.app.original
        quality = int(float(self.slider.get()))
        self.busy_label.configure(text="Compressing...")
        self.update_idletasks()

        self.jpeg_bytes = it.compress_to_jpeg_bytes(image, quality)
        self.decoded = it.decode_image_bytes(self.jpeg_bytes)
        self.busy_label.configure(text="")

        info = self.app.info
        jpeg_size = len(self.jpeg_bytes)
        raw_size = image.width * image.height * 3
        vs_file = it.percent_reduction(info["file_size"], jpeg_size)
        vs_raw = it.percent_reduction(raw_size, jpeg_size)
        similarity = it.psnr(image, self.decoded)

        if vs_file >= 0:
            reduction_text = f"{vs_file:.1f}% smaller than the original file   ({vs_raw:.1f}% smaller than the raw pixel data)"
        else:
            reduction_text = (f"{abs(vs_file):.1f}% LARGER than the original file   "
                              f"({vs_raw:.1f}% smaller than the raw pixel data)")
        self.table.set([
            f"{info['file_size_text']}  ({info['format']})",
            it.format_bytes(raw_size),
            f"{it.format_bytes(jpeg_size)}  (quality {quality})",
            reduction_text,
            it.psnr_description(similarity),
        ])
        if vs_file < 0:
            self.note_label.configure(
                text="Why larger? The original file was already efficiently compressed (for example a JPEG "
                     "saved at a lower quality, or a simple PNG). Choose a lower quality to shrink it.")
        else:
            self.note_label.configure(text="")
        self.update_view()

    def update_view(self):
        if self.decoded is None or self.app.original is None:
            return
        quality = int(float(self.slider.get()))
        self.viewer.show(self.app.original, self.decoded, "Original", f"JPEG quality {quality}",
                         view=self.view_var.get())

    def save(self):
        if self.jpeg_bytes is None:
            return
        quality = int(float(self.slider.get()))
        path = self.ask_save_path(f"{self.stem()}_q{quality}.jpg", [("JPEG image", "*.jpg *.jpeg")])
        if not path:
            return
        try:
            with open(path, "wb") as file:          # exactly the bytes whose size is shown above
                file.write(self.jpeg_bytes)
        except OSError as error:
            messagebox.showerror("Could not save", f"The file could not be saved.\n\n{error}", parent=self.app)
            return
        messagebox.showinfo("Saved", f"JPEG saved ({it.format_bytes(len(self.jpeg_bytes))}):\n{path}", parent=self.app)


# ---------------------------------------------------------------------------
# Comparison panel
# ---------------------------------------------------------------------------

class ComparePage(Page):
    title = "Comparison Panel"
    subtitle = "Pick a change, adjust it, and compare the original with the altered version."

    # mode: (button text, slider min, slider max, default, slider label)
    MODES = {
        "brightness": ("Brightness", -100, 100, 50, "Brightness change\n(added to every pixel)"),
        "resize": ("Resize", 10, 200, 40, "Scale (% of original\nwidth and height)"),
        "compress": ("JPEG compression", 1, 100, 20, "JPEG quality\n(1 = smallest file)"),
    }

    def build(self):
        controls = Card(self.content, "What do you want to compare?")
        controls.pack(fill="x")

        mode_row = tk.Frame(controls.body, bg=CARD)
        mode_row.pack(fill="x", pady=(0, 6))
        self.mode_var = tk.StringVar(value="brightness")
        for key, (text, _low, _high, _default, _label) in self.MODES.items():
            make_radio(mode_row, text, self.mode_var, key, self.change_mode).pack(side="left", padx=(0, 18))

        slider_row = tk.Frame(controls.body, bg=CARD)
        slider_row.pack(fill="x")
        self.slider_label = tk.Label(slider_row, font=font(10), fg=MUTED, bg=CARD, justify="left")
        self.slider_label.pack(side="left", padx=(0, 14))
        self.slider = make_slider(slider_row, -100, 100, self.on_slider)
        self.slider.pack(side="left")

        view_row = tk.Frame(controls.body, bg=CARD)
        view_row.pack(fill="x", pady=(6, 0))
        tk.Label(view_row, text="View:", font=font(10), fg=MUTED, bg=CARD).pack(side="left", padx=(0, 10))
        self.view_var = tk.StringVar(value="fit")
        make_radio(view_row, "Fit both", self.view_var, "fit", self.update).pack(side="left", padx=(0, 14))
        make_radio(view_row, "Actual pixels (centre at 100%)", self.view_var, "actual", self.update).pack(side="left", padx=(0, 14))
        make_radio(view_row, "Show the difference", self.view_var, "diff", self.update).pack(side="left")

        result = Card(self.content, "Side by side")
        result.pack(fill="x", pady=(16, 0))
        self.viewer = PairViewer(result.body)
        self.viewer.pack(pady=(0, 10))
        self.table_frame = tk.Frame(result.body, bg=CARD)
        self.table_frame.pack(fill="x")
        self.summary_label = WrapLabel(result.body, "", size=10, color=MUTED)
        self.summary_label.pack(fill="x", pady=(8, 0))

    def refresh(self):
        self.change_mode()

    def change_mode(self):
        """Switch the slider's range and default when the comparison type changes."""
        _text, low, high, default, label = self.MODES[self.mode_var.get()]
        self.slider.configure(from_=low, to=high)
        self.slider_label.configure(text=label)
        self.set_slider(self.slider, default)
        self.update()

    def on_slider(self, _value):
        if self._silent or self.app.original is None:
            return
        delay = 250 if self.mode_var.get() == "compress" else 150
        self.schedule(self.update, delay)

    def make_altered(self, mode, value):
        """Create the altered image. Returns (image, jpeg_size_or_None, title)."""
        image = self.app.original
        if mode == "brightness":
            return it.adjust_brightness(image, value), None, f"Brightness {value:+d}"
        if mode == "resize":
            return it.resize_image(image, value), None, f"Resized to {value}%"
        data = it.compress_to_jpeg_bytes(image, value)
        return it.decode_image_bytes(data), len(data), f"JPEG quality {value}"

    def update(self):
        image = self.app.original
        if image is None:
            return
        mode = self.mode_var.get()
        value = int(float(self.slider.get()))

        if mode == "resize" and image.width * image.height * (value / 100) ** 2 > MAX_RESIZE_PIXELS:
            self.summary_label.configure(text="That scale would create an image that is too large for this demo. "
                                              "Please choose a smaller percentage.")
            return

        altered, jpeg_size, title = self.make_altered(mode, value)
        diff_ok = self.viewer.show(image, altered, "Original", title, view=self.view_var.get())

        # ---- measurement table ----
        for child in self.table_frame.winfo_children():
            child.destroy()
        rows = [
            ("Measurement", "Original", title),
            ("Dimensions", f"{image.width:,} x {image.height:,} px", f"{altered.width:,} x {altered.height:,} px"),
            ("Total pixels", f"{image.width * image.height:,}", f"{altered.width * altered.height:,}"),
            ("Average brightness", f"{self.app.stats['brightness']:.1f}", f"{it.average_brightness(altered):.1f}"),
            ("Raw pixel data", it.format_bytes(image.width * image.height * 3),
             it.format_bytes(altered.width * altered.height * 3)),
        ]
        if jpeg_size is not None:
            rows.append(("File size", self.app.info["file_size_text"], it.format_bytes(jpeg_size)))
        rows.append(("Similarity (PSNR)", "-", it.psnr_description(it.psnr(image, altered))))
        self.build_table(rows)

        # ---- plain-language summary ----
        if mode == "brightness":
            summary = ("Brightness changes the VALUES of the pixels but not how many there are: the "
                       "dimensions and pixel count stay the same, only the average brightness moves.")
        elif mode == "resize":
            summary = ("Resizing changes the NUMBER of pixels, so dimensions and raw data size change. "
                       "Brightness stays almost the same because the colours are the same. A similarity "
                       "score is only possible when both images have the same size.")
        else:
            reduction = it.percent_reduction(self.app.info["file_size"], jpeg_size)
            summary = (f"JPEG keeps the same dimensions and pixel count but stores them in far less space "
                       f"({reduction:.1f}% change versus the original file) by discarding fine detail. "
                       "Lower quality = smaller file but more visible damage.")
        if not diff_ok:
            summary += ("\n\nThe difference view needs two images of the same size, so the normal view is "
                        "shown instead (the resized image has different dimensions).")
        self.summary_label.configure(text=summary)

    def build_table(self, rows):
        self.table_frame.columnconfigure(0, weight=1, uniform="cmp")
        self.table_frame.columnconfigure(1, weight=1, uniform="cmp")
        self.table_frame.columnconfigure(2, weight=2, uniform="cmp")
        for row_number, (name, left, right) in enumerate(rows):
            header = row_number == 0
            background = SOFT_BLUE if header else CARD
            weight = "bold" if header else "normal"
            for column, text in enumerate((name, left, right)):
                color = NAVY if (header or column == 0) else TEXT
                tk.Label(self.table_frame, text=text, font=font(10, weight if column != 0 else "bold"),
                         fg=color, bg=background, anchor="w", justify="left", wraplength=330,
                         padx=8, pady=4).grid(row=row_number, column=column, sticky="nsew")


# ---------------------------------------------------------------------------
# Learn / How it works
# ---------------------------------------------------------------------------

class LearnPage(Page):
    title = "Learn: How It Works"
    subtitle = "Beginner-friendly explanations of every idea used in this project."
    needs_image = False

    TOPICS = [
        ("1.  Digital images and pixels",
         "A digital image is a grid of tiny squares called pixels (short for 'picture elements'). The computer "
         "does not store 'a picture of a tree' - it stores a table of numbers, one entry per pixel. A 1920 x 1080 "
         "image has 1,920 columns and 1,080 rows: 2,073,600 pixels.\n\n"
         "Every pixel has a position (x = column counted from the left, y = row counted from the top, with (0, 0) "
         "in the top-left corner) and a colour.",
         "pixel", "Try it: Pixel Explorer"),
        ("2.  RGB colour representation",
         "Screens make colours by mixing red, green and blue light. Each pixel stores three numbers between 0 "
         "and 255 - the intensity of each colour (8 bits give 256 levels). (255, 0, 0) is red, (0, 255, 0) is "
         "green, (0, 0, 255) is blue, (0, 0, 0) is black and (255, 255, 255) is white. When all three numbers "
         "are equal you get a shade of grey.\n\n"
         "Three numbers with 256 levels each allow 256 x 256 x 256 = 16,777,216 different colours. A colour image "
         "is really three greyscale images - the Red, Green and Blue 'channels' - stacked on top of each other.",
         "channels", "Try it: RGB Channels"),
        ("3.  Image dimensions and resolution",
         "The dimensions of an image are its width and height in pixels. Multiplying them gives the total number "
         "of pixels (often quoted in megapixels). More pixels can record more detail but need more memory: "
         "uncompressed, an image needs width x height x 3 bytes (one byte each for red, green and blue).\n\n"
         "'Resolution' in everyday speech usually means the number of pixels. Print resolution (DPI, dots per "
         "inch) is different: it says how many pixels are squeezed into each inch of paper and does not change "
         "the pixels themselves.",
         "image", "Try it: Image Overview"),
        ("4.  Brightness and pixel intensity",
         "Intensity is the number stored for a channel: 0 means none of that colour and 255 means the maximum. "
         "To describe a pixel with ONE brightness number we combine the channels with weights: "
         "brightness = 0.299 x R + 0.587 x G + 0.114 x B. Green counts most because the human eye is most "
         "sensitive to green. The average brightness of an image is this value averaged over all pixels.\n\n"
         "To brighten an image you add the same number to every channel of every pixel. Values cannot go above "
         "255 or below 0, so they are clipped - and clipped pixels lose their detail.",
         "brightness", "Try it: Brightness"),
        ("5.  Colour histograms",
         "A histogram counts how many pixels have each intensity. The horizontal axis runs from 0 to 255 and the "
         "height of each bar is the number of pixels with that value. A colour histogram draws one for Red, one "
         "for Green and one for Blue.\n\n"
         "It reveals things that are hard to judge by eye: a dark image piles up on the left, a bright image on "
         "the right, a low-contrast image is a narrow hump, and clipped highlights or shadows appear as spikes at "
         "255 or 0. It does not tell you WHERE the pixels are, only how many there are of each value.",
         "histogram", "Try it: Histograms"),
        ("6.  Image resizing",
         "Resizing means building a new grid of pixels. Scaling width and height by p% changes the pixel count by "
         "(p/100)^2, so 50% leaves one quarter of the pixels.\n\n"
         "Shrinking blends groups of old pixels into one new pixel, which permanently loses detail. Enlarging "
         "requires inventing new pixels by estimating them from their neighbours (interpolation). The picture gets "
         "bigger but not sharper, because the extra pixels hold no new information. This app uses LANCZOS "
         "interpolation to shrink and BICUBIC to enlarge.",
         "resize", "Try it: Resizing"),
        ("7.  JPEG compression",
         "A raw image takes a lot of memory, so file formats compress it. PNG compression is lossless (the exact "
         "pixels come back). JPEG is lossy: it reduces file size by discarding detail that human vision is least "
         "likely to notice.\n\n"
         "In outline, JPEG converts colour to brightness plus colour-difference values, stores the colour in lower "
         "detail, splits the image into 8 x 8 pixel blocks, converts each block into a mixture of smooth and fine "
         "patterns (the discrete cosine transform), and then rounds the fine patterns more strongly when the quality "
         "setting is lower. A low quality gives a small file but visible blockiness and blur. JPEG cannot store "
         "transparency, so images with transparent areas are placed on a white background first.",
         "compress", "Try it: JPEG Compression"),
        ("8.  Turning pictures into measurable numbers",
         "A computer cannot 'look' at a picture - but once the picture is a grid of numbers, we can calculate with "
         "it. Averaging the numbers gives brightness. Counting how often each number appears gives a histogram. "
         "Subtracting two images pixel by pixel measures how different they are; PSNR turns that difference into "
         "one score in decibels (higher = more similar).\n\n"
         "In this program NumPy holds the image as an array of shape (height, width, 3), so each of these steps "
         "is just arithmetic on the array. The same idea - measure first, interpret second - is the foundation of "
         "image processing in astronomy, microscopy, medical scans and satellite imaging.",
         "compare", "Try it: Comparison Panel"),
    ]

    def build(self):
        for heading, text, page_key, button_text in self.TOPICS:
            card = Card(self.content, heading)
            card.pack(fill="x", pady=(0, 14))
            WrapLabel(card.body, text, size=11).pack(fill="x")
            make_button(card.body, button_text, lambda k=page_key: self.app.show_page(k),
                        kind="secondary").pack(anchor="w", pady=(10, 0))


# ===========================================================================
# 4. THE MAIN WINDOW
# ===========================================================================

class App(tk.Tk):
    """The main window: a navy sidebar on the left and the current page on the right."""

    NAV = [
        ("home", "Home"),
        ("image", "Image Overview"),
        ("pixel", "Pixel Explorer"),
        ("channels", "RGB Channels"),
        ("brightness", "Brightness"),
        ("histogram", "Histograms"),
        ("resize", "Resizing"),
        ("compress", "JPEG Compression"),
        ("compare", "Comparison"),
        ("learn", "Learn: How It Works"),
    ]

    PAGE_CLASSES = {
        "home": HomePage,
        "image": ImagePage,
        "pixel": PixelPage,
        "channels": ChannelPage,
        "brightness": BrightnessPage,
        "histogram": HistogramPage,
        "resize": ResizePage,
        "compress": CompressPage,
        "compare": ComparePage,
        "learn": LearnPage,
    }

    def __init__(self):
        super().__init__()
        self.title("Image Explorer: Understanding Digital Images Through Computation")
        width = min(1280, self.winfo_screenwidth() - 40)
        height = min(820, self.winfo_screenheight() - 90)
        self.geometry(f"{width}x{height}+20+20")
        self.minsize(1150, 640)
        self.configure(bg=BG)

        # ---- the shared state: ONE image that every page reads ----
        self.original = None      # Pillow image in RGB mode
        self.info = None          # dictionary of facts about the file
        self.stats = None         # averages and histograms
        self.last_dir = SAMPLES_DIR if os.path.isdir(SAMPLES_DIR) else os.path.expanduser("~")

        self.nav_buttons = {}
        self.pages = {}
        self.current_key = None

        self.build_sidebar()
        container = tk.Frame(self, bg=BG)
        container.pack(side="left", fill="both", expand=True)
        for key, page_class in self.PAGE_CLASSES.items():
            self.pages[key] = page_class(container, self)

        # Mouse-wheel scrolling (Windows/macOS use <MouseWheel>, Linux uses Button-4/5).
        self.bind_all("<MouseWheel>", self.on_wheel)
        self.bind_all("<Button-4>", self.on_wheel)
        self.bind_all("<Button-5>", self.on_wheel)

        self.show_page("home")

    # ---- layout ----
    def build_sidebar(self):
        sidebar = tk.Frame(self, bg=NAVY, width=230)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(sidebar, text="Image Explorer", font=font(17, "bold"), fg="white", bg=NAVY,
                 anchor="w").pack(fill="x", padx=20, pady=(24, 0))
        tk.Label(sidebar, text="Digital images, computed", font=font(9), fg="#7FA8F5", bg=NAVY,
                 anchor="w").pack(fill="x", padx=20, pady=(0, 20))

        for key, label in self.NAV:
            button = tk.Button(sidebar, text=label, anchor="w", font=font(11), fg=SIDEBAR_TEXT, bg=NAVY,
                               activebackground=NAVY_LIGHT, activeforeground="white", relief="flat", bd=0,
                               padx=22, pady=9, cursor="hand2", command=lambda k=key: self.show_page(k))
            button.pack(fill="x")
            self.nav_buttons[key] = button

        bottom = tk.Frame(sidebar, bg=NAVY)
        bottom.pack(side="bottom", fill="x", padx=16, pady=18)
        self.status_label = tk.Label(bottom, text="No image loaded", font=font(9), fg=SIDEBAR_TEXT, bg=NAVY,
                                     anchor="w", justify="left", wraplength=190)
        self.status_label.pack(fill="x", pady=(0, 8))
        tk.Button(bottom, text="Open image...", command=self.open_image, font=font(10, "bold"), bg=BLUE,
                  fg="white", activebackground=BLUE_DARK, activeforeground="white", relief="flat", bd=0,
                  padx=14, pady=8, cursor="hand2").pack(fill="x")

    def show_page(self, key):
        if self.current_key is not None:
            self.pages[self.current_key].pack_forget()
        self.current_key = key
        self.pages[key].pack(fill="both", expand=True)
        for nav_key, button in self.nav_buttons.items():
            if nav_key == key:
                button.configure(bg=BLUE, fg="white")
            else:
                button.configure(bg=NAVY, fg=SIDEBAR_TEXT)
        self.pages[key].on_show()

    def on_wheel(self, event):
        page = self.pages.get(self.current_key)
        if page is not None:
            page.scroll.on_wheel(event)

    # ---- loading and saving ----
    def open_image(self):
        """Ask the user for a file, load it, and refresh the whole app."""
        path = filedialog.askopenfilename(
            parent=self, title="Choose an image", initialdir=self.last_dir,
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp"), ("All files", "*.*")])
        if not path:
            return                                   # user pressed Cancel
        self.load_path(path)

    def load_path(self, path):
        self.configure(cursor="watch")
        self.update_idletasks()
        try:
            image, info = it.load_image(path)
            stats = it.compute_basic_stats(image)
        except it.ImageLoadError as error:
            messagebox.showerror("Cannot open this image", str(error), parent=self)
            return
        except Exception as error:                   # safety net: never crash on a bad file
            messagebox.showerror("Something went wrong",
                                 f"The image could not be processed.\n\nDetails: {error}", parent=self)
            return
        finally:
            self.configure(cursor="")

        self.original, self.info, self.stats = image, info, stats
        self.last_dir = os.path.dirname(path)
        self.status_label.configure(
            text=f"{info['filename']}\n{info['width']} x {info['height']} px  |  {info['file_size_text']}")
        for page in self.pages.values():
            page.dirty = True                        # every page must refresh for the new image
        self.show_page("image")

    def save_image_safely(self, image, path):
        """Save an image, showing friendly messages instead of crashing."""
        try:
            it.save_image(image, path)
        except (OSError, ValueError) as error:
            messagebox.showerror("Could not save", f"The image could not be saved.\n\n{error}", parent=self)
            return
        messagebox.showinfo("Saved", f"Image saved to:\n{path}", parent=self)


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
