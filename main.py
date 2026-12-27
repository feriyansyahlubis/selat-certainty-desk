"""Entrypoint for the make.fun program/v1 harness (Python 3.13).

Copies PREDICTED.json from the repository root to
/output/PREDICTED.json, byte for byte.  The harness runs this twice
and expects identical output; there is no network and no secret here.
"""
import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(here, "PREDICTED.json")
    os.makedirs("/output", exist_ok=True)
    shutil.copyfile(src, "/output/PREDICTED.json")


if __name__ == "__main__":
    main()
