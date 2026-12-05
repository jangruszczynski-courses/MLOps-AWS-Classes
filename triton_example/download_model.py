"""Download MobileNetV2 (ONNX, ImageNet, ~14 MB) + ImageNet labels into the Triton model repository.

    python download_model.py
"""
import urllib.request
from pathlib import Path

ZOO = "https://github.com/onnx/models/raw/main/validated/vision/classification"
MODEL_URL = f"{ZOO}/mobilenet/model/mobilenetv2-12.onnx"
LABELS_URL = "https://raw.githubusercontent.com/onnx/models/main/validated/vision/classification/synset.txt"

model_dir = Path(__file__).parent / "model_repository" / "mobilenetv2"
(model_dir / "1").mkdir(parents=True, exist_ok=True)

print("downloading", MODEL_URL)
urllib.request.urlretrieve(MODEL_URL, model_dir / "1" / "model.onnx")

# synset.txt lines look like "n01440764 tench, Tinca tinca" -> keep only the readable part.
# Triton maps line N of labels.txt to class index N.
print("downloading", LABELS_URL)
synset = urllib.request.urlopen(LABELS_URL).read().decode().splitlines()
labels = "\n".join(line.split(" ", 1)[1] for line in synset) + "\n"
(model_dir / "labels.txt").write_text(labels, encoding="utf-8", newline="\n")  # LF even on Windows

print("done ->", model_dir)
