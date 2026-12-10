"""LOAD: guarda los datos en DuckDB y exporta los indicadores a docs/data.json."""
import json
from datetime import date

import duckdb
import pandas as pd

from pipeline.config import (
    CATEGORIAS, COMENTARIOS_POR_CANAL, DASHBOARD_DATA, DB_PATH, MARKETPLACES,
    MIN_COMENTARIOS, RESENAS_POR_APP, TEMAS_QUEJA as PALABRAS_CLAVE, VIDEOS_RECIENTES,
)

TABLAS = """
CREATE TABLE IF NOT EXISTS apps_snapshot (
    fecha DATE, app_id VARCHAR, app VARCHAR,
    nota_historica DOUBLE, calificaciones BIGINT, instalaciones BIGINT,
    estrellas_1 BIGINT, estrellas_2 BIGINT, estrellas_3 BIGINT, estrellas_4 BIGINT, estrellas_5 BIGINT,
    PRIMARY KEY (fecha, app_id)
);
CREATE TABLE IF NOT EXISTS resenas (
    review_id VARCHAR PRIMARY KEY, app_id VARCHAR, app VARCHAR, fecha_resena DATE,
    estrellas INTEGER, sentimiento VARCHAR, temas VARCHAR, likes INTEGER, version VARCHAR,
    respondida BOOLEAN, horas_respuesta DOUBLE, texto VARCHAR
);
CREATE TABLE IF NOT EXISTS yt_canales (
    fecha DATE, categoria VARCHAR, canal_id VARCHAR, canal VARCHAR,
    suscriptores BIGINT, vistas_totales BIGINT, videos_total BIGINT,
    vistas_medianas BIGINT, engagement_mediano DOUBLE, videos_analizados INTEGER,
    video_id VARCHAR, video_titulo VARCHAR,
    PRIMARY KEY (fecha, categoria, canal_id)
);
CREATE TABLE IF NOT EXISTS yt_comentarios (
    comentario_id VARCHAR PRIMARY KEY, categoria VARCHAR, canal_id VARCHAR, video_id VARCHAR,
    fecha_comentario DATE, likes INTEGER, sentimiento VARCHAR,
    prob_pos DOUBLE, prob_neg DOUBLE, prob_neu DOUBLE, texto VARCHAR
);
"""

# Score 0-100 por categoría: percentiles ponderados de
#   40% alcance      -> mediana de vistas de los últimos videos
#   30% engagement   -> mediana de (likes + comentarios) / vistas
#   30% sentimiento  -> promedio de (prob_pos - prob_neg) de los comentarios, ponderado por (1 + likes)
# Canales con menos de MIN_COMENTARIOS comentarios quedan sin score.
RANKING_YOUTUBERS = f"""
WITH ultima AS (
    SELECT * FROM yt_canales WHERE fecha = (SELECT max(fecha) FROM yt_canales)
),
sentimiento AS (
    SELECT categoria, canal_id, count(*) AS comentarios,
           round(100 * avg((sentimiento = 'POS')::INT), 1) AS pct_positivo,
           round(100 * avg((sentimiento = 'NEG')::INT), 1) AS pct_negativo,
           sum((prob_pos - prob_neg) * (1 + likes)) / sum(1 + likes) AS sentimiento_neto
    FROM yt_comentarios GROUP BY 1, 2
),
base AS (
    SELECT u.*, coalesce(s.comentarios, 0) AS comentarios, s.pct_positivo, s.pct_negativo,
           s.sentimiento_neto, coalesce(s.comentarios, 0) >= {MIN_COMENTARIOS} AS evaluable
    FROM ultima u LEFT JOIN sentimiento s USING (categoria, canal_id)
),
percentiles AS (
    SELECT *,
        percent_rank() OVER w_alcance AS p_alcance,
        percent_rank() OVER w_engagement AS p_engagement,
        percent_rank() OVER w_sentimiento AS p_sentimiento
    FROM base
    WINDOW w_alcance AS (PARTITION BY categoria, evaluable ORDER BY vistas_medianas NULLS FIRST),
           w_engagement AS (PARTITION BY categoria, evaluable ORDER BY engagement_mediano NULLS FIRST),
           w_sentimiento AS (PARTITION BY categoria, evaluable ORDER BY sentimiento_neto)
)
SELECT categoria, canal, canal_id, video_id, video_titulo, suscriptores, vistas_medianas,
       round(100 * engagement_mediano, 2) AS engagement_pct, comentarios, pct_positivo, pct_negativo,
       round(100 * sentimiento_neto) AS sentimiento_neto,
       CASE WHEN evaluable THEN round(100 * (0.4 * p_alcance + 0.3 * p_engagement + 0.3 * p_sentimiento)) END AS score
FROM percentiles
ORDER BY categoria, score DESC NULLS LAST, vistas_medianas DESC
"""

