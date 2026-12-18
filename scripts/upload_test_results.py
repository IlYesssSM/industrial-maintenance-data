"""Envoie les résultats des tests dbt dans monitoring.dbt_test_results.

Lit target/run_results.json et target/manifest.json après un `dbt build`.
Cette table alimente la page "Santé des données" du dashboard Power BI.

Usage :
    python scripts/upload_test_results.py --target-dir dbt/target
"""
import argparse
import json
from pathlib import Path

import pandas as pd
from google.cloud import bigquery

from common import MONITORING_DATASET, PROJECT, ensure_dataset, get_client

SCHEMA = [
    bigquery.SchemaField("invocation_id", "STRING"),
    bigquery.SchemaField("run_at", "TIMESTAMP"),
    bigquery.SchemaField("test_id", "STRING"),
    bigquery.SchemaField("test_name", "STRING"),
    bigquery.SchemaField("test_type", "STRING"),
    bigquery.SchemaField("model_name", "STRING"),
    bigquery.SchemaField("column_name", "STRING"),
    bigquery.SchemaField("layer", "STRING"),
    bigquery.SchemaField("severity", "STRING"),
    bigquery.SchemaField("status", "STRING"),
    bigquery.SchemaField("failures", "INT64"),
    bigquery.SchemaField("execution_time_s", "FLOAT64"),
]


def build_rows(run_results: dict, manifest: dict) -> list[dict]:
    meta = run_results["metadata"]
    rows = []
    for result in run_results["results"]:
        uid = result["unique_id"]
        if not uid.startswith("test."):
            continue
        node = manifest["nodes"].get(uid, {})
        test_type = (node.get("test_metadata") or {}).get("name", "singular")

        attached = node.get("attached_node") or ""
        if not attached:
            deps = [n for n in node.get("depends_on", {}).get("nodes", []) if n.startswith("model.")]
            attached = deps[-1] if deps else ""
        model = attached.split(".")[-1]
        layer = "staging" if model.startswith("stg_") else "marts" if model else "autre"

        rows.append({
            "invocation_id": meta["invocation_id"],
            "run_at": meta["generated_at"],
            "test_id": uid,
            "test_name": node.get("name", uid),
            "test_type": test_type,
            "model_name": model,
            "column_name": node.get("column_name"),
            "layer": layer,
            "severity": (node.get("config") or {}).get("severity"),
            "status": result["status"],
            "failures": result.get("failures"),
            "execution_time_s": result.get("execution_time"),
        })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target-dir", default="dbt/target")
    args = parser.parse_args()

    target = Path(args.target_dir)
    run_results_path = target / "run_results.json"
    if not run_results_path.exists():
        print("Pas de run_results.json : dbt n'a pas tourné, rien à envoyer.")
        return

    run_results = json.loads(run_results_path.read_text())
    manifest = json.loads((target / "manifest.json").read_text())
    rows = build_rows(run_results, manifest)
    if not rows:
        print("Aucun test dans ce run.")
        return

    df = pd.DataFrame(rows)
    df["run_at"] = pd.to_datetime(df["run_at"], utc=True)
    df["failures"] = df["failures"].astype("Int64")

    client = get_client()
    ensure_dataset(client, MONITORING_DATASET)
    job_config = bigquery.LoadJobConfig(write_disposition="WRITE_APPEND", schema=SCHEMA)
    client.load_table_from_dataframe(
        df, f"{PROJECT}.{MONITORING_DATASET}.dbt_test_results", job_config=job_config
    ).result()

    summary = df["status"].value_counts().to_dict()
    print(f"{len(df)} résultats de tests envoyés : {summary}")


if __name__ == "__main__":
    main()
