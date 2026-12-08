import json
from pathlib import Path
import subprocess
import sys
import unittest


HERE = Path(__file__).resolve().parent


class CaptionMarkSmoke(unittest.TestCase):
    def replay(self, data, size):
        result = subprocess.run([sys.executable, '-B', 'caption_mark.py', '--chunk-size', str(size)],
                                cwd=HERE, input=data, check=True, capture_output=True, timeout=5)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def test_legacy(self):
        data = (HERE / 'fixtures/legacy.ndjson').read_bytes()
        expected = [dict(type='status', reply=0, status='ok', captions=2),
                    dict(type='status', reply=1, status='ok', captions=0)]
        self.assertEqual(self.replay(data, 1), expected)
        self.assertEqual(self.replay(data, 4096), expected)

    def test_completed_captions_in_invalid_reply(self):
        data = b'{"score":90,"hex":"5b22222c22"}\n{"end":true}\n'
        self.assertEqual(self.replay(data, 2),
                         [dict(type='status', reply=0, status='invalid', captions=1)])
