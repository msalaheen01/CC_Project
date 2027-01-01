"""Local-only CPU inference. No network loaders, ORM, query logging or persistent vectors."""
import hashlib
import json
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parents[1] / ".search-model"
MANIFEST = json.loads(Path(__file__).with_name("minilm.json").read_text())
WEIGHTS = "onnx_model_quint8_avx2.onnx"


class Encoder:
    def __init__(self):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.np = np
        ort.disable_telemetry_events()
        for name in ("tokenizer.json", WEIGHTS):
            if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != MANIFEST["files"][name]:
                raise ValueError("Local model integrity check failed")
        config = Tokenizer.from_file(str(ROOT/"tokenizer.json"))
        config.padding = config.truncation = None
        self.tokenizer = config.compile()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.session = ort.InferenceSession(str(ROOT/WEIGHTS), opts, providers=["CPUExecutionProvider"])

    def encode(self, text):
        np = self.np
        ids = self.tokenizer.encode(text, add_special_tokens=False).ids
        chunks = []
        # No padding: the mean of all unmasked positions includes CLS and SEP.
        for start in range(0, max(1, len(ids)), 222):
            x = np.array([[101, *ids[start:start+254], 102]], dtype=np.int64)
            hidden, = self.session.run(["last_hidden_state"], dict(
                input_ids=x, attention_mask=np.ones_like(x), token_type_ids=np.zeros_like(x)))
            vector = hidden[0].mean(axis=0)
            norm = np.linalg.norm(vector)
            if not np.isfinite(norm) or not norm:
                raise ValueError("Invalid local embedding")
            chunks.append(vector / norm)
            if start+254 >= len(ids):
                break
        return np.stack(chunks)


class Index:
    """One bounded-lifetime working set per process. Cache keys never authorize results."""
    def __init__(self, encoder):
        self.encoder = encoder
        self.entries = {}
        self.lock = Lock()

    def sync(self, documents):
        # Each document is encoded separately so unrelated records cannot affect
        # dynamic quantization, even when different users query concurrently.
        entries = {}
        for pk, title, description in sorted(documents):
            text = title + "\n" + description
            digest = hashlib.sha256(text.encode()).digest()
            old = self.entries.get(pk)
            entries[pk] = old if old and old[0] == digest else (digest, self.encoder.encode(text))
        self.entries = entries

    def scores(self, documents, query):
        with self.lock:
            self.sync(documents)
            q = self.encoder.encode(query)[0]
            return {pk: float((vectors @ q).max()) for pk, (_, vectors) in self.entries.items()}


_lock = Lock()
_index = None


def local_index():
    global _index
    with _lock:
        if _index is None:
            _index = Index(Encoder())
        return _index
