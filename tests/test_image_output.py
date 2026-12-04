import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from dropforge import PRESETS, run_conversion


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires ffmpeg and ffprobe")
class LiteralImageOutputTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        source = self.directory / "fixture.bmp"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=blue:size=32x32",
             "-frames:v", "1", str(source)],
            check=True,
        )
        self.source = source.rename(self.directory / "trip%02d.bmp")

    def test_all_image_presets_write_one_image_at_literal_output_path(self):
        for preset in (preset for preset in PRESETS if preset.kind == "image"):
            with self.subTest(preset=preset.id):
                before = set(self.directory.iterdir())
                result = run_conversion(self.source, preset)
                expected = self.directory / f"trip%02d{preset.suffix}{preset.output_ext}"
                self.assertEqual(result.output_path, expected)
                self.assertEqual(set(self.directory.iterdir()) - before, {expected})
                dimensions = subprocess.check_output(
                    ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                     "stream=width,height", "-of", "csv=p=0", str(expected)],
                    text=True,
                )
                self.assertEqual(dimensions.strip(), "32,32")

    def test_existing_literal_and_numbered_names_are_not_overwritten(self):
        preset = next(preset for preset in PRESETS if preset.id == "img_png")
        existing = self.directory / "trip%02d_converted.png"
        existing.write_bytes(b"existing literal file")
        numbered = self.directory / "trip01_converted_1.png"
        numbered.write_bytes(b"existing numbered file")

        result = run_conversion(self.source, preset)

        self.assertEqual(result.output_path, self.directory / "trip%02d_converted_1.png")
        self.assertEqual(existing.read_bytes(), b"existing literal file")
        self.assertEqual(numbered.read_bytes(), b"existing numbered file")


if __name__ == "__main__":
    unittest.main()
