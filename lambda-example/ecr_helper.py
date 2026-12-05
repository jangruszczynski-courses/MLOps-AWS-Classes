import base64
import os
import shlex
import subprocess

import boto3

# Command used to invoke Docker. Defaults to the Docker engine inside WSL
# (Windows cwd is mapped to /mnt/c/..., so the "." build context still works).
# Override with the DOCKER_CMD env var, e.g. DOCKER_CMD="docker" for a native
# Docker install or DOCKER_CMD="wsl -d Ubuntu docker" for a specific distro.
DOCKER_CMD = shlex.split(os.environ.get("DOCKER_CMD", "wsl docker"))

# AWS named profile (from ~/.aws/config) used for every boto3 client.
# Pass profile=None to fall back to boto3's default credential chain.
DEFAULT_PROFILE = None  # e.g. "my-profile"; None = default credentials


def _client(service: str, region: str, profile: str | None):
    return boto3.Session(profile_name=profile, region_name=region).client(service)


def get_or_create_repository(
    repository_name: str, region: str, profile: str | None = DEFAULT_PROFILE
) -> str:
    """
    Return the URI of an ECR repository, creating it if it doesn't exist yet.
    """
    ecr = _client("ecr", region, profile)
    try:
        response = ecr.describe_repositories(repositoryNames=[repository_name])
        uri = response["repositories"][0]["repositoryUri"]
        print(f"Repository already exists: {uri}")
        return uri
    except ecr.exceptions.RepositoryNotFoundException:
        response = ecr.create_repository(
            repositoryName=repository_name,
            imageScanningConfiguration={"scanOnPush": True},
        )
        uri = response["repository"]["repositoryUri"]
        print(f"Repository created: {uri}")
        return uri


def build_image(local_tag: str) -> None:
    """
    Build a Docker image from the Dockerfile in the current directory.
    The --platform flag targets the Lambda execution environment (linux/amd64).
    """
    print(f"Building image '{local_tag}' ...")
    subprocess.run(
        [
            *DOCKER_CMD, "build",
            "--platform", "linux/amd64", 
            "--provenance=false",  
            "-t", local_tag, 
            "."
        ],
        check=True,
    )
    print("Build complete.")


def push_image(
    repository_uri: str, local_tag: str, region: str, profile: str | None = DEFAULT_PROFILE
) -> str:
    """
    Authenticate with ECR, tag the local image, push it, and return the full image URI.
    """
    ecr = _client("ecr", region, profile)

    # Retrieve short-lived ECR credentials
    token_data = ecr.get_authorization_token()
    auth = token_data["authorizationData"][0]
    username, password = (
        base64.b64decode(auth["authorizationToken"]).decode().split(":", 1)
    )
    registry = auth["proxyEndpoint"]

    print(f"Logging in to ECR registry {registry} ...")
    subprocess.run(
        [*DOCKER_CMD, "login", "--username", username, "--password-stdin", registry],
        input=password.encode(),
        check=True,
    )

    full_uri = f"{repository_uri}:latest"

    print(f"Tagging '{local_tag}' -> '{full_uri}' ...")
    subprocess.run([*DOCKER_CMD, "tag", local_tag, full_uri], check=True)

    print(f"Pushing '{full_uri}' ...")
    subprocess.run([*DOCKER_CMD, "push", full_uri], check=True)

    print("Push complete.")
    return full_uri


# ─────────────────────────────────────────────────────────────────────────────
# Fill in the variables below, then run:  python ecr_helper.py
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    REPOSITORY_NAME = "my-lambda-repo"     # ECR repository name to create/reuse
    REGION          = "<REGION>"          # AWS region, e.g. "us-east-1"
    LOCAL_IMAGE_TAG = "lambda-example"   # local docker tag used during the build
    PROFILE         = DEFAULT_PROFILE    # AWS profile (None = default credentials)

    repository_uri = get_or_create_repository(REPOSITORY_NAME, REGION, PROFILE)

    build_image(LOCAL_IMAGE_TAG)

    image_uri = push_image(repository_uri, LOCAL_IMAGE_TAG, REGION, PROFILE)
    print(f"\nImage URI (use this in create_lambda.py):\n  {image_uri}")
