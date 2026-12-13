"""Optional, paid build step for three fixed public examples. Default is a local preview."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
ASSETS = ROOT / "android/app/src/main/assets"
DEST = ASSETS / "narration"
LANGUAGES = ("en", "kn", "hi")
# Fail closed if anything in the approved public entry changes, including its source.
PUBLIC_HASH = "ecbb011de8d718d49018ef2e57e001fd1ca9afdc59f8572aedfba6ee608e7670"


def read_api_key():
    """Read only the generator key, without exporting anything to other tools."""
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key and ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == "ELEVENLABS_API_KEY":
                key = value.strip().strip("\"'").strip()
                break
    if not key or key == "PASTE_YOUR_KEY_HERE" or not key.isascii() or not key.isprintable() or " " in key:
        raise ValueError("Set ELEVENLABS_API_KEY in the project .env or your shell first.")
    return key


def public_clips():
    entry = json.loads((ROOT / "app/prepared.json").read_text(encoding="utf-8"))["paracetamol.uses.0"]
    if hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest() != PUBLIC_HASH:
        raise ValueError("The public example changed. Review the text and update PUBLIC_HASH first.")
    data = json.loads((ASSETS / "medicines.json").read_text(encoding="utf-8"))
    medicine = next(m for m in data if m["id"] == "paracetamol")
    uses = next(s for s in medicine["sections"] if s["section"] == "uses")
    if uses["chunks"] != [entry["source"]]:
        raise ValueError("The bundled label changed. Check the prepared example.")
    result = []
    for lang in LANGUAGES:
        text = entry[lang]
        path = DEST / f"{lang}-{hashlib.sha256(text.encode()).hexdigest()}.mp3"
        result.append((lang, text, path))
    return result


def plan():
    return [clip for clip in public_clips() if not clip[2].exists()]


def verify_apk(path):
    """Validate the actual distribution artifact without reading any credential."""
    with zipfile.ZipFile(path) as apk:
        if any(Path(name).name == ".env" for name in apk.namelist()):
            raise ValueError("Refusing an APK containing a .env file.")
        if apk.read("assets/prepared.json") != (ROOT / "app/prepared.json").read_bytes():
            raise ValueError("APK contains a different version of the prepared example.")
        for lang, _, clip in public_clips():
            name = f"assets/narration/{clip.name}"
            if name not in apk.namelist():
                raise ValueError(f"Missing {lang} recording in APK.")
            if apk.getinfo(name).compress_type != zipfile.ZIP_STORED:
                raise ValueError(f"Android cannot open the compressed {lang} recording with openFd.")
            if not clip.is_file() or apk.read(name) != clip.read_bytes():
                raise ValueError(f"Packaged {lang} recording does not match the local clip.")
    print("Verified all three bundled recordings. No requests.")


def synthesize(lang, text, voice, key):
    body = json.dumps({"text": text, "model_id": "eleven_v3", "language_code": lang})
    client = http.client.HTTPSConnection("api.elevenlabs.io", timeout=90)
    try:
        client.request("POST", f"/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
                       body, {"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
        response = client.getresponse()
        if response.status != 200 or response.headers.get_content_type() != "audio/mpeg":
            raise ValueError(f"Unexpected response for {lang} (HTTP {response.status}).")
        audio = response.read()
        if len(audio) < 4096 or not (audio.startswith(b"ID3") or audio[:2] in (b"\xff\xfb", b"\xff\xfa")):
            raise ValueError(f"Invalid MP3 for {lang}.")
        return audio
    finally:
        client.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--generate", action="store_true", help="Use ElevenLabs credits for missing clips")
    action.add_argument("--verify-apk", type=Path, help="Check all three offline recordings in a built APK")
    args = parser.parse_args(argv)
    if args.verify_apk is not None:
        return verify_apk(args.verify_apk)
    pending = plan()
    if not pending:
        print("All clips already exist. No requests.")
        return
    total = sum(len(text) for _, text, _ in pending)
    print(f"{len(pending)} missing clips, {total} input characters")
    for lang, text, path in pending:
        print(f"{lang}  {len(text)}  {path.name}")
    if not args.generate:
        print("Preview only. No requests.")
        return
    if total > 1500:
        raise ValueError("Input exceeds the 1500 character limit.")
    key = read_api_key()
    voices = {lang: os.environ.get(f"ELEVENLABS_VOICE_{lang.upper()}", "JBFqnCBsd6RMkjVDRZzb")
              for lang, _, _ in pending}
    if not all(re.fullmatch("[a-zA-Z0-9_-]{1,80}", v) for v in voices.values()):
        raise ValueError("Invalid voice ID.")
    DEST.mkdir(exist_ok=True)
    for lang, text, path in pending:
        audio = synthesize(lang, text, voices[lang], key)
        with tempfile.TemporaryDirectory(dir=DEST) as tmp:
            staged = Path(tmp) / "clip.mp3"
            staged.write_bytes(audio)
            staged.replace(path)
        print(f"Saved {lang}. Listen and check the pronunciation before distributing.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, http.client.HTTPException, zipfile.BadZipFile, KeyError) as exc:
        print(str(exc) if type(exc) is ValueError else "Generation stopped. Check connection and local files.",
              file=sys.stderr)
        sys.exit(1)
