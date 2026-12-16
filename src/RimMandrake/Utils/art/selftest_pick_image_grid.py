#!/usr/bin/env python3
"""The quick-scroll grid keeps complete decisions and their original picture pixels.
Different amounts of whitespace and title wrapping may vary. Tile identity guards
against rescaling, omitted pictures and wrong placement in the combined grid.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

import pick_image
from selftest_pick_image import _fixture


def t_one_scroll_grid_keeps_each_decision_and_picture():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        question, refs, labels = _fixture(root)
        labels['order'] = ['Row_One', 'Row_Icon', 'Row_Two']
        regular = pick_image.build(question, refs, root / 'regular', 's', labels=labels, root=root)
        grid = pick_image.build(question, refs, root / 'grid', 's', labels=labels, root=root,
                                max_height=700, grid=True)
        assert len(grid) == 1, 'the scroll grid is one image even when ordinary sheets need parts'
        output = grid[0]
        rows = output['rows']
        assert [row['key'] for row in rows] == labels['order']
        assert output['size'][0] > regular[0]['size'][0], 'decisions occupy two columns without shrinking'
        with Image.open(output['path']) as combined, Image.open(regular[0]['path']) as original:
            assert combined.size == tuple(output['size'])
            assert rows[0]['tiles'][0]['box'][1] >= output['title_bottom']
            assert rows[1]['tiles'][1]['box'][0] >= pick_image.WIDTH + pick_image.GAP
            for column, (before, after) in enumerate(zip(regular[0]['rows'], rows)):
                assert len(before['tiles']) == len(after['tiles'])
                if before['tiles']:
                    # Both pictured decisions start in the first band. Their text ends above the pictures.
                    old_y = min(t['box'][1] for t in before['tiles'] if t.get('box'))
                    new_y = min(t['box'][1] for t in after['tiles'] if t.get('box'))
                    x = column * (pick_image.WIDTH + pick_image.GAP)
                    top = output['rows_top']
                    expected = original.crop((0, old_y - (new_y - top), pick_image.WIDTH, old_y))
                    actual = combined.crop((x, top, x + pick_image.WIDTH, new_y))
                    assert ImageChops.difference(actual, expected).getbbox() is None, (
                        f"{before['key']} keeps its heading and labels")
                for old, new in zip(before['tiles'], after['tiles']):
                    for key in ('box', 'small_box'):
                        if not old.get(key):
                            continue
                        box = new[key]
                        assert 0 <= box[0] < box[2] <= combined.width
                        assert 0 <= box[1] < box[3] <= combined.height
                        actual = combined.crop(box)
                        expected = original.crop(old[key])
                        assert actual.size == expected.size, 'grid preserves the picture size'
                        assert ImageChops.difference(actual, expected).getbbox() is None, 'grid draws the right picture'
            last = combined.crop((0, combined.height - 100, pick_image.WIDTH, combined.height))
            ground = Image.new('RGB', last.size, pick_image.GROUND)
            assert ImageChops.difference(last, ground).getbbox(), 'the final text-only decision is drawn'
        assert rows[2]['key'] == 'Row_Two' and not rows[2]['tiles'], 'text-only decisions remain visible'
        (root / 'labels.json').write_text(json.dumps({'s': labels}))
        cli = subprocess.run([sys.executable, str(Path(pick_image.__file__)), '--dir', str(root),
                              '--labels', str(root / 'labels.json'), '--root', str(root),
                              '--out', str(root / 'cli'), '--grid'], capture_output=True, text=True)
        assert cli.returncode == 0, cli.stderr
        assert cli.stdout.count('WROTE ') == 1
        with Image.open(root / 'cli' / 's_pick.png') as picture:
            assert picture.size == combined.size
        print('PASS one scroll grid keeps each decision and picture')


def t_empty_grid_writes_one_title_only_picture():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        question = root / 's.question.json'
        refs = root / 's.references.json'
        question.write_text(json.dumps({'label': 'No remaining choices', 'rows': {}, 'options': []}))
        refs.write_text('{}')
        parts = pick_image.build(question, refs, root, 's', grid=True)
        assert len(parts) == 1, 'an empty grid still writes one picture'
        part = parts[0]
        assert part['rows'] == []
        with Image.open(root / 's_pick.png') as picture:
            assert picture.width == 2 * pick_image.WIDTH + pick_image.GAP
            ink = ImageChops.difference(picture, Image.new('RGB', picture.size, pick_image.GROUND)).getbbox()
            assert ink and ink[3] <= part['rows_top'], 'only the title is drawn'
        print('PASS empty grid writes one title-only picture')


def t_ordinary_pick_images_still_split_by_decision():
    result = subprocess.run([sys.executable, str(Path(__file__).with_name('selftest_pick_image.py'))],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    print('PASS ordinary pick images still split by decision')


def main():
    t_one_scroll_grid_keeps_each_decision_and_picture()
    t_empty_grid_writes_one_title_only_picture()
    t_ordinary_pick_images_still_split_by_decision()
    return 0


if __name__ == '__main__':
    sys.exit(main())
