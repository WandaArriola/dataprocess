"""Clasificación de sentimiento con RoBERTuito (pysentimiento), ejecutado en CPU."""
from functools import cache

MODELO = "pysentimiento/robertuito-sentiment-analysis"


@cache
def _clasificador():
    from transformers import pipeline
    return pipeline("text-classification", model=MODELO, device="cpu", top_k=None)


def clasificar(textos: list[str]) -> list[dict]:
    """Devuelve, por texto, la clase ganadora (POS/NEG/NEU) y la probabilidad de cada una."""
    if not textos:
        return []
    from pysentimiento.preprocessing import preprocess_tweet

    limpios = [preprocess_tweet(t, lang="es") for t in textos]
    salida = _clasificador()(limpios, truncation=True, max_length=128, batch_size=32)
    resultados = []
    for probas in salida:
        p = {x["label"]: round(x["score"], 3) for x in probas}
        resultados.append({
            "sentimiento": max(p, key=p.get),
            "prob_pos": p["POS"], "prob_neg": p["NEG"], "prob_neu": p["NEU"],
        })
    return resultados
