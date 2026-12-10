"""TRANSFORM: limpia reseñas y comentarios, y calcula sentimiento, temas de queja y métricas."""
import re
from datetime import date
from statistics import median

import pandas as pd

from pipeline.config import MARKETPLACES, TEMAS_QUEJA


def sentimiento_por_estrellas(estrellas: int) -> str:
    """Las reseñas ya traen estrellas: 1-2 negativo, 3 neutro, 4-5 positivo."""
    if estrellas <= 2:
        return "negativo"
    if estrellas == 3:
        return "neutro"
    return "positivo"


def temas_de_queja(texto: str) -> str:
    """Temas mencionados en el texto, separados por coma ('' si ninguno)."""
    texto = texto.lower()
    return ",".join(tema for tema, patron in TEMAS_QUEJA.items() if re.search(patron, texto))


def transformar_fichas(fichas: list[dict], fecha: date | None = None) -> pd.DataFrame:
    df = pd.DataFrame(fichas)
    df.insert(0, "fecha", fecha or date.today())
    return df


def transformar_resenas(filas: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(filas)
    if df.empty:
        return df

    df = df.dropna(subset=["review_id", "estrellas"]).drop_duplicates("review_id").reset_index(drop=True)
    df["texto"] = df["texto"].fillna("").str.strip()
    df["estrellas"] = df["estrellas"].astype(int)
    df["app"] = df["app_id"].map(MARKETPLACES)
    fecha = pd.to_datetime(df["fecha_resena"])
    respuesta = pd.to_datetime(df["fecha_respuesta"])
    df["fecha_resena"] = fecha.dt.date
    df["respondida"] = df["respuesta"].fillna("").str.len() > 0
    # Negativo si la reseña se editó después de la respuesta: se descarta.
    horas = (respuesta - fecha).dt.total_seconds() / 3600
    df["horas_respuesta"] = horas.where(horas >= 0).round(1)
    df["sentimiento"] = df["estrellas"].map(sentimiento_por_estrellas)
    df["temas"] = df["texto"].map(temas_de_queja)

    return df[
        ["review_id", "app_id", "app", "fecha_resena", "estrellas", "sentimiento",
         "temas", "likes", "version", "respondida", "horas_respuesta", "texto"]
    ]


def metricas_canales(canales: list[dict], fecha: date | None = None) -> pd.DataFrame:
    """Una fila por canal y categoría. Usa la mediana para que un video viral aislado no distorsione."""
    filas = []
    for c in canales:
        videos = [v for v in c["videos_recientes"] if v["vistas"]]
        engagement = [((v["likes"] or 0) + (v["comentarios"] or 0)) / v["vistas"] for v in videos]
        filas.append({
            "fecha": fecha or date.today(),
            "categoria": c["categoria"],
            "canal_id": c["canal_id"],
            "canal": c["canal"],
            "suscriptores": c["suscriptores"],
            "vistas_totales": c["vistas_totales"],
            "videos_total": c["videos_total"],
            "vistas_medianas": int(median(v["vistas"] for v in videos)) if videos else None,
            "engagement_mediano": round(median(engagement), 4) if engagement else None,
            "videos_analizados": len(videos),
            "video_id": c["video_id"],
            "video_titulo": c["video_titulo"],
        })
    return pd.DataFrame(filas)


def transformar_comentarios(filas: list[dict], clasificar=None) -> pd.DataFrame:
    """Limpia los comentarios y les agrega el sentimiento del modelo."""
    df = pd.DataFrame(filas)
    if df.empty:
        return df

    df = df.drop_duplicates("comentario_id").reset_index(drop=True)
    df["texto"] = df["texto"].fillna("").str.strip()
    df = df[df["texto"] != ""].reset_index(drop=True)
    if df.empty:
        return df
    df["fecha_comentario"] = pd.to_datetime(df["fecha_comentario"]).dt.date

    if clasificar is None:
        from pipeline.sentimiento import clasificar
    df = pd.concat([df, pd.DataFrame(clasificar(df["texto"].tolist()))], axis=1)

    return df[
        ["comentario_id", "categoria", "canal_id", "video_id", "fecha_comentario", "likes",
         "sentimiento", "prob_pos", "prob_neg", "prob_neu", "texto"]
    ]
