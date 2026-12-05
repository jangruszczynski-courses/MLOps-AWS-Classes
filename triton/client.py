"""Classify images with the Triton server and print the top-5 ImageNet labels.

    python client.py ../cat2.jpg                        # local container
    python client.py ../cat2.jpg --url <EC2_IP>:8067    # EC2
"""
import argparse

import numpy as np
import tritonclient.http as httpclient
from PIL import Image

MODEL = "mobilenetv2"
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def preprocess(path: str) -> np.ndarray:
    """Standard ImageNet preprocessing: resize short side to 256, center-crop 224, normalize, HWC -> CHW."""
    img = Image.open(path).convert("RGB")
    w, h = img.size
    scale = 256 / min(w, h)
    img = img.resize((round(w * scale), round(h * scale)), Image.BILINEAR)
    w, h = img.size
    left, top = (w - 224) // 2, (h - 224) // 2
    img = img.crop((left, top, left + 224, top + 224))
    x = (np.asarray(img, dtype=np.float32) / 255.0 - MEAN) / STD
    return x.transpose(2, 0, 1).astype(np.float32)  # (3, 224, 224)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("images", nargs="+", help="up to 8 image files")
    parser.add_argument("--url", default="localhost:8067", help="Triton HTTP endpoint host:port")
    parser.add_argument("--top", type=int, default=5)
    args = parser.parse_args()

    client = httpclient.InferenceServerClient(url=args.url)
    print("server ready:", client.is_server_ready(), "| model ready:", client.is_model_ready(MODEL))

    batch = np.stack([preprocess(p) for p in args.images])  # (N, 3, 224, 224)
    inp = httpclient.InferInput("input", list(batch.shape), "FP32")
    inp.set_data_from_numpy(batch)
    # class_count=k -> Triton returns the top-k as "score:index:label" strings (labels.txt)
    out = httpclient.InferRequestedOutput("output", class_count=args.top)

    result = client.infer(MODEL, inputs=[inp], outputs=[out])
    for path, row in zip(args.images, result.as_numpy("output")):
        print(f"\n{path}")
        for entry in row:
            score, _, label = entry.decode().split(":", 2)
            print(f"  logit {float(score):6.2f}  {label}")


if __name__ == "__main__":
    main()
