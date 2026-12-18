"""Onglets « Vue d'ensemble » et « Analytique (dbt) » : lisent PostgreSQL (base de restitution)."""
from __future__ import annotations

import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

INK, MUTED, TURF, PITCH, LINE = "#17241D", "#5B6B62", "#EEF2EC", "#2F6B3F", "#F3F6F1"
HOME, AWAY = "#2B59C3", "#D98E04"
GRID = "#D6DED3"


# --- Accès PostgreSQL ----------------------------------------------------------------------------
@st.cache_data(ttl=5)  # rafraîchi toutes les 5 secondes
def query(sql: str) -> pd.DataFrame | None:
    """Exécute une requête ; renvoie None si la table n'existe pas encore (étape pas encore lancée)."""
    import psycopg2

    try:
        with psycopg2.connect(
            host=os.environ.get("POSTGRES_HOST", "postgres"),
            port=os.environ.get("POSTGRES_PORT", "5432"),
            dbname=os.environ.get("POSTGRES_DB", "xg"),
            user=os.environ.get("POSTGRES_USER", "xg"),
            password=os.environ.get("POSTGRES_PASSWORD", ""),
            connect_timeout=3,
        ) as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    except Exception:
        return None


def _layout(fig: go.Figure, height: int = 360) -> go.Figure:
    fig.update_layout(
        height=height, paper_bgcolor=TURF, plot_bgcolor=TURF, margin={"l": 8, "r": 8, "t": 8, "b": 8},
        font={"color": INK}, xaxis={"gridcolor": GRID}, yaxis={"gridcolor": GRID},
    )
    return fig


def kpi(label: str, value: str, hint: str = "") -> str:
    """Carte de chiffre clé (HTML, style défini dans app.py)."""
    return (f'<div class="kpi"><div class="kpi-label">{label}</div>'
            f'<div class="kpi-value">{value}</div><div class="kpi-hint">{hint}</div></div>')


# --- Onglet 1 : vue d'ensemble de la plateforme --------------------------------------------------
def overview_tab() -> None:
    shots = query("SELECT COUNT(*) AS n, COUNT(DISTINCT match_id) AS matches FROM shot_predictions")
    latency = query("SELECT median_seconds, max_seconds FROM stream_latency")
    best = query("SELECT model, log_loss FROM model_metrics WHERE role = 'selected'")
    split = query("SELECT split, shots, matches FROM batch_split_summary")

    n_shots = int(shots["n"][0]) if shots is not None and len(shots) else 0
    n_matches = int(shots["matches"][0]) if shots is not None and len(shots) else 0
    med = latency["median_seconds"][0] if latency is not None and len(latency) else None
    train_shots = int(split.loc[split["split"] == "train", "shots"].sum()) if split is not None and len(split) else 0

    cards = [
        kpi("Tirs d'entraînement", f"{train_shots:,}".replace(",", " ") if train_shots else "—", "Spark SQL → PostgreSQL"),
        kpi("Modèle retenu", best["model"][0] if best is not None and len(best) else "—",
            f"log loss test {best['log_loss'][0]:.4f}" if best is not None and len(best) else "make train"),
        kpi("Tirs prédits en direct", f"{n_shots:,}".replace(",", " "), f"{n_matches} match(s) rejoué(s)"),
        kpi("Délai Kafka → base", f"{med:.1f} s" if med is not None and pd.notna(med) else "—", "médiane, streaming"),
    ]
    st.markdown('<div class="kpi-row">' + "".join(cards) + "</div>", unsafe_allow_html=True)

    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Taux de buts selon la distance")
        dist = query("SELECT distance_bucket, shots, goal_rate FROM batch_goal_rate_by_distance")
        if dist is None or dist.empty:
            st.info("Pas encore de données : lancez `make shots` (ou le DAG Airflow).")
        else:
            # ordre naturel des tranches (0-5 m, 5-10 m, ...)
            dist = dist.assign(k=dist["distance_bucket"].str.extract(r"(\d+)")[0].astype(float)).sort_values("k")
            fig = go.Figure(go.Bar(x=dist["distance_bucket"], y=dist["goal_rate"] * 100, marker_color=PITCH,
                                   customdata=dist[["shots"]],
                                   hovertemplate="%{x}<br>%{y:.1f} % de buts<br>%{customdata[0]} tirs<extra></extra>"))
            _layout(fig).update_yaxes(title="% de tirs qui font but")
            st.plotly_chart(fig, use_container_width=True)
    with right:
        st.subheader("Tirs par compétition")
        comp = query("SELECT competition_name, season_name, shots, goals, goal_rate, avg_distance "
                     "FROM batch_competition_summary ORDER BY shots DESC LIMIT 12")
        if comp is None or comp.empty:
            st.info("Pas encore de données : lancez `make shots`.")
        else:
            st.dataframe(
                comp.rename(columns={"competition_name": "Compétition", "season_name": "Saison", "shots": "Tirs",
                                     "goals": "Buts", "goal_rate": "Taux de buts", "avg_distance": "Distance moy."}),
                hide_index=True, use_container_width=True, height=360,
                column_config={"Taux de buts": st.column_config.ProgressColumn(format="%.3f", min_value=0, max_value=0.25),
                               "Distance moy.": st.column_config.NumberColumn(format="%.1f")},
            )

    st.subheader("Plateforme")
    st.dataframe(
        pd.DataFrame([
            ("Stockage", "HDFS : 1 NameNode + 2 DataNodes, réplication 2", "localhost:9870"),
            ("Calcul", "Spark standalone : 1 master + 2 workers", "localhost:8090"),
            ("Ingestion", "Kafka (3 topics, 3 partitions)", "kafka:9092"),
            ("Orchestration", "Airflow : DAG batch + dbt", "localhost:8088"),
            ("Transformation", "dbt : schéma analytics (4 modèles, 12 tests)", "make dbt-run"),
            ("Restitution", "PostgreSQL + ce dashboard", "localhost:8501"),
        ], columns=["Couche", "Technologie", "Accès"]),
        hide_index=True, use_container_width=True,
    )


