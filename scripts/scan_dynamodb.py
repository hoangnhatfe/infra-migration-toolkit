#!/usr/bin/env python3
"""
scan_dynamodb.py — Extract DynamoDB table schemas, GSIs, and item samples via AWS CLI.

Usage:
  python3 scan_dynamodb.py --region us-east-1
  python3 scan_dynamodb.py --region us-east-1 --tables users,orders
  python3 scan_dynamodb.py --region us-east-1 --output .infra-migration/analysis/dynamodb-tables.md

Requires: AWS CLI configured with credentials (aws configure)
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def run_aws(args: list) -> dict:
    """Run AWS CLI command and return parsed JSON."""
    cmd = ["aws"] + args + ["--output", "json"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"AWS CLI error: {result.stderr}", file=sys.stderr)
        return {}
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {}


def list_tables(region: str) -> list:
    """List all DynamoDB tables in the region."""
    data = run_aws(["dynamodb", "list-tables", "--region", region])
    return data.get("TableNames", [])


def describe_table(table_name: str, region: str) -> dict:
    """Get full table description including GSIs."""
    data = run_aws(["dynamodb", "describe-table", "--table-name", table_name, "--region", region])
    return data.get("Table", {})


def sample_items(table_name: str, region: str, limit: int = 5) -> list:
    """Scan a few items to understand data shape."""
    data = run_aws([
        "dynamodb", "scan",
        "--table-name", table_name,
        "--region", region,
        "--limit", str(limit),
        "--return-consumed-capacity", "NONE"
    ])
    return data.get("Items", [])


def format_attribute_type(attr: dict) -> str:
    """Convert DynamoDB attribute type to readable format."""
    type_map = {"S": "String", "N": "Number", "B": "Binary", "BOOL": "Boolean",
                "L": "List", "M": "Map", "SS": "StringSet", "NS": "NumberSet", "BS": "BinarySet"}
    for k, v in attr.items():
        return type_map.get(k, k)
    return "Unknown"


def table_to_markdown(table_name: str, desc: dict, items: list) -> str:
    """Convert table description + sample items to markdown."""
    lines = [f"### Table: {table_name}\n"]

    # Basic info
    item_count = desc.get("ItemCount", "unknown")
    size_bytes = desc.get("TableSizeBytes", 0)
    size_mb = round(size_bytes / 1024 / 1024, 2)
    billing = desc.get("BillingModeSummary", {}).get("BillingMode", "PROVISIONED")
    lines.append(f"- **Items**: {item_count}")
    lines.append(f"- **Size**: {size_mb} MB")
    lines.append(f"- **Billing**: {billing}")
    lines.append("")

    # Key schema
    key_schema = desc.get("KeySchema", [])
    attr_defs = {a["AttributeName"]: a["AttributeType"] for a in desc.get("AttributeDefinitions", [])}
    lines.append("**Key Schema**:")
    lines.append("| Attribute | Key Type | Data Type |")
    lines.append("|---|---|---|")
    for ks in key_schema:
        name = ks["AttributeName"]
        key_type = "Partition Key (PK)" if ks["KeyType"] == "HASH" else "Sort Key (SK)"
        data_type = attr_defs.get(name, "?")
        lines.append(f"| {name} | {key_type} | {data_type} |")
    lines.append("")

    # GSIs
    gsis = desc.get("GlobalSecondaryIndexes", [])
    if gsis:
        lines.append("**Global Secondary Indexes**:")
        lines.append("| GSI Name | PK | SK | Projection |")
        lines.append("|---|---|---|---|")
        for gsi in gsis:
            gsi_name = gsi["IndexName"]
            gsi_keys = gsi.get("KeySchema", [])
            pk = next((k["AttributeName"] for k in gsi_keys if k["KeyType"] == "HASH"), "?")
            sk = next((k["AttributeName"] for k in gsi_keys if k["KeyType"] == "RANGE"), "-")
            proj = gsi.get("Projection", {}).get("ProjectionType", "?")
            lines.append(f"| {gsi_name} | {pk} | {sk} | {proj} |")
        lines.append("")

    # LSIs
    lsis = desc.get("LocalSecondaryIndexes", [])
    if lsis:
        lines.append("**Local Secondary Indexes**:")
        for lsi in lsis:
            lsi_keys = lsi.get("KeySchema", [])
            sk = next((k["AttributeName"] for k in lsi_keys if k["KeyType"] == "RANGE"), "?")
            lines.append(f"- {lsi['IndexName']}: SK = {sk}")
        lines.append("")

    # TTL
    ttl = desc.get("TimeToLiveDescription", {})
    if ttl.get("TimeToLiveStatus") == "ENABLED":
        lines.append(f"**TTL**: enabled on `{ttl.get('AttributeName', '?')}`\n")

    # Sample items
    if items:
        lines.append("**Sample Items** (showing attribute names and types):")
        lines.append("")

        # Collect all unique attribute names across samples
        all_attrs = {}
        for item in items:
            for attr_name, attr_val in item.items():
                attr_type = list(attr_val.keys())[0] if attr_val else "?"
                if attr_name not in all_attrs:
                    all_attrs[attr_name] = attr_type

        lines.append("| Attribute | Type | Sample Value |")
        lines.append("|---|---|---|")
        for attr_name, attr_type in sorted(all_attrs.items()):
            # Get first non-empty sample value
            sample = ""
            for item in items:
                if attr_name in item:
                    val = item[attr_name]
                    sample = str(list(val.values())[0])[:80]
                    break
            type_readable = {"S": "String", "N": "Number", "BOOL": "Boolean", "L": "List",
                           "M": "Map", "SS": "StringSet", "NS": "NumberSet"}.get(attr_type, attr_type)
            lines.append(f"| {attr_name} | {type_readable} | `{sample}` |")
        lines.append("")

    # Entity detection (for single-table design)
    if items:
        sk_attr = next((k["AttributeName"] for k in key_schema if k["KeyType"] == "RANGE"), None)
        if sk_attr:
            prefixes = set()
            for item in items:
                if sk_attr in item:
                    sk_val = list(item[sk_attr].values())[0]
                    prefix = sk_val.split("#")[0] if "#" in str(sk_val) else str(sk_val)
                    prefixes.add(prefix)
            if len(prefixes) > 1:
                lines.append(f"**Detected entity types** (from SK prefixes): {', '.join(sorted(prefixes))}")
                lines.append("This appears to be a **single-table design** with multiple entity types.\n")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Scan DynamoDB tables for migration analysis")
    parser.add_argument("--region", required=True, help="AWS region")
    parser.add_argument("--tables", help="Comma-separated table names (default: all)")
    parser.add_argument("--samples", type=int, default=5, help="Number of sample items per table")
    parser.add_argument("--output", help="Output file path")
    args = parser.parse_args()

    # List tables
    if args.tables:
        tables = [t.strip() for t in args.tables.split(",")]
    else:
        tables = list_tables(args.region)

    if not tables:
        print("No DynamoDB tables found.", file=sys.stderr)
        sys.exit(1)

    print(f"Scanning {len(tables)} DynamoDB tables in {args.region}...\n")

    # Build markdown
    lines = [
        "# DynamoDB Tables Analysis\n",
        f"> Region: {args.region}",
        f"> Scanned: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"> Tables: {len(tables)}\n",
    ]

    for table_name in sorted(tables):
        print(f"  Scanning {table_name}...")
        desc = describe_table(table_name, args.region)
        items = sample_items(table_name, args.region, limit=args.samples)
        lines.append(table_to_markdown(table_name, desc, items))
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
