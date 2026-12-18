# Airflow + Spark (client) + dbt dans une seule image.
# Même base que l'image Spark (Python 3.11 + Java 17 + PySpark 3.5.3) : le driver lancé par Airflow
# a donc exactement les mêmes versions que les executors des workers.
FROM python:3.11-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends openjdk-17-jre-headless procps \
 && rm -rf /var/lib/apt/lists/*

RUN ln -s "$(dirname "$(dirname "$(readlink -f "$(which java)")")")" /opt/java
ENV JAVA_HOME=/opt/java \
    PYTHONPATH=/app \
    PYTHONUNBUFFERED=1 \
    PYSPARK_PYTHON=python3 \
    AIRFLOW_HOME=/opt/airflow \
    DBT_PROFILES_DIR=/app/dbt

# 1) Airflow, avec le fichier de contraintes officiel (versions testées ensemble)
ARG AIRFLOW_VERSION=2.9.3
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-3.11.txt"

# 2) PySpark et les dépendances des jobs, SANS les contraintes d'Airflow (elles imposent pyspark 3.5.1,
#    or le cluster tourne en 3.5.3). pytest est exclu : inutile ici et en conflit avec Airflow.
COPY requirements-spark.txt /tmp/
RUN grep -v '^pytest' /tmp/requirements-spark.txt > /tmp/requirements-airflow.txt \
 && pip install --no-cache-dir -r /tmp/requirements-airflow.txt \
 && pip check

# 3) dbt dans son propre environnement virtuel : pas de conflit de versions avec Airflow
RUN python -m venv /opt/dbt-venv \
 && /opt/dbt-venv/bin/pip install --no-cache-dir "dbt-core>=1.9,<1.10" "dbt-postgres>=1.9,<1.10" \
 && ln -s /opt/dbt-venv/bin/dbt /usr/local/bin/dbt

WORKDIR /app
