# Local modes

Display modes that live only on this Pi: put `<id>_display.py` here (lowercase letters and digits)
and it shows up on the Modes page. Name it in its first lines:

    # name: My Mode
    # description: What it shows

Optional preview for the Modes page: `<id>_32x32.png` / `<id>_64x32.png` next to it.
Everything in this folder except this README is ignored by git and kept by software updates.
Write the mode like the built-in ones (`from utils import Display, run`, a class with `fps` and `frame()`).
