#!/usr/bin/env python3
"""Small cases deciding the study's cover arithmetic; no pipeline policy is changed."""
import unittest
from study import greedy_cover, command_groups


class CoverStudy(unittest.TestCase):
    def test_red_check_is_kept_and_greedy_covers_members(self):
        cover = {'red': {'a'}, 'pair': {'b', 'c'}, 'one': {'b'}, 'other': {'c'}}
        chosen, missing = greedy_cover(cover, {'a', 'b', 'c'}, {'red'})
        self.assertEqual(chosen, {'red', 'pair'})
        self.assertEqual(missing, set())

    def test_batch_cost_can_choose_more_rows_for_fewer_commands(self):
        cover = {'a': {'1', '2'}, 'b': {'1', '3'}, 'c': {'2', '4'}, 'd': {'3'}, 'e': {'4'}}
        groups = {'a': 'solo', 'b': 'batch', 'c': 'batch', 'd': 'd', 'e': 'e'}
        plain, _ = greedy_cover(cover, set('1234'), set())
        batch, _ = greedy_cover(cover, set('1234'), set(), groups)
        self.assertEqual(len(plain), 3)
        self.assertEqual(batch, {'b', 'c'})
        self.assertEqual(len({groups[t] for t in batch}), 1)

    def test_uncovered_member_is_reported(self):
        chosen, missing = greedy_cover({'x': {'a'}}, {'a', 'b'}, set())
        self.assertEqual((chosen, missing), ({'x'}, {'b'}))

    def test_bare_script_is_not_a_batch(self):
        tests = {t: {'command': c} for t, c in [('x', 'src/a.py'), ('y', 'src/a.py'),
                 ('a', 'python3 proof_all.py --live'), ('b', 'python3 proof_all.py --live')]}
        groups = command_groups(tests)
        self.assertNotEqual(groups['x'], groups['y'])
        self.assertEqual(groups['a'], groups['b'])


if __name__ == '__main__':
    unittest.main()
