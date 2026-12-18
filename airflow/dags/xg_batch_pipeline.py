"""DAG principal : toute la chaîne batch, de l'ingestion à la couche dbt.

    ingest_batch -> process_events -> build_shots -> train_models -> dbt_run -> dbt_test

Chaque tâche lance le même script que la commande `make` correspondante. Les jobs Spark
s'exécutent sur le cluster (1 master + 2 workers) ; Airflow ne fait que les orchestrer.
"""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

DRIVER_MEMORY = "2g"
SUBMIT = f"cd /app && spark-submit --driver-memory {DRIVER_MEMORY}"
DBT = "cd /app/dbt && dbt"

default_args = {
    "owner": "xg-live",
    "retries": 1,                         # une relance automatique en cas d'échec
    "retry_delay": timedelta(minutes=1),
}

with DAG(
    dag_id="xg_batch_pipeline",
    description="Ingestion HDFS -> Spark (Core, SQL, ML) -> PostgreSQL -> dbt",
    default_args=default_args,
    start_date=datetime(2026, 1, 1),
    schedule=None,                        # déclenché à la main (ou mettre "@weekly")
    catchup=False,
    max_active_runs=1,                    # un seul run à la fois : le cluster n'a que 4 cœurs
    tags=["xg", "spark", "dbt"],
) as dag:

    ingest_batch = BashOperator(
        task_id="ingest_batch",
        bash_command=f"{SUBMIT} ingestion/01_ingest_batch.py",
    )
    process_events = BashOperator(
        task_id="process_events",
        bash_command=f"{SUBMIT} batch/02_process_events.py",
    )
    build_shots = BashOperator(
        task_id="build_shots",
        bash_command=f"{SUBMIT} batch/03_build_shots.py",
    )
    train_models = BashOperator(
        task_id="train_models",
        bash_command=f"{SUBMIT} batch/04_train.py",
    )
    dbt_run = BashOperator(task_id="dbt_run", bash_command=f"{DBT} run")
    dbt_test = BashOperator(task_id="dbt_test", bash_command=f"{DBT} test")

    ingest_batch >> process_events >> build_shots >> train_models >> dbt_run >> dbt_test
