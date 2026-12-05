# NVIDIA Triton Inference Server + ONNX Runtime backend, serving MobileNetV2 (ImageNet).
# Runs fine without a GPU (e.g. EC2 t3.large): the CUDA libraries in the base image are just unused.
FROM nvcr.io/nvidia/tritonserver:26.10-py3

COPY model_repository /models

# 8067 = HTTP/REST (Triton's default 8000 moved), 8001 = gRPC, 8002 = Prometheus metrics
EXPOSE 8067 8001 8002

CMD ["tritonserver", "--model-repository=/models", "--http-port=8067"]
