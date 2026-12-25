"""Opt-in model setup. Only this command downloads dependencies and public weights."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen

REV = "2c4055b12046f11709e9df2c122e59ffbdc2f900"
BASE = "https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/" + REV
FILES = {
    "model_quantized.onnx": "66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc",
    "tokenizer.json": "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441",
}
HOME = Path.home() / ".local" / "share" / "will-of-fire" / "minilm-v1"
RUNTIME = HOME / f"py{sys.version_info.major}.{sys.version_info.minor}"


def checked(file):
    h = hashlib.sha256()
    with file.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    if h.hexdigest() != FILES[file.name]:
        raise ValueError(f"Model verification failed for {file.name}")


def install(source=None):
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HOME) as stage:
        for name in FILES:
            path = HOME / name
            if path.exists():
                checked(path)
                continue
            target = Path(stage) / name
            if source:
                shutil.copyfile(source / name, target)
            else:
                remote = "/onnx/" if name.endswith(".onnx") else "/"
                with urlopen(BASE + remote + name, timeout=120) as src, target.open("wb") as out:
                    shutil.copyfileobj(src, out)
            checked(target)
            target.replace(path)
        if not RUNTIME.exists():
            libs = Path(stage) / "runtime"
            subprocess.run([sys.executable, "-I", "-m", "pip", "install", "--only-binary=:all:",
                            "--ignore-installed", "--target", str(libs), "numpy>=1.26,<3",
                            "onnxruntime>=1.20,<2", "tokenizers>=0.21,<1"], check=True)
            libs.rename(RUNTIME)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import semantic
    if len(semantic.encode(["Will of Fire"])[0]) != 384:
        raise ValueError("Unexpected encoder dimensions.")
    (RUNTIME / "ready").write_text(REV, encoding="ascii")
    print("Local model enabled for", sys.executable, "in", HOME)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true", required=True,
                        help="download and verify multilingual MiniLM and install CPU dependencies")
    parser.add_argument("--from-dir", type=Path, help="read the two model files from here instead")
    try:
        install(parser.parse_args().from_dir)
    except (OSError, ValueError, RuntimeError, ImportError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Model setup failed: {exc}")
