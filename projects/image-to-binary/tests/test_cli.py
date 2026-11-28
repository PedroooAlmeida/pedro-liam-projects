import base64
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "image_to_binary.py"
# A tiny PNG fixture; tests need no imaging library.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8"
    "/x8AAwMCAO+jWZkAAAAASUVORK5CYII="
)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.image = self.root / "original image.png"
        self.image.write_bytes(PNG)

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            capture_output=True, check=False,
        )

    def test_known_sha256_vector_and_bit_order(self):
        # Published SHA-256("abc") test vector, independent of our implementation.
        self.image.write_bytes(b"abc")
        result = self.run_cli(self.image)
        expected = format(int(
            "ba7816bf8f01cfea414140de5dae2223"
            "b00361a396177a9cb410ff61f20015ad", 16,
        ), "0256b").encode("ascii") + b"\n"
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, expected)
        self.assertEqual(result.stderr, b"")

    def test_repeated_png_and_renamed_copy_are_identical(self):
        copy = self.root / "renamed.jpeg"
        shutil.copyfile(self.image, copy)
        os.utime(copy, (1000000000, 1000000000))
        results = [self.run_cli(path) for path in [self.image, self.image, copy]]
        for result in results:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(result.stdout), 257)
            self.assertEqual(set(result.stdout[:-1]), {ord("0"), ord("1")})
            self.assertEqual(result.stdout[-1:], b"\n")
        self.assertEqual(results[0].stdout, results[1].stdout)
        self.assertEqual(results[0].stdout, results[2].stdout)

    def test_changed_bytes_change_result(self):
        before = self.run_cli(self.image)
        self.image.write_bytes(PNG + b"changed bytes")
        after = self.run_cli(self.image)
        self.assertEqual(before.returncode, 0)
        self.assertEqual(after.returncode, 0)
        self.assertNotEqual(before.stdout, after.stdout)

    def test_base64_encodes_same_digest(self):
        binary = self.run_cli(self.image)
        compact = self.run_cli(self.image, "--format", "base64")
        self.assertEqual(compact.returncode, 0, compact.stderr)
        self.assertRegex(compact.stdout, rb"^[A-Za-z0-9_-]{43}\n$")
        digest = base64.urlsafe_b64decode(compact.stdout.strip() + b"=")
        self.assertEqual(digest, int(binary.stdout.strip(), 2).to_bytes(32, "big"))

    def test_streams_file_larger_than_chunk(self):
        # Compare to a separate system SHA-256 utility where available.
        if shutil.which("shasum") is None:
            self.skipTest("shasum unavailable")
        self.image.write_bytes(PNG * 40000)
        expected = subprocess.run(
            ["shasum", "-a", "256", str(self.image)],
            capture_output=True, check=True,
        ).stdout.split()[0]
        result = self.run_cli(self.image)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(f"{int(result.stdout.strip(), 2):064x}".encode(), expected)

    def test_missing_empty_and_directory_inputs_fail_cleanly(self):
        empty = self.root / "empty.png"
        empty.touch()
        for path in [self.root / "missing.png", empty, self.root]:
            with self.subTest(path=path):
                result = self.run_cli(path)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"image-to-binary:", result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)

    def test_output_matches_stdout_and_is_private(self):
        output = self.root / "password.txt"
        result = self.run_cli(self.image, "-o", output)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(output.read_bytes(), self.run_cli(self.image).stdout)
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(output.stat().st_mode) & 0o077, 0)

    def test_existing_output_and_source_are_not_overwritten(self):
        output = self.root / "existing.txt"
        output.write_bytes(b"keep me")
        for path in [output, self.image]:
            with self.subTest(path=path):
                original = path.read_bytes()
                result = self.run_cli(self.image, "-o", path)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(path.read_bytes(), original)

    def test_invalid_format_fails(self):
        result = self.run_cli(self.image, "--format", "unknown")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
