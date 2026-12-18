#!/bin/bash
# Prépare la base Airflow (SQLite dans le volume), crée l'utilisateur admin, puis lance
# le scheduler en arrière-plan et le serveur web au premier plan.
set -e
airflow db migrate
airflow users create --username admin --password "${AIRFLOW_ADMIN_PASSWORD:-admin}" \
  --firstname Admin --lastname Xg --role Admin --email admin@example.com || true
airflow scheduler &
exec airflow webserver --port 8080
