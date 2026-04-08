#!/usr/bin/env python3
"""
scan_lambda.py — Extract Lambda function details via AWS CLI.

Usage:
  python3 scan_lambda.py --region us-east-1
  python3 scan_lambda.py --region us-east-1 --prefix my-app
  python3 scan_lambda.py --region us-east-1 --output .infra-migration/analysis/lambda-functions.md

Requires: AWS CLI configured with credentials
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def run_aws(args: list) -> dict:
    cmd = ["aws"] + args + ["--output", "json"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"AWS CLI error: {result.stderr}", file=sys.stderr)
        return {}
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {}


def list_functions(region: str, prefix: str = "") -> list:
    data = run_aws(["lambda", "list-functions", "--region", region])
    functions = data.get("Functions", [])
    if prefix:
        functions = [f for f in functions if f["FunctionName"].startswith(prefix)]
    return functions


def get_function_config(name: str, region: str) -> dict:
    return run_aws(["lambda", "get-function-configuration", "--function-name", name, "--region", region])


def get_event_source_mappings(name: str, region: str) -> list:
    data = run_aws(["lambda", "list-event-source-mappings", "--function-name", name, "--region", region])
    return data.get("EventSourceMappings", [])


def get_function_url(name: str, region: str) -> dict:
    return run_aws(["lambda", "get-function-url-config", "--function-name", name, "--region", region])


def function_to_markdown(func: dict, config: dict, triggers: list, url_config: dict, region: str) -> str:
    lines = [f"### Function: {func['FunctionName']}\n"]

    # Basic info
    runtime = config.get("Runtime", "unknown")
    handler = config.get("Handler", "unknown")
    memory = config.get("MemorySize", "?")
    timeout = config.get("Timeout", "?")
    code_size = round(config.get("CodeSize", 0) / 1024 / 1024, 2)
    last_modified = config.get("LastModified", "?")

    lines.append(f"- **Runtime**: {runtime}")
    lines.append(f"- **Handler**: {handler}")
    lines.append(f"- **Memory**: {memory} MB")
    lines.append(f"- **Timeout**: {timeout}s")
    lines.append(f"- **Code size**: {code_size} MB")
    lines.append(f"- **Last modified**: {last_modified}")

    # Layers
    layers = config.get("Layers", [])
    if layers:
        lines.append(f"- **Layers**: {', '.join(l.get('Arn', '').split(':')[-2] for l in layers)}")

    # VPC
    vpc = config.get("VpcConfig", {})
    if vpc.get("SubnetIds"):
        lines.append(f"- **VPC**: yes ({len(vpc['SubnetIds'])} subnets, {len(vpc.get('SecurityGroupIds', []))} SGs)")
    else:
        lines.append("- **VPC**: no")

    # Environment variables
    env_vars = config.get("Environment", {}).get("Variables", {})
    if env_vars:
        lines.append("\n**Environment Variables**:")
        lines.append("| Variable | Value (masked) |")
        lines.append("|---|---|")
        for k, v in sorted(env_vars.items()):
            # Mask sensitive values
            if any(s in k.upper() for s in ["KEY", "SECRET", "TOKEN", "PASSWORD", "CREDENTIALS"]):
                masked = v[:4] + "..." if len(v) > 4 else "***"
            else:
                masked = v[:50] + ("..." if len(v) > 50 else "")
            lines.append(f"| {k} | `{masked}` |")
    lines.append("")

    # Triggers
    if triggers:
        lines.append("**Triggers (Event Source Mappings)**:")
        for t in triggers:
            source = t.get("EventSourceArn", "unknown")
            state = t.get("State", "?")
            batch = t.get("BatchSize", "?")
            # Extract service name from ARN
            if ":dynamodb:" in source:
                trigger_type = "DynamoDB Stream"
            elif ":sqs:" in source:
                trigger_type = "SQS Queue"
            elif ":kinesis:" in source:
                trigger_type = "Kinesis Stream"
            else:
                trigger_type = "Other"
            lines.append(f"- {trigger_type}: `{source.split(':')[-1]}` (state: {state}, batch: {batch})")
    else:
        lines.append("**Triggers**: API Gateway / direct invoke (no event source mapping)")

    # Function URL
    if url_config.get("FunctionUrl"):
        lines.append(f"\n**Function URL**: `{url_config['FunctionUrl']}`")
        lines.append(f"- Auth type: {url_config.get('AuthType', '?')}")
        lines.append(f"- CORS: {url_config.get('Cors', {})}")

    # IAM role
    role = config.get("Role", "")
    role_name = role.split("/")[-1] if "/" in role else role
    lines.append(f"\n**IAM Role**: `{role_name}`")

    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Scan Lambda functions for migration analysis")
    parser.add_argument("--region", required=True, help="AWS region")
    parser.add_argument("--prefix", default="", help="Function name prefix filter")
    parser.add_argument("--output", help="Output file path")
    args = parser.parse_args()

    functions = list_functions(args.region, args.prefix)
    if not functions:
        print("No Lambda functions found.", file=sys.stderr)
        sys.exit(1)

    print(f"Scanning {len(functions)} Lambda functions in {args.region}...\n")

    lines = [
        "# Lambda Functions Analysis\n",
        f"> Region: {args.region}",
        f"> Prefix: {args.prefix or '(all)'}",
        f"> Scanned: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"> Functions: {len(functions)}\n",
    ]

    # Summary table
    lines.append("## Summary\n")
    lines.append("| Function | Runtime | Memory | Timeout | Trigger Type |")
    lines.append("|---|---|---|---|---|")
    for f in sorted(functions, key=lambda x: x["FunctionName"]):
        name = f["FunctionName"]
        runtime = f.get("Runtime", "?")
        memory = f.get("MemorySize", "?")
        timeout = f.get("Timeout", "?")
        lines.append(f"| {name} | {runtime} | {memory}MB | {timeout}s | TBD |")
    lines.append("\n## Details\n")

    # Detailed per-function
    for f in sorted(functions, key=lambda x: x["FunctionName"]):
        name = f["FunctionName"]
        print(f"  Scanning {name}...")
        config = get_function_config(name, args.region)
        triggers = get_event_source_mappings(name, args.region)
        url_config = get_function_url(name, args.region)
        lines.append(function_to_markdown(f, config, triggers, url_config, args.region))
        lines.append("---\n")

    output = "\n".join(lines)

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"\nOutput: {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()
