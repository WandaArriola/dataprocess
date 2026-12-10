from pipeline.transform import (
    metricas_canales, sentimiento_por_estrellas, temas_de_queja,
    transformar_comentarios, transformar_resenas,
)


def test_sentimiento_por_estrellas():
    assert [sentimiento_por_estrellas(e) for e in (1, 2, 3, 4, 5)] == [
        "negativo", "negativo", "neutro", "positivo", "positivo"
    ]


def test_temas_de_queja():
    assert temas_de_queja("Nunca llegó el paquete y no me hacen el reembolso") == \
        "envío y entrega,reembolso y devolución"
    assert temas_de_queja("Excelente app") == ""  # "excelente" no debe contar como "lento"


def test_transformar_resenas_limpia_y_enriquece():
    base = {"app_id": "com.mercadolibre", "estrellas": 1, "likes": 3, "version": "1.0",
            "fecha_resena": "2026-12-01T10:00:00", "respuesta": None, "fecha_respuesta": None}
    filas = [
        {**base, "review_id": "a", "texto": "  Me cobraron dos veces "},
        {**base, "review_id": "a", "texto": "duplicada"},
        {**base, "review_id": "b", "texto": None, "estrellas": 5,
         "respuesta": "Gracias!", "fecha_respuesta": "2026-12-01T14:30:00"},
        # reseña editada después de la respuesta: la demora daría negativa
        {**base, "review_id": "c", "texto": "ok", "respuesta": "Hola",
         "fecha_respuesta": "2026-11-30T10:00:00"},
    ]
    df = transformar_resenas(filas)
    assert len(df) == 3
    assert df.loc[0, "texto"] == "Me cobraron dos veces"
    assert df.loc[0, "app"] == "Mercado Libre"
    assert df.loc[0, "temas"] == "cobros y pagos"
    assert not df.loc[0, "respondida"]
    assert df.loc[1, "respondida"] and df.loc[1, "horas_respuesta"] == 4.5
    assert df["horas_respuesta"].isna()[2]


def test_metricas_canales_usa_mediana():
    canal = {
        "categoria": "hogar", "canal_id": "c1", "canal": "Canal", "suscriptores": 1000,
        "vistas_totales": 50000, "videos_total": 20, "video_id": "v1", "video_titulo": "Video",
        "videos_recientes": [
            {"video_id": "v1", "vistas": 100, "likes": 10, "comentarios": 0},
            {"video_id": "v2", "vistas": 200, "likes": 10, "comentarios": 10},
            {"video_id": "v3", "vistas": 1_000_000, "likes": 1000, "comentarios": 0},  # viral aislado
            {"video_id": "v4", "vistas": None, "likes": None, "comentarios": None},
        ],
    }
    fila = metricas_canales([canal]).iloc[0]
    assert fila["vistas_medianas"] == 200
    assert fila["engagement_mediano"] == 0.1
    assert fila["videos_analizados"] == 3


def test_transformar_comentarios_con_clasificador_falso():
    filas = [
        {"comentario_id": "1", "categoria": "hogar", "canal_id": "c1", "video_id": "v1",
         "texto": " Genial ", "likes": 2, "fecha_comentario": "2026-12-01T10:00:00Z"},
        {"comentario_id": "1", "categoria": "hogar", "canal_id": "c1", "video_id": "v1",
         "texto": "Genial", "likes": 2, "fecha_comentario": "2026-12-01T10:00:00Z"},
        {"comentario_id": "2", "categoria": "hogar", "canal_id": "c1", "video_id": "v1",
         "texto": "   ", "likes": 0, "fecha_comentario": "2026-12-01T10:00:00Z"},
    ]
    falso = lambda textos: [
        {"sentimiento": "POS", "prob_pos": 0.9, "prob_neg": 0.05, "prob_neu": 0.05} for _ in textos
    ]
    df = transformar_comentarios(filas, clasificar=falso)
    assert len(df) == 1
    assert df.loc[0, "texto"] == "Genial"
    assert df.loc[0, "sentimiento"] == "POS"
