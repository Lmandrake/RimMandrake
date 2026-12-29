#!/usr/bin/env python3
"""lore_meaning.py: the search by meaning of ./lore, on this machine, with no outside service.

Two small models in ONNX form: one turns a text into a vector, one reads a question beside a line and scores the pair.
They run on the processor through onnxruntime, in a Python of their own (`<home>/venv`), so no system package is needed.
`setup()` makes that Python and fetches the models once; each file is held to its sha256.
A question uses THREADS processors for a moment. A big batch (the first reading of a machine) goes to the graphics card when
there is one with room (`card()`), in a second Python made for it; else it runs on LOW threads at the lowest priority.
Page: design/specs/2026-12-28-lore-database/boundary.md.
"""
import fcntl
import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request

THREADS, LOW = 3, 2          # the Conductor, 2026-12-28: a refresh on six threads held back the other runs of the machine
CARD_PACKAGES = ["onnxruntime-gpu[cuda,cudnn]==1.32.0", "tokenizers==0.23.3", "numpy"]
CARD_MODEL = ("Xenova/bge-small-en-v1.5", "ea104dacec62c0de699686887e3f920caeb4f3e3", "onnx/model.onnx",
              "828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35")     # the same model, not shortened to 8 bits: the card runs that form 60 times faster
CARD_ROOM_MB = 3000         # budget: danger=a game or the art program on the card runs out of memory; the batch itself is held to 2 GB
PACKAGES = ["onnxruntime==1.32.0", "tokenizers==0.23.3", "numpy"]
HUB = "https://huggingface.co/%s/resolve/%s/%s"
MODELS = {
    "embed": ("Xenova/bge-small-en-v1.5", "ea104dacec62c0de699686887e3f920caeb4f3e3", {
        "onnx/model_quantized.onnx": "6c9c6101a956d62dfb5e7190c538226c0c5bb9cb27b651234b6df063ee7dbfe4",
        "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"}),
    "pair": ("Xenova/ms-marco-MiniLM-L-6-v2", "a09144355adeed5f58c8ed011d209bf8ee5a1fec", {
        "onnx/model_quantized.onnx": "e9d8ebf845c413e981c175bfe49a3bfa9b3dcce2a3ba54875ee5df5a58639fbe",
        "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"}),
}
ASK = "Represent this sentence for searching relevant passages: "      # what this model wants before a question
DIM = 384


class CouldNotLook(Exception):
    pass


def home():
    """-> the folder of the lore file of this machine: on the Linux disk, because the Windows drive is slow."""
    if os.environ.get("RM_LORE_HOME"):
        return os.environ["RM_LORE_HOME"]
    if os.path.isdir(os.path.expanduser("~/rm")):
        return os.path.expanduser("~/rm/lore")
    helper = os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")
    r = subprocess.run([sys.executable, helper], capture_output=True, text=True, timeout=60)     # budget: danger=a hung drive holds each question; longest=1s
    if r.returncode or not r.stdout.strip():
        raise CouldNotLook("no home for the lore file: set RM_LORE_HOME (%s)" % (r.stderr or r.stdout).strip())
    return os.path.join(r.stdout.strip(), "lore")


def python():
    return os.path.join(home(), "venv", "bin", "python")


def model_dir(kind):
    repo, rev, _ = MODELS[kind]
    return os.path.join(home(), "models", "%s-%s" % (repo.split("/")[1], rev[:8]))


def missing():
    """-> what of the setup is not there yet, as one text; "" when all is there."""
    if not os.path.exists(python()):
        return "this machine has no Python for the models"
    for kind, (_, _, files) in MODELS.items():
        for name in files:
            if not os.path.exists(os.path.join(model_dir(kind), os.path.basename(name))):
                return "the model file %s is not on this machine" % name
    return ""


def _make_python(venv, packages):
    uv, its = shutil.which("uv") or shutil.which(os.path.expanduser("~/.local/bin/uv")), os.path.join(venv, "bin", "python")
    for step in ([[uv, "venv", "-q", "--allow-existing", venv], [uv, "pip", "install", "-q", "--python", its, *packages]] if uv else
                 [[sys.executable, "-m", "venv", venv], [its, "-m", "pip", "install", "-q", *packages]]):
        r = subprocess.run(step, capture_output=True, text=True, timeout=3600)     # budget: danger=a dead network holds the setup for good; longest=70s
        if r.returncode:
            raise CouldNotLook("the Python for the models could not be made: %s" % (r.stderr or r.stdout).strip()[-300:])  # cut-ok: the end of the error names its cause


def _fetch(repo, rev, name, want, path):
    if os.path.exists(path):
        with open(path, "rb") as fh:
            if hashlib.file_digest(fh, "sha256").hexdigest() == want:
                return
    try:
        with urllib.request.urlopen(HUB % (repo, rev, name), timeout=120) as r:     # budget: danger=a dead network holds the setup for good; longest=9s
            data = r.read()
    except OSError as e:
        raise CouldNotLook("the model file %s could not be fetched: %s" % (name, e)) from e
    if hashlib.sha256(data).hexdigest() != want:
        raise CouldNotLook("the model file %s is not the file that was tested (sha256 differs)" % name)
    with open(path + ".tmp", "wb") as fh:
        fh.write(data)
    os.replace(path + ".tmp", path)


