"""Corre el pipeline completo: extract -> transform -> load.

    python run.py              # Play Store todos los días; YouTube solo los lunes
    python run.py --youtube    # fuerza también YouTube (necesita YOUTUBE_API_KEY)
    python run.py --solo-dashboard   # regenera docs/data.json desde la base, sin bajar nada
"""
import json
import os
import sys
from datetime import date

from pipeline.config import RAW_DIR, es_dia_youtube


def guardar_crudo(nombre: str, datos: dict) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    destino = RAW_DIR / f"{nombre}_{date.today().isoformat()}.json"
    destino.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")


def main(forzar_youtube: bool = False, solo_dashboard: bool = False) -> None:
    from pipeline import transform
    from pipeline.load import cargar

    if solo_dashboard:
        cargar()
        print("Dashboard regenerado.")
        return

    print("1/3 Extract")
    from pipeline.playstore import extraer_playstore
    playstore = extraer_playstore()
    guardar_crudo("playstore", playstore)

    youtube = None
    if forzar_youtube or es_dia_youtube():
        if not os.environ.get("YOUTUBE_API_KEY"):
            sys.exit("Falta la variable de entorno YOUTUBE_API_KEY.")
        from pipeline.youtube import extraer_youtube
        youtube = extraer_youtube()
        guardar_crudo("youtube", youtube)
    else:
        print("  YouTube: se saltea (corre los lunes o con --youtube)")

    print("2/3 Transform")
    tablas = {
        "fichas": transform.transformar_fichas(playstore["fichas"]),
        "resenas": transform.transformar_resenas(playstore["resenas"]),
    }
    if youtube:
        tablas["canales"] = transform.metricas_canales(youtube["canales"])
        tablas["comentarios"] = transform.transformar_comentarios(youtube["comentarios"])

    print("3/3 Load")
    nuevas = cargar(**tablas)
    print("Listo. Filas nuevas:", nuevas)


if __name__ == "__main__":
    main(forzar_youtube="--youtube" in sys.argv, solo_dashboard="--solo-dashboard" in sys.argv)
