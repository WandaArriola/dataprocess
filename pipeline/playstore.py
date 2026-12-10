"""EXTRACT Play Store: ficha y reseñas más recientes de cada marketplace."""
from google_play_scraper import Sort, app, reviews

from pipeline.config import IDIOMA, MARKETPLACES, PAIS, RESENAS_POR_APP


def extraer_playstore() -> dict:
    fichas, resenas = [], []
    for app_id, nombre in MARKETPLACES.items():
        ficha = app(app_id, lang=IDIOMA, country=PAIS)
        histograma = ficha.get("histogram") or [None] * 5
        fichas.append(
            {
                "app_id": app_id,
                "app": nombre,
                "nota_historica": ficha.get("score"),
                "calificaciones": ficha.get("ratings"),
                "instalaciones": ficha.get("realInstalls") or ficha.get("minInstalls"),
                **{f"estrellas_{i}": histograma[i - 1] for i in range(1, 6)},
            }
        )

        resultado, _ = reviews(
            app_id, lang=IDIOMA, country=PAIS, sort=Sort.NEWEST, count=RESENAS_POR_APP
        )
        for r in resultado:
            resenas.append(
                {
                    "review_id": r["reviewId"],
                    "app_id": app_id,
                    "texto": r["content"],
                    "estrellas": r["score"],
                    "likes": r.get("thumbsUpCount") or 0,
                    "version": r.get("appVersion"),
                    "fecha_resena": r["at"].isoformat(),
                    "respuesta": r.get("replyContent"),
                    "fecha_respuesta": r["repliedAt"].isoformat() if r.get("repliedAt") else None,
                }
            )
        print(f"  {nombre}: {len(resultado)} reseñas")
    return {"fichas": fichas, "resenas": resenas}
