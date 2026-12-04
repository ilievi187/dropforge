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
                self.assertEqual(self.image_dimensions(expected), "32,32")

    def image_dimensions(self, image):
        # Probe the converted bytes so old ffprobe versions cannot expand % in
        # the filename themselves and accidentally test a different file.
        return subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height", "-of", "csv=p=0", "-i", "pipe:0"],
            input=image.read_bytes(),
        ).decode().strip()

    def test_literal_input_wins_over_existing_numbered_input(self):
        decoy = self.directory / "trip01.bmp"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:size=48x48",
             "-frames:v", "1", str(decoy)],
            check=True,
        )
        preset = next(preset for preset in PRESETS if preset.id == "img_png")

        result = run_conversion(self.source, preset)

        self.assertEqual(self.image_dimensions(result.output_path), "32,32")
        self.assertEqual(self.image_dimensions(decoy), "48,48")

    def test_literal_percent_in_parent_directory(self):
        folder = self.directory / "media%02d"
        folder.mkdir()
        source = self.source.rename(folder / "photo.bmp")
        preset = next(preset for preset in PRESETS if preset.id == "img_png")

        result = run_conversion(source, preset)

        self.assertEqual(result.output_path, folder / "photo_converted.png")
        self.assertEqual(self.image_dimensions(result.output_path), "32,32")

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