def setup():
    """Make the Python and fetch the models. A second caller waits for the first. CouldNotLook: the cause."""
    os.makedirs(home(), exist_ok=True)
    with open(os.path.join(home(), "setup.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if missing():
            _make_python(os.path.join(home(), "venv"), PACKAGES)
        for kind, (repo, rev, files) in MODELS.items():
            os.makedirs(model_dir(kind), exist_ok=True)
            for name, want in files.items():
                _fetch(repo, rev, name, want, os.path.join(model_dir(kind), os.path.basename(name)))


def card():
    """-> the Python that runs a big batch on the graphics card, or "" (no card, no room on it, or no way to use it)."""
    smi = next((p for p in ("/usr/lib/wsl/lib/nvidia-smi", shutil.which("nvidia-smi")) if p and os.path.exists(p)), None)
    if not smi:
        return ""
    try:
        r = subprocess.run([smi, "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=30)    # budget: danger=a hung driver holds the refresh; longest=1s
        if r.returncode or int(r.stdout.split()[0]) < CARD_ROOM_MB:
            return ""
        its = os.path.join(home(), "card", "bin", "python")
        if not os.path.exists(os.path.join(home(), "card", "ready")):
            _make_python(os.path.join(home(), "card"), CARD_PACKAGES)
            repo, rev, name, want = CARD_MODEL
            _fetch(repo, rev, name, want, os.path.join(model_dir("embed"), "model.onnx"))
            with open(os.path.join(home(), "card", "ready"), "w"):
                pass
        return its
    except (OSError, ValueError, IndexError, subprocess.SubprocessError, CouldNotLook):
        return ""


class Model:
    def __init__(self, kind, threads=0, length=256):
        gone = missing()
        if gone:
            raise CouldNotLook(gone + " (repair: ./lore setup)")
        try:
            import numpy
            import onnxruntime
            import tokenizers
        except ImportError as e:
            raise CouldNotLook("%s (repair: ./lore setup)" % e) from e
        self.np = numpy
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads or THREADS
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")     # a thread that waits gives its processor back
        folder, name, where = model_dir(kind), "model_quantized.onnx", ["CPUExecutionProvider"]
        self.batch = 32
        if os.environ.get("RM_LORE_CARD") and kind == "embed":
            onnxruntime.preload_dlls()
            name, where, self.batch = "model.onnx", [("CUDAExecutionProvider", {"gpu_mem_limit": 2 * 2 ** 30}), "CPUExecutionProvider"], 64
        try:
            self.session = onnxruntime.InferenceSession(os.path.join(folder, name), options, providers=where)
            self.words = tokenizers.Tokenizer.from_file(os.path.join(folder, "tokenizer.json"))
        except Exception as e:
            raise CouldNotLook("could not load the %s model: %s (repair: ./lore setup)" % (kind, e)) from e
        if len(where) > 1 and self.session.get_providers()[0] != where[0][0]:
            raise CouldNotLook("the graphics card did not take the model")
        self.words.enable_truncation(length)
        self.words.enable_padding()
        self.wants = {i.name for i in self.session.get_inputs()}

    def run(self, texts):
        np, got = self.np, self.words.encode_batch(texts)
        feed = {"input_ids": np.array([g.ids for g in got], dtype=np.int64),
                "attention_mask": np.array([g.attention_mask for g in got], dtype=np.int64),
                "token_type_ids": np.array([g.type_ids for g in got], dtype=np.int64)}
        return self.session.run(None, {k: v for k, v in feed.items() if k in self.wants})[0]


class Embedder(Model):
    def __init__(self, threads=0):
        super().__init__("embed", threads)

    def vectors(self, texts):
        """-> an int8 array, one row of DIM for each text; a dot product of two rows is the likeness, times 127 * 127."""
        np = self.np
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))      # texts of one length together: less padding
        out = np.zeros((len(texts), DIM), dtype=np.int8)
        for at in range(0, len(order), self.batch):
            part = order[at:at + self.batch]
            v = self.run([texts[i] for i in part])[:, 0]
            v = v / np.linalg.norm(v, axis=1, keepdims=True)
            out[part] = np.clip(np.round(v * 127 * 2.5), -127, 127)       # no part of these unit vectors is near 1: use the room
        return out

    def question(self, text):
        v = self.run([ASK + text])[0, 0]
        return v / self.np.linalg.norm(v)


class Pairs(Model):
    def __init__(self, threads=0):
        super().__init__("pair", threads, length=192)

    def scores(self, question, texts):
        """-> how well each text answers the question: a number, about -11 (nothing) to +10."""
        if not texts:
            return []
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        out = [0.0] * len(texts)
        for at in range(0, len(order), 16):
            part = order[at:at + 16]
            for i, s in zip(part, self.run([(question, texts[i]) for i in part])[:, 0]):
                out[i] = float(s)
        return out
