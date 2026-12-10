"""El mismo pipeline como DAG de Airflow (alternativa a GitHub Actions). Para probarlo:

    pip install apache-airflow
    export AIRFLOW__CORE__DAGS_FOLDER=$(pwd)/airflow
    export PYTHONPATH=$(pwd)
    export YOUTUBE_API_KEY=...
    airflow standalone
"""
from datetime import datetime

from airflow.sdk import dag, task


@dag(schedule="@daily", start_date=datetime(2026, 12, 1), catchup=False, tags=["portfolio"])
def pipeline_marketing():
    @task
    def playstore() -> int:
        from pipeline.load import cargar
        from pipeline.playstore import extraer_playstore
        from pipeline.transform import transformar_fichas, transformar_resenas

        datos = extraer_playstore()
        nuevas = cargar(fichas=transformar_fichas(datos["fichas"]),
                        resenas=transformar_resenas(datos["resenas"]))
        return nuevas["resenas"]

    @task.short_circuit
    def es_lunes(logical_date=None) -> bool:
        return logical_date.weekday() == 0

    @task
    def youtube() -> int:
        from pipeline.load import cargar
        from pipeline.transform import metricas_canales, transformar_comentarios
        from pipeline.youtube import extraer_youtube

        datos = extraer_youtube()
        nuevas = cargar(canales=metricas_canales(datos["canales"]),
                        comentarios=transformar_comentarios(datos["comentarios"]))
        return nuevas["yt_comentarios"]

    # DuckDB admite un solo proceso escribiendo: las tareas corren en serie.
    playstore() >> es_lunes() >> youtube()


pipeline_marketing()
