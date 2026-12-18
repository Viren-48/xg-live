"""DAG court : recalcule les tables dbt à partir de PostgreSQL (à lancer après un `make stream`)."""
from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="xg_dbt_refresh",
    description="dbt run + dbt test sur la base de restitution",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    tags=["xg", "dbt"],
) as dag:
    run = BashOperator(task_id="dbt_run", bash_command="cd /app/dbt && dbt run")
    test = BashOperator(task_id="dbt_test", bash_command="cd /app/dbt && dbt test")
    run >> test
