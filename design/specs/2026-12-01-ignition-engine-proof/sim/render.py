"""Produce the shared six-frame strips."""
import argparse
from pathlib import Path

from draw import render_strip
from engines import ENGINES
from scenarios import SCENARIOS, run_scene


def strips(output, keys):
    output.mkdir(parents=True, exist_ok=True)
    for key in keys:
        name, fire, air = ENGINES[key]
        for scene in SCENARIOS:
            render_strip(output / f"{key}_{scene.key}.png", scene, name,
                         run_scene(scene, fire(), air()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--engines", nargs="+", choices=ENGINES, default=list(ENGINES))
    args = parser.parse_args()
    strips(args.output, args.engines)


if __name__ == "__main__":
    main()
