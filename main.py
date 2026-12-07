#!/usr/bin/env python3
"""Entry point for the Astral Age Sprint bounty.

make.fun runs this program in a sandbox (Python 3.13, standard library
only, no network). It copies the sheet of stills from this entry's own
video, keyframes.jpg, to the output path and prints that path.
"""

import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    out_path = os.path.join(out_dir, "entry.png")
    os.makedirs(out_dir, exist_ok=True)
    shutil.copyfile(os.path.join(here, "keyframes.jpg"), out_path)
    print(out_path)


if __name__ == "__main__":
    main()
