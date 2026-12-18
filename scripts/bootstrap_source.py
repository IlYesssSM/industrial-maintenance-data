"""Charge UNE SEULE FOIS les CSV Kaggle dans BigQuery (dataset source_full).

source_full joue le rôle du système de l'usine. Le script simulate_daily_drop.py
y pioche ensuite une journée à la fois pour alimenter le dataset raw.

Usage :
    python scripts/bootstrap_source.py --data-dir data
"""
import argparse
from pathlib import Path

import pandas as pd
from google.cloud import bigquery

from common import PROJECT, SOURCE_DATASET, SOURCE_FILES, ensure_dataset, get_client


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data", help="Dossier contenant les CSV Kaggle")
    args = parser.parse_args()

    client = get_client()
    ensure_dataset(client, SOURCE_DATASET)

    for table, filename in SOURCE_FILES.items():
        path = Path(args.data_dir) / filename
        if not path.exists():
            raise SystemExit(f"Fichier introuvable : {path}")

        df = pd.read_csv(path, dtype=str)
        # Format de date unique côté source : 'YYYY-MM-DD HH:MM:SS' (permet un découpage par jour)
        if "datetime" in df.columns:
            df["datetime"] = (
                pd.to_datetime(df["datetime"], format="mixed").dt.strftime("%Y-%m-%d %H:%M:%S")
            )

        job_config = bigquery.LoadJobConfig(
            write_disposition="WRITE_TRUNCATE",
            schema=[bigquery.SchemaField(col, "STRING") for col in df.columns],
        )
        table_id = f"{PROJECT}.{SOURCE_DATASET}.{table}"
        client.load_table_from_dataframe(df, table_id, job_config=job_config).result()
        print(f"{table_id} : {len(df):,} lignes".replace(",", " "))


if __name__ == "__main__":
    main()
