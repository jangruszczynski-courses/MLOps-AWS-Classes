# MLOps on AWS: class examples

Two ways to put code into production on AWS, both built from a Docker image stored in Amazon ECR.

| Example | What it shows |
|---|---|
| [`triton_example/`](triton_example/) | **Host a model on EC2.** Take an ONNX image classifier (MobileNetV2), package it in a Docker image with NVIDIA Triton Inference Server, push the image to ECR, run it on an EC2 instance, and call it over HTTP from your laptop. |
| [`lambda-example/`](lambda-example/) | **Deploy to AWS Lambda.** Package a Python function as a container image, push it to ECR, create a Lambda function from it, and invoke it with boto3 or through a public Function URL. The demo function writes a file to S3. Model code would be deployed the same way. |

Each folder has its own README with step-by-step instructions.
