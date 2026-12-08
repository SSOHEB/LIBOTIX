"""Synthetic inputs only; verifies deterministic draft construction, not recovery."""
import hashlib
import subprocess
import unittest

from recovery_edit_probe import build_patch

SOURCE = 'def parse_empty(value):\n    return value.strip()\n'
DIGEST = hashlib.sha256(SOURCE.encode()).hexdigest()


class EditTests(unittest.TestCase):
    def test_valid_patch_parses_without_applying(self):
        edits = [{'old': '    return value.strip()\n', 'new': '    if value is None:\n        return ""\n    return value.strip()\n'}]
        patch = build_patch('adapter.py', SOURCE, DIGEST, edits)
        result = subprocess.run(['git', 'apply', '--numstat', '-'], input=patch, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(build_patch('adapter.py', SOURCE, DIGEST, edits), patch)

    def test_ambiguous_missing_and_stale(self):
        source = 'same\nsame\n'; digest = hashlib.sha256(source.encode()).hexdigest()
        for before in ('same\n', 'absent'):
            with self.assertRaises(ValueError):
                build_patch('a.py', source, digest, [{'old': before, 'new': 'x\n'}])
        overlapping = 'aaa\n'
        with self.assertRaises(ValueError):
            build_patch('a.py', overlapping, hashlib.sha256(overlapping.encode()).hexdigest(), [{'old': 'aa', 'new': 'x'}])
        with self.assertRaises(ValueError):
            build_patch('a.py', SOURCE, '0' * 64, [{'old': 'return', 'new': 'yield'}])

    def test_invalid_paths(self):
        for path in ('../x', '/etc/passwd', '.git/config', 'x/.GIT/config', 'a//b', 'C:/x', 'a/../x', 'a\\b'):
            with self.assertRaises(ValueError):
                build_patch(path, SOURCE, DIGEST, [{'old': 'return', 'new': 'yield'}])

    def test_conflicting_edits(self):
        with self.assertRaises(ValueError):
            build_patch('a.py', SOURCE, DIGEST, [{'old': 'return value', 'new': 'yield value'}, {'old': 'value.strip()', 'new': 'x'}])

    def test_reject_unsupported_and_noop(self):
        with self.assertRaises(ValueError):
            build_patch('a.py', SOURCE, DIGEST, [{'old': 'return', 'new': 'return'}])
        with self.assertRaises(ValueError):
            build_patch('a.py', SOURCE, DIGEST, [])


if __name__ == '__main__':
    unittest.main()
