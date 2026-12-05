"""Push the local Triton Docker image to Amazon ECR.

boto3 does the AWS part (create the repository, get a temporary login token);
the docker CLI does the actual tag + push.

    python push_to_ecr.py --region <region>
    python push_to_ecr.py --region <region> --image triton-mobilenet:latest --repo triton-mobilenet --tag v1
    python push_to_ecr.py --region <region> --docker "wsl docker"   # Docker Engine inside WSL
"""
import argparse
import base64
import shlex
import subprocess

import boto3


def run(*cmd, stdin=None):
    print("$", " ".join(cmd))
    subprocess.run(cmd, input=stdin, text=True, check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="triton-mobilenet:latest", help="local image (name:tag)")
    parser.add_argument("--repo", default="triton-mobilenet", help="ECR repository name")
    parser.add_argument("--tag", default="latest", help="tag to use in ECR")
    parser.add_argument("--region", help="AWS region (default: from your AWS config)")
    parser.add_argument("--profile", help="AWS CLI profile (default: default credentials)")
    parser.add_argument("--docker", default="docker",
                        help='docker command to run, e.g. "wsl docker" or "wsl -d Ubuntu docker" (default: docker)')
    args = parser.parse_args()

    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    ecr = session.client("ecr")

    # 1. Create the repository (or reuse it if it already exists)
    try:
        repo = ecr.create_repository(repositoryName=args.repo)["repository"]
        print("created ECR repository:", repo["repositoryUri"])
    except ecr.exceptions.RepositoryAlreadyExistsException:
        repo = ecr.describe_repositories(repositoryNames=[args.repo])["repositories"][0]
        print("using ECR repository:", repo["repositoryUri"])

    # 2. Temporary (12 h) registry credentials; the token is base64("AWS:<password>")
    auth = ecr.get_authorization_token()["authorizationData"][0]
    user, password = base64.b64decode(auth["authorizationToken"]).decode().split(":", 1)
    registry = auth["proxyEndpoint"].removeprefix("https://")

    # 3. docker login -> tag -> push
    remote = f"{repo['repositoryUri']}:{args.tag}"
    docker = shlex.split(args.docker)
    run(*docker, "login", "--username", user, "--password-stdin", registry, stdin=password)
    run(*docker, "tag", args.image, remote)
    run(*docker, "push", remote)

    print(f"""
Pushed {remote}

Next, on the EC2 instance:
  aws ecr get-login-password --region {session.region_name} | sudo docker login --username AWS --password-stdin {registry}
  sudo docker run -d --name triton --restart unless-stopped -p 8067:8067 -p 8002:8002 {remote}
""")


if __name__ == "__main__":
    main()
