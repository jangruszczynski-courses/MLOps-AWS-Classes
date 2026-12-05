import time

import boto3

# AWS named profile (from ~/.aws/config) used for every boto3 client.
# Pass profile=None to fall back to boto3's default credential chain.
DEFAULT_PROFILE = None  # e.g. "my-profile"; None = default credentials


def _client(service: str, region: str, profile: str | None):
    return boto3.Session(profile_name=profile, region_name=region).client(service)


def create_lambda_function(
    function_name: str,
    image_uri: str,
    iam_role_arn: str,
    bucket_name: str,
    region: str,
    profile: str | None = DEFAULT_PROFILE,
) -> dict:
    """
    Create a Lambda function from a container image stored in ECR.

    The function receives the S3 bucket name through the BUCKET_NAME
    environment variable so the handler doesn't need it hard-coded.
    """
    lambda_client = _client("lambda", region, profile)
    response = lambda_client.create_function(
        FunctionName=function_name,
        PackageType="Image",
        Code={"ImageUri": image_uri},
        Role=iam_role_arn,
        Timeout=30,
        MemorySize=128,
        Environment={
            "Variables": {
                "BUCKET_NAME": bucket_name,
            }
        },
    )
    return response


def wait_for_active(
    function_name: str, region: str, profile: str | None = DEFAULT_PROFILE
) -> None:
    """
    Poll until the Lambda function leaves the 'Pending' state.
    Raises RuntimeError if the function ends up in 'Failed' state.
    """
    lambda_client = _client("lambda", region, profile)
    print("Waiting for function to become active", end="", flush=True)
    while True:
        config = lambda_client.get_function_configuration(FunctionName=function_name)
        state = config["State"]
        if state == "Active":
            print(" done!")
            return
        if state == "Failed":
            raise RuntimeError(
                f"Lambda function entered Failed state: {config.get('StateReasonCode')}"
            )
        print(".", end="", flush=True)
        time.sleep(3)


def create_function_url(
    function_name: str, region: str, profile: str | None = DEFAULT_PROFILE
) -> str:
    """
    Attach a public Function URL to the Lambda (auth type NONE) and return it.
    This URL can be called with a plain HTTP request — no AWS credentials needed.
    """
    lambda_client = _client("lambda", region, profile)

    response = lambda_client.create_function_url_config(
        FunctionName=function_name,
        AuthType="NONE",
    )

    # Grant everyone permission to call via the Function URL
    lambda_client.add_permission(
        FunctionName=function_name,
        StatementId="AllowPublicFunctionUrl",
        Action="lambda:InvokeFunctionUrl",
        Principal="*",
        FunctionUrlAuthType="NONE",
    )

    return response["FunctionUrl"]


# ─────────────────────────────────────────────────────────────────────────────
# Fill in the variables below, then run:  python create_lambda.py
# IMAGE_URI comes from the output of ecr_helper.py
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    FUNCTION_NAME = "hello-world-lambda"                      # Lambda function name
    IMAGE_URI     = "<ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/my-lambda-repo:latest"  # from ecr_helper.py
    IAM_ROLE_ARN  = "arn:aws:iam::<ACCOUNT_ID>:role/my-lambda-role"  # role the Lambda runs as
    BUCKET_NAME   = "my-bucket"                              # S3 bucket for helloworld.txt
    REGION        = "<REGION>"                               # e.g. "us-east-1"
    PROFILE       = DEFAULT_PROFILE                          # AWS profile (None = default credentials)

    response = create_lambda_function(
        FUNCTION_NAME, IMAGE_URI, IAM_ROLE_ARN, BUCKET_NAME, REGION, PROFILE
    )
    print(f"Lambda function created: {response['FunctionArn']}")

    wait_for_active(FUNCTION_NAME, REGION, PROFILE)

    url = create_function_url(FUNCTION_NAME, REGION, PROFILE)
    print(f"\nFunction URL: {url}")
    print("Copy this URL into invoke_lambda.py -> FUNCTION_URL")
