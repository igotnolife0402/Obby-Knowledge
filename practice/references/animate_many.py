"""Render several wrap clips in ONE Blender process (no Blender start-up and shader compile per clip).

    blender -b -t 2 --python practice/references/animate_many.py -- <frames root> <path_NN.json> [<path_NN.json> ...]
    blender -b -t 2 --python practice/references/animate_many.py -- - <path.json>::<frames folder> [...]

Each path_NN.json is rendered by animate_wrap.py into <frames root>/vNN, exactly as if it had its own process.
An argument "@list.txt" reads one argument per line from that file. With "-" as the root, every argument names its own frames folder after "::", so one process can render clips that
belong to different videos (make_batch.py).
"""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:]
root, paths = args[0], []
for a in args[1:]:                       # @file: one clip argument per line (long batches, Windows command-line limit)
    if a.startswith("@"):
        with open(a[1:], encoding="utf-8") as f:
            paths += [line for line in f.read().splitlines() if line.strip()]
    else:
        paths.append(a)
head = sys.argv[:sys.argv.index("--")]
for p in paths:
    if "::" in p:
        p, out = p.split("::", 1)
    else:
        out = os.path.join(root, "v" + os.path.splitext(os.path.basename(p))[0].split("_")[1])
    sys.argv = head + ["--", p, out]
    runpy.run_path(os.path.join(HERE, "animate_wrap.py"), run_name="__main__")
    print("rendered", out, flush=True)
