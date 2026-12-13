"""No request to any voice service in this suite."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from scripts import make_narration as voice


class NarrationTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        dest = patch.object(voice, "DEST", Path(directory.name))
        dest.start()
        self.addCleanup(dest.stop)
        env = patch.object(voice, "ENV_FILE", Path(directory.name) / ".env")
        env.start()
        self.addCleanup(env.stop)

    def test_local_key_and_environment_override(self):
        with patch.dict(voice.os.environ, {}, clear=True):
            voice.ENV_FILE.write_text('OTHER=ignore\nELEVENLABS_API_KEY="dummy"\n', encoding="utf-8-sig")
            self.assertEqual(voice.read_api_key(), "dummy")
            voice.os.environ["ELEVENLABS_API_KEY"] = "override"
            self.assertEqual(voice.read_api_key(), "override")

    def test_placeholder_never_reaches_speech_service(self):
        voice.ENV_FILE.write_text("ELEVENLABS_API_KEY=PASTE_YOUR_KEY_HERE\n", encoding="utf-8")
        with patch.dict(voice.os.environ, {}, clear=True), patch.object(voice, "synthesize") as client:
            with redirect_stdout(StringIO()), self.assertRaises(ValueError):
                voice.main(["--generate"])
            client.assert_not_called()

    def test_preview_and_missing_key_are_free(self):
        with patch.dict(voice.os.environ, {}, clear=True), patch.object(voice, "synthesize") as client:
            with redirect_stdout(StringIO()):
                voice.main([])
                with self.assertRaises(ValueError):
                    voice.main(["--generate"])
            client.assert_not_called()

    def test_generation_uses_only_three_fixed_clips_and_skips_existing(self):
        jobs = voice.plan()
        self.assertEqual([lang for lang, _, _ in jobs], ["en", "kn", "hi"])
        self.assertEqual(sum(len(text) for _, text, _ in jobs), 934)
        with patch.dict(voice.os.environ, {"ELEVENLABS_API_KEY": "fake"}, clear=True), \
                patch.object(voice, "synthesize", return_value=b"fixture") as client, redirect_stdout(StringIO()):
            voice.main(["--generate"])
            voice.main(["--generate"])
            self.assertEqual(3, client.call_count)
            self.assertEqual([(j[0], j[1]) for j in jobs], [c.args[:2] for c in client.call_args_list])
            self.assertEqual([], voice.plan())

    def test_invalid_response_never_becomes_an_asset(self):
        with patch.object(voice.http.client, "HTTPSConnection") as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.headers.get_content_type.return_value = "audio/mpeg"
            response.read.return_value = b"X" * 5000
            with self.assertRaises(ValueError):
                voice.synthesize("kn", "test", "demo", "fake")
            response.read.return_value = bytes.fromhex("fffb") + b"X" * 5000
            self.assertTrue(voice.synthesize("kn", "test", "demo", "fake"))

    def test_distribution_check_needs_exact_uncompressed_audio_and_no_key(self):
        path = voice.DEST / "demo.apk"
        clips = voice.public_clips()
        for _, text, clip in clips:
            clip.write_bytes(text.encode())

        def package(skip=None, compression=zipfile.ZIP_STORED, env=False):
            with zipfile.ZipFile(path, "w", compression=compression) as apk:
                apk.write(voice.ROOT / "app/prepared.json", "assets/prepared.json")
                for lang, _, clip in clips:
                    if lang != skip:
                        apk.write(clip, "assets/narration/" + clip.name)
                if env:
                    apk.writestr("assets/.env", "dummy")

        with patch.object(voice, "read_api_key", side_effect=AssertionError), \
                patch.object(voice, "synthesize", side_effect=AssertionError), redirect_stdout(StringIO()):
            package()
            voice.main(["--verify-apk", str(path)])
            package(skip="kn")
            with self.assertRaisesRegex(ValueError, "Missing kn"):
                voice.verify_apk(path)
            package(compression=zipfile.ZIP_DEFLATED)
            with self.assertRaisesRegex(ValueError, "compressed"):
                voice.verify_apk(path)
            package(env=True)
            with self.assertRaisesRegex(ValueError, ".env"):
                voice.verify_apk(path)
            package()
            clips[0][2].write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "does not match"):
                voice.verify_apk(path)
