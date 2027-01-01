"""Explicit, one-time asset installation. Never imported by the application."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

root = Path(__file__).resolve().parent
manifest = json.loads((root / "api/minilm.json").read_text())
base = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/"
folder = root / ".search-model"
folder.mkdir(exist_ok=True)
for name, digest in manifest["files"].items():
    path = folder / name
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
        continue
    remote = name.replace("onnx_", "onnx/").replace("1_Pooling_", "1_Pooling/")
    url = ("https://www.apache.org/licenses/LICENSE-2.0.txt" if name == "LICENSE"
           else base + manifest["revision"] + "/" + remote)
    with urlopen(url, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit("Unexpected content for " + name)
    temp = folder / (name + ".part")
    temp.write_bytes(data)
    temp.replace(path)
print("Verified MiniLM assets", manifest["revision"])
