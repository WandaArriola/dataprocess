"""Parámetros del pipeline: productos, búsquedas, marketplaces y reglas de clasificación."""
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "warehouse.duckdb"
DASHBOARD_DATA = ROOT / "docs" / "data.json"

PAIS = "ar"
IDIOMA = "es"

# --- YouTube ---
CATEGORIAS = {
    "tecnologia": {"producto": "Notebook gamer", "busqueda": "notebook gamer argentina"},
    "hogar": {"producto": "Cafetera eléctrica", "busqueda": "review cafetera"},
    "cuidado_personal": {"producto": "Protector solar", "busqueda": "protector solar recomendaciones"},
}
CANALES_POR_CATEGORIA = 8
MAX_PAGINAS_BUSQUEDA = 10      # cada página consume 100 de las 10.000 unidades diarias
VIDEOS_RECIENTES = 10
COMENTARIOS_POR_CANAL = 50
MIN_COMENTARIOS = 10           # mínimo para asignar puntaje a un canal
# Marcas o medios que la regla de youtube.py no detecta.
CANALES_EXCLUIDOS = {"Gadnic"}
DIA_YOUTUBE = 0                # 0 = lunes

# --- Google Play ---
MARKETPLACES = {
    "com.mercadolibre": "Mercado Libre",
    "com.amazon.mShop.android.shopping": "Amazon",
    "com.alibaba.aliexpresshd": "AliExpress",
    "com.einnovation.temu": "Temu",
    "com.zzkko": "Shein",
}
RESENAS_POR_APP = 300  # las más recientes, por corrida

# Temas de queja: expresiones regulares sobre el texto de la reseña.
TEMAS_QUEJA = {
    "envío y entrega": r"env[ií]o|entreg|lleg|demor|tard|paquete|correo|aduana",
    "reembolso y devolución": r"reembols|devoluci|devolv|devuelv|reintegr",
    "producto y calidad": r"calidad|falso|trucho|roto|da[ñn]ad|defectu|diferente|no es lo que",
    "cobros y pagos": r"cobr|pag[oóué]|tarjeta|precio|caro|impuesto|cuota",
    "atención al cliente": r"atenci|soporte|ayuda|reclam|respuesta|respond|chat",
    "cuenta y app": r"cuenta|bloque|suspend|actualiz|se cierra|no abre|error|\blent[oa]",
}


def es_dia_youtube(hoy: date | None = None) -> bool:
    return (hoy or date.today()).weekday() == DIA_YOUTUBE
