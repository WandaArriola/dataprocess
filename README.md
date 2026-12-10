# ¿Con qué youtuber promocionar un producto y en qué marketplace venderlo?

Este es un proyecto personal de portfolio. Armé un pipeline de datos de punta a punta que, con **datos públicos reales de Argentina**,
recomienda con qué youtuber promocionar tres productos (notebook gamer, cafetera eléctrica y protector solar) y en qué
marketplace venderlos (Mercado Libre, Amazon, AliExpress, Temu y Shein).

Lo planteé como un primer análisis macro, que puede ser el punto de partida de un análisis más fino. La lógica de negocio
para comparar canales y marketplaces la diseñé yo, con fines ilustrativos.

**Reporte:** https://wandaarriola.github.io/dataprocess/

---

## Pipeline

```
YouTube Data API ─┐
                  ├─► Extract ─► Transform ─► Load (DuckDB) ─► docs/data.json ─► Reporte (GitHub Pages)
Google Play ──────┘   (Python)   (pandas + IA)   (SQL)
                └──────────── GitHub Actions: todos los días a las 06:00 ────────────┘
```

| Etapa | Qué hice | Archivo |
|---|---|---|
| **Extract** | En YouTube busco videos del último año sobre cada producto, me quedo con los canales de Argentina y traigo sus últimos 10 videos y hasta 50 comentarios. En Google Play traigo la ficha y las 300 reseñas más recientes de cada marketplace. Cada corrida guarda una copia cruda en JSON. | `pipeline/youtube.py`, `pipeline/playstore.py` |
| **Transform** | Limpio y quito duplicados, calculo alcance e interacción, clasifico el sentimiento de los comentarios con un modelo de lenguaje en español y detecto los temas de queja. | `pipeline/transform.py`, `pipeline/sentimiento.py` |
| **Load** | Inserto en DuckDB sin duplicar y calculo los indicadores con SQL. Elegí DuckDB para agilizar el desarrollo del proyecto; en trabajos más grandes convendría una base con una infraestructura más robusta, como PostgreSQL, Oracle o SQL Server. | `pipeline/load.py` |
| **Reporte** | Página estática que lee `docs/data.json`. Los textos de recomendación se generan a partir de los datos, así siguen siendo correctos cuando se actualizan. Para este análisis alcanzó con un dashboard estático en HTML; en una segunda versión, con más datos para analizar, sería recomendable una herramienta de visualización como Power BI, que permita interactuar con filtros. | `docs/index.html` |
| **Orquestación** | GitHub Actions corre los tests, ejecuta el pipeline y guarda los datos actualizados. YouTube corre solo los lunes por el límite de su API. En una segunda versión, si crecen el volumen y el análisis de los datos, sería recomendable un orquestador como Airflow, que tiene herramientas muy útiles para controlar las ejecuciones. | `.github/workflows/pipeline-diario.yml` |

Los parámetros (productos, búsquedas, marketplaces, temas de queja) están en `pipeline/config.py`.

---

## Cómo tomé las decisiones

**Qué youtuber conviene**
- **No uso los suscriptores para decidir.** Muestran el tamaño histórico del canal, no cuánta gente lo mira hoy ni qué opina.
- **Asigno un puntaje de 0 a 100** comparando los canales de cada producto entre sí: **40% alcance** (mediana de vistas de los últimos 10 videos),
  **30% interacción** ((likes + comentarios) / vistas) y **30% opinión** (sentimiento de los comentarios). Así, el 60% mide la calidad de la audiencia.
- **Uso la mediana y no el promedio**, para que un video viral aislado no distorsione.
- **Les doy más peso a los comentarios con más likes**, porque representan una opinión compartida por más gente.
- **Pido un mínimo de 10 comentarios** para puntuar un canal, con menos no hay opinión suficiente.
- **Excluyo marcas, tiendas y medios**, porque no son creadores contratables (regla por nombre y descripción, más una lista manual).

**En qué marketplace vender**
- **Priorizo la nota reciente sobre la histórica**: la nota de la tienda acumula años y cambia muy despacio.
- **Tomo el sentimiento de las estrellas** (1-2 negativa, 3 neutra, 4-5 positiva), porque las reseñas ya traen la calificación del usuario.
- **Detecto los temas de queja por palabras clave** en las reseñas negativas (envío, reembolsos, calidad, cobros, atención, app). Una reseña puede tener varios.

**Fuentes que descarté**
- **API de Mercado Libre**: la integré, pero para apps de terceros ya no entrega precios ni ventas. Usarla habría sugerido un dato que no existe (el código quedó en `apis/`).
- **Edad de la audiencia**: ninguna fuente pública la informa, y asignarla a mano habría sido inventar el dato.
  Un análisis por rango etario sería un buen punto a sumar en una próxima versión, con una fuente que lo informe.

---

## Cómo manejo los datos

- **Duplicados**: los elimino por identificador (reseña, comentario, canal + fecha).
- **Carga idempotente (fallas o reintentos)**: uso claves únicas e `INSERT OR IGNORE / REPLACE`, así que repetir una corrida no duplica datos.
- **Historial**: las reseñas y las métricas de los canales se acumulan día a día en DuckDB (`data/warehouse.duckdb`).
- **Datos crudos**: guardo el JSON original de cada corrida en `data/raw/` (no se sube al repo) para poder reprocesar sin volver a llamar a las APIs.
- **Calidad**: descarto textos vacíos y tiempos de respuesta negativos (ocurren cuando el usuario edita la reseña después de que la empresa respondió).
- **Credenciales**: las guardo en `.env` y en los secrets de GitHub; nunca en el código.

---

## Limitaciones

- Los datos son reales pero de **acceso público**: no incluyen ventas, edad, género ni tarifas de los creadores, que solo se consiguen con fuentes pagas.
- El puntaje identifica la mejor audiencia, **no predice ventas**.
- El sentimiento lo estima un modelo y puede fallar con ironías; por eso en el reporte también muestro los % de comentarios positivos y negativos.
- Algunos productos tienen **pocos canales con comentarios suficientes**: en esos casos la recomendación es orientativa.
- Google Play puede incluir **reseñas de otros países** de habla hispana, y las 300 reseñas cubren desde un día hasta varias semanas según la app.

---

**Stack:** Python · pandas · SQL (DuckDB) · YouTube Data API · google-play-scraper · Hugging Face (RoBERTuito) ·
pytest · GitHub Actions · GitHub Pages · Chart.js · Airflow (DAG opcional en `airflow/`).
