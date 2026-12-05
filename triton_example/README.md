# Triton + ONNX Runtime on EC2 (t3.large)

MobileNetV2 (ImageNet, 14 MB ONNX) served on CPU by NVIDIA Triton, shipped as a Docker image through Amazon ECR.

```
triton_example/
├── model_repository/mobilenetv2/   # Triton's expected layout:
│   ├── config.pbtxt                #   inputs/outputs, batching, CPU instance
│   ├── labels.txt                  #   1000 ImageNet class names
│   └── 1/model.onnx                #   model version 1
├── Dockerfile                      # Triton base image + model repo
├── download_model.py               # (re)downloads model.onnx + labels.txt
├── push_to_ecr.py                  # boto3: create ECR repo, docker login, push
└── client.py                       # preprocess image -> infer -> top-5 labels
```

## 0. Prerequisites (laptop)

- Docker with ~30 GB free disk
- AWS credentials: `aws configure` (IAM user with `AmazonEC2ContainerRegistryFullAccess`)
- Python env, from the repo root: `uv sync`

## 1. Build and test locally

```bash
cd triton_example
docker build --platform linux/amd64 -t triton-mobilenet .
docker run --rm -p 8067:8067 -p 8002:8002 triton-mobilenet
```

Wait for `Started HTTPService at 0.0.0.0:8067`, then in a second terminal:

```bash
curl localhost:8067/v2/models/mobilenetv2         # model metadata (PowerShell: curl.exe)
uv run python client.py ../cat2.jpg
```

## 2. Push to ECR

```bash
uv run python push_to_ecr.py --region <region>    # your region, e.g. us-east-1
```

This creates the `triton-mobilenet` repository if it doesn't exist, logs Docker in with a token from boto3, pushes the image, and prints the two commands to run on EC2.

## 3. Launch the EC2 instance

- AMI **Ubuntu 24.04**, type **t3.large**, root volume **50 GB gp3** (the default 8 GB is too small)
- Security group inbound: **22** (SSH) and **8067** (Triton HTTP), both from *My IP*
- IAM role with **`AmazonEC2ContainerRegistryReadOnly`**, so the instance can pull from ECR without access keys. You can attach it later under *Actions → Security → Modify IAM role*.

## 4. Run Triton on EC2

```bash
ssh -i <key>.pem ubuntu@<EC2_IP>
sudo apt-get update && sudo apt-get install -y docker.io
sudo snap install aws-cli --classic

# the two commands printed by push_to_ecr.py:
aws ecr get-login-password --region <region> | sudo docker login --username AWS --password-stdin <account>.dkr.ecr.<region>.amazonaws.com
sudo docker run -d --name triton --restart unless-stopped -p 8067:8067 -p 8002:8002 <account>.dkr.ecr.<region>.amazonaws.com/triton-mobilenet:latest

sudo docker logs -f triton      # wait for "Started HTTPService"
```

## 5. Call it from your laptop

```bash
uv run python client.py ../cat2.jpg --url <EC2_IP>:8067
```

## Hints

- **Image size.** The Triton base image is about 9.5 GB compressed: it bundles CUDA, TensorRT and every backend, even though we only use ONNX Runtime on CPU. The first push over home Wi-Fi is slow, so start it before class. The EC2 pull is fast because it stays inside the region.
- **Port 8067:** Triton's default HTTP port is 8000. The Dockerfile moves it to 8067 with `--http-port=8067`, so change it there if you need another port.
- **`Connection reset by peer`:** Docker forwards the port, but Triton isn't listening on it. Check the `Started HTTPService at ...` log line, and rebuild the image after any Dockerfile change.
- **Apple Silicon:** always build with `--platform linux/amd64`, because t3 instances are x86.
- **`NVIDIA Driver was not detected`** in the logs is expected on t3. Triton just runs on CPU.
- **`no basic auth credentials`** on pull: the ECR token lasts 12 h. Rerun the `docker login` line.
- **Preprocessing happens in the client** (resize, crop, normalize). Triton only runs the ONNX graph. Exercise: move it server-side with a Python-backend model and an ensemble.
- **Scores are logits**, not probabilities, because the model has no softmax layer.
- **Explore:** `curl <EC2_IP>:8067/v2/models/mobilenetv2/config`. Prometheus metrics are at `<EC2_IP>:8002/metrics` (open 8002 in the security group).
- **Swap the model:** replace `1/model.onnx`, match the input/output names and dims in `config.pbtxt` (inspect them at [netron.app](https://netron.app)), rebuild, then push with `--tag v2`.
- **Cleanup:** a t3.large costs about $0.08/h, so stop or terminate it after class. Delete the repository with `aws ecr delete-repository --repository-name triton-mobilenet --force` (ECR storage is about $0.10/GB-month).