# Nota histórica vs. reseñas de los últimos 30 días disponibles.
REPUTACION_MARKETPLACES = """
WITH ficha AS (
    SELECT * FROM apps_snapshot WHERE fecha = (SELECT max(fecha) FROM apps_snapshot)
),
recientes AS (
    SELECT app_id,
           count(*) AS resenas,
           round(avg(estrellas), 2) AS nota_reciente,
           round(100 * avg((sentimiento = 'negativo')::INT), 1) AS pct_negativo,
           round(100 * avg(respondida::INT), 1) AS pct_respondidas,
           round(median(horas_respuesta), 1) AS horas_respuesta_mediana,
           min(fecha_resena)::VARCHAR AS desde, max(fecha_resena)::VARCHAR AS hasta
    FROM resenas
    WHERE fecha_resena >= (SELECT max(fecha_resena) FROM resenas) - INTERVAL 30 DAY
    GROUP BY 1
)
SELECT f.app, round(f.nota_historica, 2) AS nota_historica, f.calificaciones, f.instalaciones,
       r.nota_reciente, round(r.nota_reciente - f.nota_historica, 2) AS diferencia,
       r.pct_negativo, r.pct_respondidas, r.horas_respuesta_mediana, r.resenas, r.desde, r.hasta
FROM ficha f JOIN recientes r USING (app_id)
ORDER BY r.nota_reciente DESC
"""

# % de reseñas negativas de los últimos 30 días que menciona cada tema.
TEMAS_QUEJA = """
WITH negativas AS (
    SELECT app, review_id, temas FROM resenas
    WHERE sentimiento = 'negativo'
      AND fecha_resena >= (SELECT max(fecha_resena) FROM resenas) - INTERVAL 30 DAY
),
total AS (SELECT app, count(*) AS n FROM negativas GROUP BY 1),
menciones AS (
    SELECT app, unnest(string_split(temas, ',')) AS tema FROM negativas WHERE temas <> ''
)
SELECT m.app, m.tema, count(*) AS resenas, any_value(t.n) AS negativas,
       round(100 * count(*) / any_value(t.n), 1) AS pct
FROM menciones m JOIN total t USING (app)
GROUP BY 1, 2 ORDER BY 1, 4 DESC
"""

EVOLUCION_SEMANAL = """
SELECT date_trunc('week', fecha_resena)::DATE::VARCHAR AS semana, app,
       round(avg(estrellas), 2) AS nota, count(*) AS resenas
FROM resenas
WHERE fecha_resena >= (SELECT max(fecha_resena) FROM resenas) - INTERVAL 12 WEEK
GROUP BY 1, 2 ORDER BY 1, 2
"""


def _valor(con, sql):
    return con.execute(sql).fetchall()[0][0]


def _insertar(con, tabla: str, df: pd.DataFrame, reemplazar: bool) -> int:
    """INSERT OR IGNORE / OR REPLACE por nombre de columna. Devuelve la cantidad de filas nuevas."""
    if df is None or df.empty:
        return 0
    antes = _valor(con, f"SELECT count(*) FROM {tabla}")
    con.register("nuevas", df)
    modo = "REPLACE" if reemplazar else "IGNORE"
    con.execute(f"INSERT OR {modo} INTO {tabla} BY NAME SELECT * FROM nuevas").fetchall()
    con.unregister("nuevas")
    return _valor(con, f"SELECT count(*) FROM {tabla}") - antes


def cargar(fichas=None, resenas=None, canales=None, comentarios=None) -> dict:
    """Inserta sin duplicar (claves únicas) y regenera docs/data.json."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(DB_PATH)) as con:
        for sentencia in TABLAS.split(";"):
            if sentencia.strip():
                con.execute(sentencia).fetchall()
        nuevas = {
            "apps_snapshot": _insertar(con, "apps_snapshot", fichas, reemplazar=True),
            "resenas": _insertar(con, "resenas", resenas, reemplazar=False),
            "yt_canales": _insertar(con, "yt_canales", canales, reemplazar=True),
            "yt_comentarios": _insertar(con, "yt_comentarios", comentarios, reemplazar=False),
        }
        exportar_dashboard(con)
    return nuevas


def exportar_dashboard(con) -> None:
    def consulta(sql):
        return json.loads(con.execute(sql).df().to_json(orient="records", force_ascii=False))

    def fecha_max(tabla, columna):
        return _valor(con, f"SELECT max({columna})::VARCHAR FROM {tabla}")

    datos = {
        "generado": date.today().isoformat(),
        "categorias": CATEGORIAS,
        "parametros": {
            "videos_recientes": VIDEOS_RECIENTES,
            "comentarios_por_canal": COMENTARIOS_POR_CANAL,
            "min_comentarios": MIN_COMENTARIOS,
            "resenas_por_app": RESENAS_POR_APP,
            "marketplaces": list(MARKETPLACES.values()),
            "temas_queja": list(PALABRAS_CLAVE),
        },
        "tablas": {t: _valor(con, f"SELECT count(*) FROM {t}")
                   for t in ("yt_canales", "yt_comentarios", "resenas", "apps_snapshot")},
        "youtube": {
            "actualizado": fecha_max("yt_canales", "fecha"),
            "comentarios_analizados": _valor(con, "SELECT count(*) FROM yt_comentarios"),
            "ranking": consulta(RANKING_YOUTUBERS),
        },
        "marketplaces": {
            "actualizado": fecha_max("resenas", "fecha_resena"),
            "resenas_totales": _valor(con, "SELECT count(*) FROM resenas"),
            "reputacion": consulta(REPUTACION_MARKETPLACES),
            "temas_queja": consulta(TEMAS_QUEJA),
            "evolucion_semanal": consulta(EVOLUCION_SEMANAL),
        },
    }
    DASHBOARD_DATA.parent.mkdir(parents=True, exist_ok=True)
    DASHBOARD_DATA.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
