"""Regression tests for the Caption Mark word-evidence rule and streaming."""

import json
import os
import select
import subprocess
import sys
import time
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
REVIEW = (HERE / "fixtures" / "review.ndjson").read_bytes()
REVIEW_LINES = REVIEW.splitlines(keepends=True)

EXPECTED_REVIEW = [
    {"type": "mark", "reply": 0, "caption": 0, "start": 0, "end": 2, "weak_tokens": 2},
    {"type": "mark", "reply": 0, "caption": 0, "start": 8, "end": 9, "weak_tokens": 2},
    {"type": "mark", "reply": 0, "caption": 2, "start": 0, "end": 3, "weak_tokens": 2},
    {"type": "status", "reply": 0, "status": "ok", "captions": 3},
    {"type": "mark", "reply": 1, "caption": 0, "start": 0, "end": 4, "weak_tokens": 2},
    {"type": "status", "reply": 1, "status": "invalid", "captions": 0},
    {"type": "status", "reply": 2, "status": "ok", "captions": 1},
]


def replay(data, chunk_size):
    result = subprocess.run(
        [sys.executable, "-B", "caption_mark.py", "--chunk-size", str(chunk_size)],
        cwd=HERE, input=data, check=True, capture_output=True, timeout=30)
    return [json.loads(line) for line in result.stdout.splitlines()]


class ReviewFixture(unittest.TestCase):
    def test_exact_receipts_at_every_chunk_size(self):
        for size in (1, 7, 4096, 65536):
            with self.subTest(chunk_size=size):
                self.assertEqual(replay(REVIEW, size), EXPECTED_REVIEW)

    def test_many_is_not_marked_but_cross_token_characters_are(self):
        rows = replay(REVIEW, 4096)
        marks = [(r["caption"], r["start"], r["end"], r["weak_tokens"])
                 for r in rows if r["type"] == "mark" and r["reply"] == 0]
        self.assertEqual(marks, [(0, 0, 2, 2), (0, 8, 9, 2), (2, 0, 3, 2)])
        # The single-token "many" word at caption 0 positions [3,7) is absent.
        self.assertNotIn((0, 3, 7, 1), marks)

    def test_reply_one_keeps_redo_mark_but_is_invalid(self):
        rows = replay(REVIEW, 1)
        self.assertIn(
            {"type": "mark", "reply": 1, "caption": 0, "start": 0, "end": 4,
             "weak_tokens": 2}, rows)
        self.assertIn(
            {"type": "status", "reply": 1, "status": "invalid", "captions": 0}, rows)
        self.assertIn(
            {"type": "status", "reply": 2, "status": "ok", "captions": 1}, rows)


class StreamingPipe(unittest.TestCase):
    def test_first_mark_flows_after_separator_without_end(self):
        proc = subprocess.Popen(
            [sys.executable, "-B", "caption_mark.py", "--chunk-size", "4096"],
            cwd=HERE, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE)
        try:
            # Rows 0..3 build `["A` + the split JSON escape for 🙂.
            proc.stdin.write(b"".join(REVIEW_LINES[0:4]))
            proc.stdin.flush()
            # Nothing may be emitted before the word reaches a separator.
            ready, _, _ = select.select([proc.stdout.fileno()], [], [], 0.2)
            self.assertFalse(ready, "mark emitted before the word closed")

            t0 = time.monotonic()
            proc.stdin.write(REVIEW_LINES[4])  # the lone space token row
            proc.stdin.flush()
            deadline = t0 + 5.0
            line = b""
            while time.monotonic() < deadline and not line:
                ready, _, _ = select.select([proc.stdout.fileno()], [], [], 0.5)
                if ready:
                    line = proc.stdout.readline()
            elapsed = time.monotonic() - t0
            self.assertTrue(line, "first mark never arrived while pipe stayed open")
            self.assertLess(elapsed, 2.0, f"first mark took {elapsed:.3f}s")
            self.assertEqual(
                json.loads(line),
                {"type": "mark", "reply": 0, "caption": 0, "start": 0,
                 "end": 2, "weak_tokens": 2})
        finally:
            proc.stdin.close()
            proc.wait(timeout=10)
            proc.stdout.close()
            proc.stderr.close()


class LongWordMemory(unittest.TestCase):
    def test_32mib_word_marks_and_rss_budget(self):
        producer = subprocess.Popen(
            [sys.executable, "-B", str(HERE / "fixtures" / "load.py")],
            cwd=HERE, stdout=subprocess.PIPE)
        consumer = subprocess.Popen(
            [sys.executable, "-B", "caption_mark.py", "--chunk-size", "4096"],
            cwd=HERE, stdin=producer.stdout, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE)
        producer.stdout.close()
        peak_kb = 0
        status = Path(f"/proc/{consumer.pid}/status")
        while consumer.poll() is None:
            try:
                for text in status.read_text().splitlines():
                    if text.startswith("VmHWM:"):
                        peak_kb = max(peak_kb, int(text.split()[1]))
            except FileNotFoundError:
                pass
            time.sleep(0.01)
        out = consumer.stdout.read()
        err = consumer.stderr.read().decode()
        consumer.stdout.close()
        consumer.stderr.close()
        producer.wait(timeout=60)
        producer.stdout.close()
        self.assertEqual(consumer.returncode, 0, err)
        rows = [json.loads(line) for line in out.splitlines()]
        self.assertEqual(rows, [
            {"type": "mark", "reply": 0, "caption": 0, "start": 0, "end": 2,
             "weak_tokens": 2},
            {"type": "mark", "reply": 0, "caption": 0, "start": 3,
             "end": 33554437, "weak_tokens": 2},
            {"type": "mark", "reply": 0, "caption": 0, "start": 33554438,
             "end": 33554440, "weak_tokens": 2},
            {"type": "status", "reply": 0, "status": "ok", "captions": 1},
        ])
        if os.path.exists("/proc"):
            self.assertLess(peak_kb, 32 * 1024, f"peak RSS {peak_kb} KiB")


if __name__ == "__main__":
    unittest.main()
