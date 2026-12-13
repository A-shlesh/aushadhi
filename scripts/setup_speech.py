"""Fetch pinned, unmodified public speech artifacts once. Never accesses app or user data."""
import hashlib
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen

DEST = Path(__file__).resolve().parents[1] / 'tools' / 'speech'
SW = 'https://huggingface.co/gnumanth/swanada/resolve/849466cdcac47dcd68c244f3143deb5f257c618b/'
NI = 'https://huggingface.co/gnumanth/ninada/resolve/49d843ebf835318fdcbedcf106d6e8c7fd340278/'
ORT = 'https://raw.githubusercontent.com/microsoft/onnxruntime/v1.23.2/'
FILES = {
    'swanada-swanada_kn_ctc_int8.onnx': (SW+'onnx/swanada_kn_ctc_int8.onnx','7b004368b0aa40336451cfb7141c86c09b85ad511f54b1210c41a9de3fd932ec'),
    'swanada-preprocessor.onnx': (SW+'preprocessor.onnx','aab44917d3d894b2cfa84cffb8ac7ebe04c51540b3f3d565e6a7dc6e2630f859'),
    'swanada-kn_vocab.json': (SW+'vocabularies/kn_vocab.json','268690c5e4d49c09c9a4e26bb9aaeb33aed3752e0728fc7760be659fd0e315f8'),
    'ninada-kn.onnx': (NI+'onnx_mobile/kn.onnx','771e6f42fec5613b311fb422f69af8496294090730627913372bdd9b9ccfd5ab'),
    'ninada-vocabs.json': (NI+'vocabs.json','309e0fadc4240bc84bdab53a50e706d2ddf658778461b69fec56ce517a62f850'),
    'swanada-LICENSE': ('https://raw.githubusercontent.com/hemanth/swanada/ab32d442dd929778a6edf2b11847caa082497c4b/LICENSE','8fc84b9affcd719dd909ac275313f68ace601ea4c295101ad5f6543daa42bc4a'),
    'ninada-LICENSE': ('https://raw.githubusercontent.com/hemanth/ninada/4812293cba2ceae6ee7483ed03164dbb094c5c91/LICENSE','8fc84b9affcd719dd909ac275313f68ace601ea4c295101ad5f6543daa42bc4a'),
    'onnxruntime-android.aar': ('https://repo.maven.apache.org/maven2/com/microsoft/onnxruntime/onnxruntime-android/1.23.2/onnxruntime-android-1.23.2.aar','82048d1f462218adae4ba76477089ab0ba76093d84f733540066db1a8ba6b827'),
    'ort-LICENSE': (ORT+'LICENSE','2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c'),
    'ort-notices.txt': (ORT+'ThirdPartyNotices.txt','e9e90971a8e75a9a8ac0c6412e29c1202d079998389915aa485f46c816c3b4cc'),
}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


if __name__ == '__main__':
    DEST.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in FILES.items():
        path = DEST / name
        if path.exists() and digest(path) == expected:
            continue
        print('Fetching', name, flush=True)
        with tempfile.TemporaryDirectory(dir=DEST) as temp:
            part = Path(temp) / name
            with urlopen(url, timeout=180) as response, part.open('wb') as output:
                shutil.copyfileobj(response, output)
            if digest(part) != expected:
                raise ValueError('Checksum mismatch for ' + name)
            part.replace(path)
    print('Verified all offline speech assets and licenses.')
