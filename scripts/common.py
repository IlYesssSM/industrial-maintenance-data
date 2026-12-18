"""Configuration partagée par les scripts d'ingestion."""
import os

from google.api_core.exceptions import NotFound
from google.cloud import bigquery

PROJECT = os.environ.get("GCP_PROJECT_ID", "")
LOCATION = os.environ.get("GCP_LOCATION", "EU")

SOURCE_DATASET = "source_full"      # le "système de l'usine" : données complètes, chargées une fois
RAW_DATASET = "raw"                 # ce qui arrive jour après jour (avec défauts)
MONITORING_DATASET = "monitoring"   # défauts injectés + résultats des tests dbt

# Nom de table BigQuery -> fichier CSV Kaggle
SOURCE_FILES = {
    "telemetry": "PdM_telemetry.csv",
    "errors": "PdM_errors.csv",
    "maintenance": "PdM_maint.csv",
    "failures": "PdM_failures.csv",
    "machines": "PdM_machines.csv",
}
EVENT_TABLES = ["telemetry", "errors", "maintenance", "failures"]


def get_client() -> bigquery.Client:
    if not PROJECT:
        raise SystemExit("Variable d'environnement GCP_PROJECT_ID manquante.")
    return bigquery.Client(project=PROJECT, location=LOCATION)


def ensure_dataset(client: bigquery.Client, name: str) -> None:
    dataset_id = f"{PROJECT}.{name}"
    try:
        client.get_dataset(dataset_id)
    except NotFound:
        dataset = bigquery.Dataset(dataset_id)
        dataset.location = LOCATION
        client.create_dataset(dataset)
        print(f"Dataset créé : {dataset_id}")


def table_exists(client: bigquery.Client, table_id: str) -> bool:
    try:
        client.get_table(table_id)
        return True
    except NotFound:
        return False
