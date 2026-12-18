"""Simule l'arrivée quotidienne des données de l'usine, avec des défauts réalistes.

À chaque exécution :
  1. on regarde le dernier jour déjà chargé dans raw ;
  2. on prend le(s) jour(s) suivant(s) dans source_full ;
  3. on injecte des défauts (doublons, trous, capteurs muets, valeurs aberrantes,
     machine inconnue) ;
  4. on ajoute les lignes dans raw et on journalise les défauts injectés
     dans monitoring.injected_defects (la "vérité terrain" pour vérifier que
     les tests dbt les détectent bien).

Usage :
    python scripts/simulate_daily_drop.py --days 1      # run quotidien
    python scripts/simulate_daily_drop.py --days 270    # premier remplissage
"""
import argparse
from datetime import date, timedelta

import numpy as np
import pandas as pd
from google.cloud import bigquery

from common import (
    EVENT_TABLES,
    MONITORING_DATASET,
    PROJECT,
    RAW_DATASET,
    SOURCE_DATASET,
    ensure_dataset,
    get_client,
    table_exists,
)

FIRST_DAY = date(2015, 1, 1)
LAST_DAY = date(2016, 1, 1)


# --------------------------------------------------------------------------- #
# Injection de défauts (fonction pure, testable sans BigQuery)
# --------------------------------------------------------------------------- #
def inject_defects(df: pd.DataFrame, table: str, rng: np.random.Generator):
    """Retourne (df_modifié, liste de (type_de_défaut, nb_lignes))."""
    log = []
    if df.empty:
        return df, log
    df = df.copy().reset_index(drop=True)

    def pick(share: float, minimum: int = 1):
        size = min(len(df), max(minimum, int(len(df) * share)))
        return rng.choice(df.index.to_numpy(), size=size, replace=False)

    if table == "telemetry":
        # Trous : mesures horaires perdues (~1 %)
        idx = pick(0.01)
        df = df.drop(idx).reset_index(drop=True)
        log.append(("missing_rows", len(idx)))

        # Capteur muet : tension vide (~0,5 %)
        idx = pick(0.005)
        df.loc[idx, "volt"] = None
        log.append(("null_sensor_value", len(idx)))

        # Valeurs aberrantes : vibration x10 (~0,3 %)
        idx = pick(0.003)
        df.loc[idx, "vibration"] = (df.loc[idx, "vibration"].astype(float) * 10).round(4).astype(str)
        log.append(("outlier_vibration", len(idx)))

        # Valeurs aberrantes : pression négative (~0,2 %)
        idx = pick(0.002)
        df.loc[idx, "pressure"] = (-df.loc[idx, "pressure"].astype(float)).round(4).astype(str)
        log.append(("outlier_pressure", len(idx)))

        # Doublons : messages renvoyés par la passerelle (~0,5 %)
        dup = df.loc[pick(0.005)]
        df = pd.concat([df, dup], ignore_index=True)
        log.append(("duplicate_rows", len(dup)))

    else:
        # Tables d'événements (peu de lignes par jour) : défauts occasionnels
        if rng.random() < 0.15:
            dup = df.loc[pick(0, minimum=1)]
            df = pd.concat([df, dup], ignore_index=True)
            log.append(("duplicate_rows", len(dup)))

        if table == "errors" and rng.random() < 0.10:
            idx = pick(0, minimum=1)
            df.loc[idx, "machineID"] = "999"   # machine absente du référentiel
            log.append(("unknown_machine", len(idx)))

    return df, log


# --------------------------------------------------------------------------- #
# BigQuery
# --------------------------------------------------------------------------- #
def next_batch_date(client: bigquery.Client) -> date:
    table_id = f"{PROJECT}.{RAW_DATASET}.telemetry"
    if not table_exists(client, table_id):
        return FIRST_DAY
    row = next(iter(client.query(f"select max(batch_date) as d from `{table_id}`").result()))
    return FIRST_DAY if row.d is None else row.d + timedelta(days=1)


def fetch_period(client: bigquery.Client, table: str, start: date, end: date) -> pd.DataFrame:
    sql = f"""
        select *
        from `{PROJECT}.{SOURCE_DATASET}.{table}`
        where datetime >= @start and datetime < @end
    """
    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("start", "STRING", f"{start} 00:00:00"),
            bigquery.ScalarQueryParameter("end", "STRING", f"{end} 00:00:00"),
        ]
    )
    return client.query(sql, job_config=job_config).to_dataframe()


def append(client: bigquery.Client, df: pd.DataFrame, table_id: str) -> None:
    schema = []
    for col in df.columns:
        if col == "ingested_at":
            schema.append(bigquery.SchemaField(col, "TIMESTAMP"))
        elif col == "batch_date":
            schema.append(bigquery.SchemaField(col, "DATE"))
        elif col == "rows_affected":
            schema.append(bigquery.SchemaField(col, "INT64"))
        else:
            schema.append(bigquery.SchemaField(col, "STRING"))
    job_config = bigquery.LoadJobConfig(write_disposition="WRITE_APPEND", schema=schema)
    client.load_table_from_dataframe(df, table_id, job_config=job_config).result()


def load_machines_once(client: bigquery.Client, ingested_at: pd.Timestamp) -> None:
    table_id = f"{PROJECT}.{RAW_DATASET}.machines"
    if table_exists(client, table_id):
        return
    df = client.query(f"select * from `{PROJECT}.{SOURCE_DATASET}.machines`").to_dataframe()
    df["ingested_at"] = ingested_at
    append(client, df, table_id)
    print(f"Référentiel machines chargé : {len(df)} machines")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=1, help="Nombre de jours à simuler")
    args = parser.parse_args()

    client = get_client()
    ensure_dataset(client, RAW_DATASET)
    ensure_dataset(client, MONITORING_DATASET)

    ingested_at = pd.Timestamp.now(tz="UTC")
    load_machines_once(client, ingested_at)

    start = next_batch_date(client)
    if start > LAST_DAY:
        print("Toutes les données de 2015 ont déjà été ingérées. Rien à faire.")
        return
    end = min(start + timedelta(days=args.days), LAST_DAY + timedelta(days=1))
    print(f"Période simulée : {start} -> {end - timedelta(days=1)}")

    defect_rows = []
    for table in EVENT_TABLES:
        period = fetch_period(client, table, start, end)
        if period.empty:
            print(f"{table} : aucune ligne")
            continue

        period["batch_date"] = pd.to_datetime(period["datetime"].str[:10]).dt.date
        batches = []
        for batch_date, day_df in period.groupby("batch_date"):
            # Graine = date : les défauts sont reproductibles d'un run à l'autre
            rng = np.random.default_rng(int(batch_date.strftime("%Y%m%d")))
            day_df, log = inject_defects(day_df, table, rng)
            batches.append(day_df)
            defect_rows += [
                {"batch_date": batch_date, "table_name": table, "defect_type": d, "rows_affected": n}
                for d, n in log
            ]

        out = pd.concat(batches, ignore_index=True)
        out["ingested_at"] = ingested_at
        append(client, out, f"{PROJECT}.{RAW_DATASET}.{table}")
        print(f"{table} : {len(out):,} lignes ajoutées".replace(",", " "))

    if defect_rows:
        defects = pd.DataFrame(defect_rows)
        defects["ingested_at"] = ingested_at
        append(client, defects, f"{PROJECT}.{MONITORING_DATASET}.injected_defects")
        print(f"Défauts journalisés : {int(defects['rows_affected'].sum())} lignes concernées")


if __name__ == "__main__":
    main()