# --- Onglet 2 : tables construites par dbt -------------------------------------------------------
def dbt_tab() -> None:
    players = query("SELECT player, team, shots, goals, xg, goals_minus_xg FROM analytics.mart_player_xg "
                    "ORDER BY xg DESC LIMIT 10")
    matches = query("SELECT match_id, team, shots, goals, xg, statsbomb_xg FROM analytics.mart_match_xg")
    models = query("SELECT model, role, test_log_loss, auc_roc, precision_score, recall_score, f1_score, rank_log_loss "
                   "FROM analytics.mart_model_comparison ORDER BY rank_log_loss")

    if players is None and matches is None and models is None:
        st.info("Les tables dbt n'existent pas encore. Lancez `make dbt-run` (après `make train`, et `make stream` "
                "pour les tirs en direct).")
        return
    st.caption("Tables du schéma `analytics`, construites par dbt à partir des tables Spark, puis testées (`make dbt-test`).")

    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Top 10 joueurs par xG (hors penalties)")
        if players is None or players.empty:
            st.info("Aucun tir en direct pour l'instant : lancez `make stream` puis `make replay`, puis `make dbt-run`.")
        else:
            p = players.iloc[::-1]
            fig = go.Figure()
            fig.add_trace(go.Bar(y=p["player"], x=p["xg"], orientation="h", name="xG", marker_color=PITCH))
            fig.add_trace(go.Bar(y=p["player"], x=p["goals"], orientation="h", name="Buts", marker_color=AWAY))
            _layout(fig, 400).update_layout(barmode="group", legend={"orientation": "h", "y": 1.08, "x": 0})
            st.plotly_chart(fig, use_container_width=True)
    with right:
        st.subheader("xG vs buts, par équipe et par match")
        if matches is None or matches.empty:
            st.info("Aucun tir en direct pour l'instant.")
        else:
            top = max(float(matches["xg"].max()), float(matches["goals"].max()), 1.0) + 0.5
            fig = go.Figure(go.Scatter(x=[0, top], y=[0, top], mode="lines", line={"color": MUTED, "dash": "dot"},
                                       hoverinfo="skip", showlegend=False))
            fig.add_trace(go.Scatter(x=matches["xg"], y=matches["goals"], mode="markers", showlegend=False,
                                     marker={"size": 12, "color": HOME, "opacity": .8},
                                     customdata=matches[["team", "shots"]],
                                     hovertemplate="%{customdata[0]}<br>xG %{x:.2f}, buts %{y}<br>%{customdata[1]} tirs<extra></extra>"))
            _layout(fig, 400).update_layout(xaxis={"title": "xG cumulé", "gridcolor": GRID},
                                            yaxis={"title": "Buts marqués", "gridcolor": GRID})
            st.plotly_chart(fig, use_container_width=True)
            st.caption("Au-dessus de la diagonale : l'équipe a marqué plus que ce que ses tirs laissaient prévoir.")

    st.subheader("Comparaison des modèles (seuil de décision 0,2)")
    if models is None or models.empty:
        st.info("Lancez `make train`, puis `make dbt-run`.")
    else:
        st.dataframe(
            models.rename(columns={"model": "Modèle", "role": "Rôle", "test_log_loss": "Log loss test", "auc_roc": "AUC",
                                   "precision_score": "Précision", "recall_score": "Rappel", "f1_score": "F1",
                                   "rank_log_loss": "Rang"}),
            hide_index=True, use_container_width=True,
            column_config={c: st.column_config.NumberColumn(format="%.3f")
                           for c in ("Log loss test", "AUC", "Précision", "Rappel", "F1")},
        )
