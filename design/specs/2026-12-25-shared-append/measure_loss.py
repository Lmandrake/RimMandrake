#!/usr/bin/env python3
"""How many records does an append on this drive lose? (boundary.md beside this file)

    python3 measure_loss.py FOLDER [--way none|lock|module] [--writers 8] [--each 150] [--readers 2]

FOLDER: a scratch folder on the drive to measure. It makes one file there and leaves it."""
import argparse
import fcntl
import json
import multiprocessing
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../src/RimMandrake/Utils"))
import shared_append  # noqa: E402

MP = multiprocessing.get_context("fork")


def bare(path, data, lock):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        if lock:
            fcntl.flock(fd, fcntl.LOCK_EX)
        os.write(fd, data)
    finally:
        os.close(fd)


WAYS = {"none": lambda p, d: bare(p, d, False), "lock": lambda p, d: bare(p, d, True), "module": shared_append.append}


def writer(way, path, k, n):
    r = random.Random(k)
    for i in range(n):
        WAYS[way](path, (json.dumps({"w": k, "i": i, "x": "y" * r.randint(0, 900)}) + "\n").encode())


def reader(path, stop):
    while not stop.is_set():
        try:
            with open(path, "rb") as f:
                f.read()
            os.stat(path)
        except OSError:
            pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--way", choices=sorted(WAYS), action="append")
    for name, n in (("--writers", 8), ("--each", 150), ("--readers", 2)):
        ap.add_argument(name, type=int, default=n)
    a = ap.parse_args()
    for way in a.way or ("none", "lock", "module"):
        path = os.path.join(a.folder, "loss_%s_%d.jsonl" % (way, os.getpid()))
        stop = MP.Event()
        reads = [MP.Process(target=reader, args=(path, stop)) for _ in range(a.readers)]
        writes = [MP.Process(target=writer, args=(way, path, k, a.each)) for k in range(a.writers)]
        t = time.time()
        for x in reads + writes:
            x.start()
        for x in writes:
            x.join()
        took = time.time() - t
        stop.set()
        for x in reads:
            x.join()
        whole, torn = shared_append.split_torn(shared_append.read(path))
        n = a.writers * a.each
        print("%-6s %d writers, %d readers: %d records written, %d lost, %d torn lines, %.1f ms for each record" % (
            way, a.writers, a.readers, n, n - len({(r["w"], r["i"]) for r in map(json.loads, whole)}), len(torn), took * 1000 / n))


if __name__ == "__main__":
    main()
