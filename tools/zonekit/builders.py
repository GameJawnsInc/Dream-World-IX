"""An index of the shared Blender builders, so a room can ask what exists before it makes its own.

The art library is four files and about 12,700 lines (the paths are ``LIBS``). Reading them whole for one room costs an
agent a good part of its memory, and rooms have built a second version of something the library already had. This reads
the files with ``ast``, never runs them, and prints each builder's name, arguments and the start of its docstring. What a
scene's Stage can do itself (``S.ground``, ``S.scatter``) is listed as well.
"""
from __future__ import annotations

import ast

from . import registry as R

# how a scene reaches it -> the file
LIBS = {
    "K": "studies/aerie-campaign/artpass/kit.py",               # Highgale's kit
    "K.A": "studies/village-cave-campaign/artpass/lib.py",      # Black Lantern Village's library
    "K.B": "studies/field-painting/vivi-house/bl_lib.py",       # Vivi's house: the mesh batch, the Stage, the materials
    "blockout": "studies/village-cave-campaign/blockout/bl_block.py",
}


def entries(libs=None):
    """(how a scene reaches it, name, arguments, the docstring's start, the whole of it, line) for every public function and
    every public method of a Stage."""
    for where, rel in (libs or LIBS).items():
        path = R.REPO / rel
        if not path.is_file():
            continue
        body = ast.parse(path.read_text(encoding="utf-8")).body
        stages = [(f"S ({where})", n) for c in body if isinstance(c, ast.ClassDef) and c.name == "Stage" for n in c.body]
        for at, node in [(where, n) for n in body] + stages:
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                doc = " ".join((ast.get_docstring(node) or "").split())
                first = doc if len(doc) <= 170 else doc[:170].rsplit(" ", 1)[0] + " ..."
                args = ", ".join(a.arg for a in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs) if a.arg != "self")
                yield at, node.name, args, first, doc, f"{rel}:{node.lineno}"


def find(words, libs=None):
    """The builders whose name or docstring has every word, those with a word in the name first."""
    words = [w.lower() for w in words]
    got = [e for e in entries(libs) if all(w in (e[1] + " " + e[4]).lower() for w in words)]
    return sorted(got, key=lambda e: (not any(w in e[1].lower() for w in words), e[0], e[1]))
