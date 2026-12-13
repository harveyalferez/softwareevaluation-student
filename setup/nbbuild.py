"""Tiny helper to build .ipynb files from lists of (kind, text) cells."""
import textwrap
from pathlib import Path

import nbformat

NB_DIR = Path(__file__).resolve().parent.parent / "notebooks"


def md(text):
    return ("md", text)


def code(text):
    return ("code", text)


def build(filename, cells):
    nb = nbformat.v4.new_notebook()
    nb.metadata["kernelspec"] = {"name": "softeval", "display_name": "Python (softeval)",
                                 "language": "python"}
    nb.metadata["language_info"] = {"name": "python"}
    for kind, text in cells:
        text = textwrap.dedent(text).strip("\n")
        if kind == "md":
            nb.cells.append(nbformat.v4.new_markdown_cell(text))
        else:
            nb.cells.append(nbformat.v4.new_code_cell(text))
    path = NB_DIR / filename
    nbformat.write(nb, path)
    print("wrote", path, len(nb.cells), "cells")
    return path
