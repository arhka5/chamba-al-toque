"""Genera el sitio estático de Chamba al Toque a partir de ofertas.json.

Uso: python site/build.py --data out/ofertas.json --out public [--state state.json]

Sigue docs/SEO_SPEC.md: una página por oferta con JobPosting, listados por
departamento, entidad y tema, ofertas cerradas con noindex durante 30 días,
sitemaps con lastmod real y validaciones antes de publicar.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from html import escape as escapar_html
from pathlib import Path
from statistics import median
from urllib.parse import quote, urlparse

from jinja2 import Environment, FileSystemLoader, select_autoescape

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import textos as T  # noqa: E402
import cursos as C  # noqa: E402
import guias as G  # noqa: E402

LIMA = timezone(timedelta(hours=-5))
# ---- Configuración del dueño del sitio (variables de entorno; en GitHub: Settings → Secrets and variables
#      → Actions → Variables, y el workflow las pasa). Vacías = no se carga nada de terceros.
BASE_URL = os.environ.get("CHAMBA_SITE_URL") or "https://chambearhoy.toca.pe"  # o --base-url
CONTACTO = os.environ.get("CHAMBA_CONTACTO") or "3b3n3z3r333@gmail.com"  # correo público de contacto
ADSENSE = os.environ.get("CHAMBA_ADSENSE", "")  # p. ej. "ca-pub-1234567890123456" (tu cuenta de AdSense)
GOATCOUNTER = os.environ.get("CHAMBA_GOATCOUNTER", "")  # p. ej. "misitio" si tu panel es misitio.goatcounter.com
# ---- Quién hace el sitio. Chamba al Toque es una herramienta gratuita de toca.pe: se menciona de forma discreta
#      en el pie, el menú lateral, /acerca/ y los datos estructurados. Los enlaces llevan utm para medir visitas.
CREADOR = {
    "nombre": "toca.pe", "url": "https://toca.pe/", "que": "agencia de diseño web y marketing digital en Perú",
    "contacto": "https://toca.pe/contacto/",  # botón "Cotiza gratis"
    "servicios": [  # (nombre, enlace) en el bloque de la portada
        ("Páginas web", "https://toca.pe/servicios/paginas-web/"),
        ("Tiendas online con Yape y Plin", "https://toca.pe/servicios/tiendas-online/"),
        ("Marketing digital", "https://toca.pe/servicios/marketing-digital/"),
        ("CRM a medida", "https://toca.pe/servicios/crm/"),
    ],
}
OTRAS_HERRAMIENTAS = [  # otras herramientas gratis de toca.pe (pie y /acerca/)
    ("Licitaciones del Estado", "https://licitarhoy.toca.pe/", "procesos de contratación pública al día"),
    ("Cortes de luz programados", "https://cortehoy.toca.pe/", "cortes de luz por distrito"),
]


def enlace_creador(url: str, lugar: str) -> str:
    """Enlace a un sitio de toca.pe con utm, para ver en su analítica cuántos llegan desde Chamba al Toque."""
    return f"{url}?utm_source=chambearhoy&utm_medium=referral&utm_campaign={lugar}"


# ---- Imágenes de cada sección. Son ilustraciones propias (SVG livianos que cambian solos al modo oscuro).
#      Para usar una foto: guárdala en site/static/img/ y cambia la ruta aquí. Medida recomendada 960×600
#      (proporción 8:5), en .webp o .jpg de menos de 120 KB. Borra una línea para quitar esa imagen.
IMAGENES = {
    "/como-postular-cas/": "/img/ilustraciones/como-postular-cas.svg",
    "/como-leer-las-bases/": "/img/ilustraciones/como-leer-las-bases.svg",
    "/hoja-de-vida-documentada/": "/img/ilustraciones/hoja-de-vida-documentada.svg",
    "/errores-al-postular/": "/img/ilustraciones/errores-al-postular.svg",
    "/como-postular-a-practicas/": "/img/ilustraciones/como-postular-a-practicas.svg",
    "/cursos-gratis/": "/img/ilustraciones/cursos.svg",
    "portada-acerca": "/img/ilustraciones/entidades.svg",  # bloque "¿Qué es Chamba al Toque?"
    "sin-resultados": "/img/ilustraciones/sin-resultados.svg",  # 404 y búsqueda sin resultados
}
# ---- Espacios para tus fotos: basta guardar el archivo en site/static/img/fotos/ con el nombre del espacio
#      (.webp, .jpg, .png o .avif) y volver a generar. Sin archivo, el espacio no se muestra.
#      Para ver dónde va cada espacio: CHAMBA_VER_ESPACIOS=1 python site/build.py ...  (marca cada hueco).
#      Lista completa y medidas en site/static/img/fotos/LEEME.txt
FOTOS_DIR = HERE / "static" / "img" / "fotos"
VER_ESPACIOS = os.environ.get("CHAMBA_VER_ESPACIOS", "") not in ("", "0")


def foto(clave: str) -> str | None:
    """Ruta pública de la foto del espacio `clave` (p. ej. "portada-heroe", "departamento-lima") o None."""
    for ext in ("webp", "avif", "jpg", "jpeg", "png"):
        if (FOTOS_DIR / f"{clave}.{ext}").is_file():
            return f"/img/fotos/{clave}.{ext}"
    return f"#espacio:{clave}" if VER_ESPACIOS else None


def clave_de(path: str) -> str:
    """"/departamento/lima/" -> "departamento-lima" (el nombre de archivo de su foto)."""
    return path.strip("/").replace("/", "-") or "portada"


FUENTE_URL = "https://app.servir.gob.pe/DifusionOfertasExterno/faces/consultas/ofertas_laborales.xhtml"
PRACTICAS_URL = "https://app.servir.gob.pe/DifusionOfertasExterno/faces/consultas/modalidades_formativas.xhtml"

POR_PAGINA = 25
UMBRAL_ENTIDAD = 3
UMBRAL_TEMA = 20
UMBRAL_DEP_TEMA = 10
UMBRAL_PRACTICAS = 3  # una subpágina de /practicas/ se indexa desde 3 avisos
UMBRAL_SUELDO = 3  # "sueldo típico" (mediana) en un listado desde 3 ofertas con sueldo
UMBRAL_SUELDO_TABLA = 5  # una fila de /sueldos-en-el-estado/ desde 5 ofertas con sueldo
UMBRAL_PERFIL = 5  # "cómo convoca" una entidad (vigentes + cerradas recientes) desde 5 convocatorias
DIAS_CERRADA = 30
DIAS_ENTIDAD_VACIA = 90  # la página de una entidad sin ofertas sigue (noindex) para no dar 404 desde Google
MIN_PROPORCION = 0.5  # salvaguarda: no publicar si llega menos de la mitad
PORTADA_ULTIMAS = 12  # = TODAS_POR_PAGINA: la portada es la página 1 de /convocatorias/
TODAS_POR_PAGINA = 12
SUELDO_MINIMO_CREIBLE = 300  # por debajo es un error de carga (hay ofertas con "S/ 1")
SUELDO_MAXIMO_CREIBLE = 50000  # por encima también ("S/ 836,419" en una convocatoria de especialista)
VACANTES_MAXIMO_CREIBLE = 300  # el Poder Judicial cargó el sueldo como vacantes: "6,620 plazas"
TELEGRAM_MAX = 15  # ofertas por mensaje del canal; el resto queda en el enlace a /nuevas/

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]

DEPARTAMENTOS = {
    "AMAZONAS": "Amazonas", "ANCASH": "Áncash", "APURIMAC": "Apurímac", "AREQUIPA": "Arequipa",
    "AYACUCHO": "Ayacucho", "CAJAMARCA": "Cajamarca", "CALLAO": "Callao", "CUSCO": "Cusco",
    "HUANCAVELICA": "Huancavelica", "HUANUCO": "Huánuco", "ICA": "Ica", "JUNIN": "Junín",
    "LA LIBERTAD": "La Libertad", "LAMBAYEQUE": "Lambayeque", "LIMA": "Lima", "LORETO": "Loreto",
    "MADRE DE DIOS": "Madre de Dios", "MOQUEGUA": "Moquegua", "PASCO": "Pasco", "PIURA": "Piura",
    "PUNO": "Puno", "SAN MARTIN": "San Martín", "TACNA": "Tacna", "TUMBES": "Tumbes",
    "UCAYALI": "Ucayali",
}

REGIMENES = {
    "CAS": ("CAS (D.Leg. 1057)", "Convocatoria CAS", ["FULL_TIME"]),
    "728": ("Régimen laboral privado (D.Leg. 728)", "Convocatoria D.Leg. 728", ["FULL_TIME"]),
    "276": ("Carrera administrativa (D.Leg. 276)", "Convocatoria D.Leg. 276", ["FULL_TIME"]),
    "Ley del Servicio Civil": ("Ley del Servicio Civil (Ley 30057)", "Convocatoria del Servicio Civil", ["FULL_TIME"]),
}

def tipo_jornada(o: dict) -> str | None:
    """employmentType de las convocatorias sin régimen (jueces, docentes universitarios). Sin dato, nada."""
    texto = f"{o.get('convocatoria') or ''} {o.get('cargo') or ''}".upper()
    if "TIEMPO PARCIAL" in texto:
        return "PART_TIME"
    if "JUECES" in texto or re.search(r"TIEMPO COMPLETO|DEDICACI[OÓ]N EXCLUSIVA", texto):
        return "FULL_TIME"
    return None


TEMAS = [
    {
        "slug": "convocatorias-cas", "nombre": "Convocatorias CAS",
        "title": "Convocatorias CAS {anio}: ofertas vigentes en el Estado",
        "corto": "Convocatorias CAS {anio}",
        "h1": "Convocatorias CAS {anio}",
        "intro": "Convocatorias del régimen CAS (Decreto Legislativo 1057), el más usado por municipalidades, "
                 "ministerios y hospitales para contratar personal.",
        "filtro": lambda o: o["regimen"] == "CAS",
    },
    {
        "slug": "sin-experiencia", "nombre": "Sin experiencia",
        "title": "Trabajos en el Estado sin experiencia {anio}",
        "corto": "Trabajos en el Estado sin experiencia {anio}",
        "h1": "Trabajos sin experiencia en entidades públicas {anio}",
        "intro": "Convocatorias públicas donde la entidad no pide experiencia laboral previa.",
        "filtro": lambda o: o["req"]["sin_experiencia"],
    },
    {
        "slug": "hasta-un-ano-de-experiencia", "nombre": "Hasta 1 año de experiencia",
        "title": "Trabajos en el Estado con poca experiencia {anio}: hasta 1 año",
        "corto": "Trabajos con hasta 1 año de experiencia {anio}",
        "h1": "Convocatorias que piden hasta 1 año de experiencia {anio}",
        "intro": "Casi todas las plazas del Estado piden algo de experiencia. Aquí están las que piden un año "
                 "o menos, o ninguna.",
        "filtro": lambda o: o["req"]["hasta_un_anio"],
    },
    {
        "slug": "secundaria-completa", "nombre": "Solo secundaria",
        "title": "Trabajos en el Estado con secundaria completa {anio}",
        "corto": "Trabajos con secundaria completa {anio}",
        "h1": "Convocatorias que piden solo secundaria completa {anio}",
        "intro": "Convocatorias públicas que piden como máximo secundaria completa, o que no piden un nivel de estudios.",
        "filtro": lambda o: o["req"]["solo_secundaria"],
    },
]


# Páginas informativas. lastmod: cambiarlo al editar el texto de la plantilla.
INFO = [
    {"slug": "acerca", "title": "Acerca de Chamba al Toque", "h1": "Acerca de Chamba al Toque", "indexable": True,
     "lastmod": "2026-10-23",
     "desc": "Qué es Chamba al Toque, quién lo hace, de dónde salen las convocatorias (Talento Perú, SERVIR) "
             "y cada cuánto se actualizan."},
    {"slug": "aviso-legal", "title": "Aviso legal | Chamba al Toque", "h1": "Aviso legal", "indexable": True,
     "lastmod": "2026-10-23",
     "desc": "Datos tomados de Talento Perú, sin cobros y sin pedir datos personales. Cómo corregir o retirar "
             "una convocatoria publicada en Chamba al Toque."},
    {"slug": "privacidad", "title": "Privacidad | Chamba al Toque", "h1": "Privacidad", "indexable": False,
     "lastmod": "2026-10-29",
     "desc": "Chamba al Toque no pide datos personales. Visitas contadas sin cookies; los anuncios de Google "
             "AdSense sí usan cookies y cómo desactivarlos."},
    {"slug": "contacto", "title": "Contacto | Chamba al Toque", "h1": "Contacto", "indexable": True,
     "lastmod": "2026-10-23",
     "desc": "Cómo reportar un error o una convocatoria sospechosa en Chamba al Toque. Respondemos en 48 horas."},
    {"slug": "como-postular-cas", "title": "Cómo postular a una convocatoria CAS paso a paso ({anio})",
     "h1": "Cómo postular a una convocatoria CAS, paso a paso", "indexable": True, "lastmod": "2026-10-29",
     "desc": "Guía para postular a un CAS en el Estado: dónde encontrar la convocatoria, cómo leer las bases, "
             "qué documentos preparar, las etapas de evaluación y las bonificaciones."},
    {"slug": "como-leer-las-bases", "title": "Cómo leer las bases de una convocatoria del Estado ({anio})",
     "h1": "Cómo leer las bases de una convocatoria del Estado", "indexable": True, "lastmod": "2026-10-27",
     "desc": "Qué mirar en las bases de una convocatoria CAS: el perfil del puesto, las condiciones, el "
             "cronograma, los puntajes, los anexos y las causales de descalificación."},
    {"slug": "errores-al-postular", "title": "10 errores al postular al Estado y cómo evitarlos ({anio})",
     "h1": "Errores comunes al postular al Estado (y cómo evitarlos)", "indexable": True, "lastmod": "2026-10-27",
     "desc": "Los errores que dejan fuera a más postulantes en las convocatorias del Estado: requisitos, "
             "plazos, anexos sin firmar, documentos ilegibles, bonificaciones y estafas."},
    {"slug": "como-postular-a-practicas", "title": "Cómo postular a prácticas en el Estado ({anio}): guía",
     "h1": "Cómo postular a prácticas en el Estado", "indexable": True, "lastmod": "2026-11-04",
     "desc": "Prácticas preprofesionales y profesionales en entidades públicas: quién puede postular, qué "
             "documentos preparar, cómo es la evaluación y qué beneficios da la ley (D. Leg. 1401)."},
    {"slug": "hoja-de-vida-documentada", "title": "Cómo armar tu hoja de vida documentada para el Estado ({anio})",
     "h1": "Cómo armar tu hoja de vida documentada para el Estado", "indexable": True, "lastmod": "2026-10-27",
     "desc": "Qué documentos juntar, cómo probar tu experiencia y en qué orden enviar tu hoja de vida "
             "documentada en una convocatoria CAS."},
]

# Entidades muy buscadas que publican con varios nombres en Talento Perú (sede, cortes,
# UGEL…) o casi solo en su propio portal. Cada una tiene una página fija aunque hoy no
# tenga ofertas en Talento Perú: lleva al portal oficial (enlaces comprobados el 26-10-2026).
HUBS = [
    {"slug": "convocatorias-essalud", "nombre": "EsSalud",
     "patron": r"ESSALUD|SEGURO SOCIAL DE SALUD",
     "relacionadas": r"HOSPITAL|RED DE SALUD|REDES INTEGRADAS DE SALUD|DIRESA|DIRECCI[OÓ]N REGIONAL DE SALUD",
     "relacionadas_txt": "convocatorias en hospitales y redes de salud del Minsa y los gobiernos regionales",
     "portal": "https://convocatorias.essalud.gob.pe/", "portal_txt": "Portal de convocatorias de EsSalud",
     "intro": "EsSalud contrata sobre todo por CAS para sus hospitales, policlínicos y redes asistenciales: "
              "médicos, enfermeras, técnicos de enfermería, tecnólogos y personal administrativo. Publica la "
              "mayoría de sus procesos en su propio portal de convocatorias, donde se crea una cuenta y se "
              "postula en línea solo durante los días de inscripción del cronograma."},
    {"slug": "convocatorias-pnp", "nombre": "la PNP",
     "patron": r"POLIC[IÍ]A NACIONAL|\bPNP\b",
     "portal": "https://www.gob.pe/institucion/pnp/colecciones/49316-convocatorias-de-contrataciones-"
               "administrativas-de-servicio-del-estado-cas-de-la-policia-nacional-del-peru",
     "portal_txt": "Convocatorias CAS de la PNP en gob.pe",
     "intro": "La Policía Nacional del Perú contrata personal civil por CAS: administrativos, analistas, "
              "técnicos, choferes, cocineros y otros puestos de apoyo. Publica esas convocatorias en su página "
              "de gob.pe y, según sus bases, la hoja de vida se suele enviar por correo electrónico.",
     "nota": "Esta página es sobre trabajos civiles en la PNP. La admisión a las escuelas de oficiales y "
             "suboficiales es otro proceso, que no se publica en Talento Perú."},
    {"slug": "convocatorias-reniec", "nombre": "RENIEC",
     "patron": r"RENIEC|REGISTRO NACIONAL DE IDENTIFICACI",
     "portal": "https://www.reniec.gob.pe/", "portal_txt": "Web oficial de RENIEC",
     "intro": "RENIEC convoca varias veces al año, sobre todo registradores y asistentes registrales para sus "
              "agencias en todo el país. El canal y la fecha de inscripción cambian en cada proceso (a veces "
              "la inscripción dura un solo día), así que conviene leer las bases apenas salen."},
    {"slug": "convocatorias-minedu", "nombre": "Minedu y las UGEL", "corto": "Minedu y UGEL",
     "patron": r"MINISTERIO DE EDUCACI|\bUGEL\b|GESTI[OÓ]N EDUCATIVA|(DIRECCI[OÓ]N|GERENCIA|DIREC\.) REGIONAL DE EDUCACI",
     "portal": "https://www.gob.pe/minedu", "portal_txt": "Web oficial del Minedu",
     "intro": "Aquí se juntan las convocatorias del Ministerio de Educación, las direcciones y gerencias "
              "regionales de educación y las UGEL. Cada UGEL convoca por su cuenta: especialistas, "
              "administrativos, choferes, vigilantes y personal de apoyo para colegios. La contratación docente "
              "y de auxiliares de educación sigue sus propias normas y cronogramas."},
    {"slug": "convocatorias-poder-judicial", "nombre": "el Poder Judicial",
     "patron": r"PODER JUDICIAL|CORTE SUPERIOR DE JUSTICIA",
     "portal": "https://aplicativo.pj.gob.pe/psep/wfrmConvocatoriasV.aspx?TCon=C",
     "portal_txt": "Convocatorias CAS del Poder Judicial",
     "intro": "El Poder Judicial y sus cortes superiores de justicia convocan con mucha frecuencia: "
              "asistentes y secretarios judiciales, auxiliares, notificadores y personal administrativo. Muchas "
              "plazas piden ser abogado o estudiante de Derecho, pero también hay puestos técnicos y de apoyo. "
              "La postulación se hace en línea en su sistema de convocatorias."},
    {"slug": "convocatorias-sunat", "nombre": "la SUNAT",
     "patron": r"\bSUNAT\b|SUPERINTENDENCIA NACIONAL DE ADUANAS",
     "portal": "https://unete.sunat.gob.pe/es", "portal_txt": "Únete a SUNAT (portal oficial de convocatorias)",
     "intro": "La SUNAT publica sus convocatorias CAS en su portal Únete a SUNAT, con las bases, el cronograma "
              "y los resultados de cada etapa. Cada proceso tiene su propio cronograma: la inscripción se hace "
              "en ese portal y solo en las fechas indicadas."},
]


# ---------------------------------------------------------------- formato

def fecha_larga(iso: str | None) -> str:
    if not iso:
        return ""
    d = date.fromisoformat(iso)
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def fecha_corta(iso: str | None) -> str:
    if not iso:
        return ""
    d = date.fromisoformat(iso)
    return f"{d.day} de {MESES[d.month - 1]}"


def soles(n: float | None) -> str:
    if not n:
        return ""
    return f"S/ {n:,.0f}" if float(n).is_integer() else f"S/ {n:,.2f}"


def miles(n: int) -> str:
    return f"{n:,}"


def plural(n: int, uno: str, varios: str) -> str:
    return f"{miles(n)} {uno if n == 1 else varios}"


def cortar(texto: str, maximo: int) -> str:
    texto = re.sub(r"\s+", " ", texto).strip()
    if len(texto) <= maximo:
        return texto
    corte = texto[:maximo].rsplit(" ", 1)[0].rstrip(",;:")
    return corte if corte.endswith(".") else corte + "…"


def armar(frases: list[str], maximo: int = 155) -> str:
    """Junta frases completas en orden de prioridad mientras quepan; nunca
    corta una frase a la mitad (salvo la primera, si sola no cabe)."""
    frases = [f for f in frases if f]
    if not frases:
        return ""
    out = [frases[0] if len(frases[0]) <= maximo else cortar(frases[0], maximo)]
    for f in frases[1:]:
        if len(" ".join(out + [f])) <= maximo:
            out.append(f)
    return " ".join(out)


def lista_cargos(cargos: list[str], maximo: int = 70) -> str:
    """'chofer, secretaria y otros' con cargos completos hasta 3."""
    unicos = list(dict.fromkeys(cargos))
    tomados = []
    for c in unicos[:3]:
        if len(", ".join(tomados + [c])) > maximo:
            break
        tomados.append(c)
    if not tomados:
        return ""
    if len(tomados) < len(unicos):
        return ", ".join(tomados) + " y otros"
    return tomados[0] if len(tomados) == 1 else ", ".join(tomados[:-1]) + " y " + tomados[-1]


def cierre_texto(dias: int, fin: str) -> str:
    if dias < 0:
        return f"Cerró el {fecha_corta(fin)}"
    if dias == 0:
        return "Cierra hoy"
    if dias == 1:
        return "Cierra mañana"
    if dias <= 7:
        return f"Cierra en {dias} días"
    return f"Cierra el {fecha_corta(fin)}"


def num_convocatoria(conv: str) -> str:
    m = re.findall(r"\d+", conv or "")
    return m[-1] if m else ""


def con_articulo(entidad: str) -> str:
    """'Municipalidad Distrital de X' -> 'la Municipalidad Distrital de X'."""
    w = entidad.split(" ")[0].lower() if entidad else ""
    femeninas = {"municipalidad", "universidad", "dirección", "superintendencia", "unidad",
                 "autoridad", "oficina", "red", "contraloría", "defensoría", "procuraduría",
                 "beneficencia", "sociedad", "empresa", "corte", "fiscalía", "presidencia",
                 "agencia", "escuela", "comisión", "junta", "gerencia", "zona", "intendencia"}
    masculinos = {"gobierno", "ministerio", "hospital", "instituto", "seguro", "servicio",
                  "programa", "poder", "banco", "fondo", "organismo", "centro", "consejo",
                  "proyecto", "tribunal", "jurado", "registro", "archivo", "despacho"}
    if w in femeninas:
        return "la " + entidad
    if w in masculinos:
        return "el " + entidad
    return entidad


def de_articulo(entidad: str) -> str:
    """'de la Municipalidad...', 'del Ministerio...' (nunca 'de el')."""
    con = con_articulo(entidad)
    return "del " + con[3:] if con.startswith("el ") else "de " + con


def articulos(entidad: str) -> dict:
    """Formas con artículo para el perfil: 'el Poder Judicial', 'El Poder Judicial', 'al Poder Judicial'."""
    con = con_articulo(entidad)
    return {"ent_art": con, "ent_Art": con[:1].upper() + con[1:],
            "ent_a": "al " + con[3:] if con.startswith("el ") else "a " + con}


def destacadas(ofertas: list[dict], n: int, por_entidad: int = 1, por_dep: int | None = None) -> list[dict]:
    """Las n ofertas más atractivas para difundir, sin repetir entidad (ni saturar un
    departamento): buen sueldo y pocos requisitos, que es lo que más se comparte."""
    def puntaje(o):
        req = o["req"]
        return (min(o.get("sueldo") or 0, 4500) + 3000 * req["sin_experiencia"]
                + 1500 * req["solo_secundaria"] + 1000 * req["hasta_un_anio"])
    out, ent, dep = [], Counter(), Counter()
    for o in sorted(ofertas, key=puntaje, reverse=True):
        if ent[o["entidad_slug"]] >= por_entidad or (por_dep and dep[o["dep_slug"]] >= por_dep):
            continue
        ent[o["entidad_slug"]] += 1
        dep[o["dep_slug"]] += 1
        out.append(o)
        if len(out) >= n:
            break
    return out


# ---------------------------------------------------------------- estado

def cargar_json(path: Path, defecto):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return defecto


def hash_contenido(o: dict) -> str:
    campos = ("cargo", "entidad", "ubicacion", "convocatoria", "vacantes", "sueldo", "inicio", "fin",
              "experiencia", "formacion", "especializacion", "conocimientos", "competencias", "url_bases")
    raw = json.dumps([o.get(k) for k in campos], ensure_ascii=False)
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


# ---------------------------------------------------------------- modelo

DATOS_CORTOS = ("convocatoria", "departamento", "provincia", "ubicacion", "modo", "condicion", "regimen")


def sin_relleno(o: dict) -> dict:
    """Copia del registro sin los datos cortos que la entidad llenó por llenar ("HHH", "-", "xxx"):
    así no aparecen páginas como /departamento/hhh/ ni "Convocatoria HHH". Los textos largos
    (conocimientos, actividades…) se filtran donde se muestran, para avisar qué falta."""
    o = dict(o)
    for k in DATOS_CORTOS:
        if isinstance(o.get(k), str) and T.relleno(o[k]):
            o[k] = None
    return o


class Sitio:
    def __init__(self, data: dict, state: dict, base_url: str, hoy: date, ahora: datetime):
        self.base_url = base_url.rstrip("/")
        self.base_path = urlparse(self.base_url).path.rstrip("/")
        self.hoy = hoy
        self.ahora = ahora
        self.anio = hoy.year
        self.state = state
        self.state.setdefault("ofertas", {})
        self.state.setdefault("entidades", {})
        self.state.setdefault("entidad_slugs", {})
        self.state.setdefault("listados", {})
        self.generado = data.get("generatedAt") or ahora.isoformat(timespec="seconds")
        self.fuente = data.get("source", {})
        self.errores: list[str] = []
        self.telegram: dict | None = None  # mensaje para el canal, si hay ofertas por anunciar
        self.paginas: list[dict] = []  # para sitemaps: {path, lastmod, indexable}
        self.catalogo = C.Catalogo.cargar(HERE / "cursos.json", hoy)
        self.catalogo_actualizado = cargar_json(HERE / "cursos.json", {}).get("actualizado", "")[:10] or None

        crudas = {}
        self.descartadas = 0
        for o in data.get("offers", []):
            if not o.get("id") or o["id"] in crudas:  # sin detalle aún: se publica en la próxima
                continue
            # Registros rotos en la fuente (cargo "1", sin letras): no se publican.
            if not re.search(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{3,}", T.limpiar_cargo(o.get("cargo", ""))):
                self.descartadas += 1
                continue
            o = sin_relleno(o)
            if o.get("sueldo") is not None and not SUELDO_MINIMO_CREIBLE <= o["sueldo"] <= SUELDO_MAXIMO_CREIBLE:
                o["sueldo"] = None  # "S/ 1": dato mal cargado, se muestra como no indicado
            if (o.get("vacantes") or 0) > VACANTES_MAXIMO_CREIBLE:
                o["vacantes"] = None
            crudas[o["id"]] = o
        self.sin_detalle = sum(1 for o in data.get("offers", []) if not o.get("id"))

        hoy_iso = hoy.isoformat()
        self.vigentes = []
        for id_, o in crudas.items():
            if o.get("fin") and o["fin"] < hoy_iso:
                continue
            self.vigentes.append(self.preparar(o))
        ids_vigentes = {o["id"] for o in self.vigentes}

        # Ofertas cerradas: vencidas o retiradas de SERVIR. Se conservan 30 días.
        self.cerradas = []
        for id_, st in list(self.state["ofertas"].items()):
            if id_ in ids_vigentes:
                st.pop("closed_at", None)
                continue
            st.setdefault("closed_at", hoy_iso)
            if (hoy - date.fromisoformat(st["closed_at"])).days > DIAS_CERRADA:
                del self.state["ofertas"][id_]
                continue
            if st.get("snapshot"):
                o = self.preparar(st["snapshot"], cerrada=True)
                o["cerrada_el"] = min(st["closed_at"], st["snapshot"].get("fin") or st["closed_at"])
                self.cerradas.append(o)

        orden = lambda o: (o.get("inicio") or "", int(o["id"]) if str(o["id"]).isdigit() else 0)  # noqa: E731
        self.vigentes.sort(key=orden, reverse=True)

        # Duplicados de cargo dentro de una entidad: se distinguen con el N° corto.
        grupos = defaultdict(list)
        for o in self.vigentes:
            grupos[(o["entidad_txt"], o["cargo_txt"])].append(o)
        for lista in grupos.values():
            convs = Counter(x["conv_corto"] for x in lista)
            for o in lista:
                if len(lista) == 1:
                    o["sufijo"] = ""
                elif o["conv_corto"] and convs[o["conv_corto"]] == 1:
                    o["sufijo"] = f" ({'CAS' if o.get('regimen') == 'CAS' else 'N.°'} {o['conv_corto']})"
                else:  # mismo N.° de convocatoria: se distingue por el N.° de SERVIR
                    o["sufijo"] = f" (N.° {o['id']})"

        self.por_dep = defaultdict(list)
        self.por_entidad = defaultdict(list)
        for o in self.vigentes:
            self.por_dep[o["dep_slug"]].append(o)
            self.por_entidad[o["entidad_slug"]].append(o)

        # Entidades indexables con histéresis: entran con 3+, salen solo al quedar en 0.
        self.entidad_indexable = {}
        for slug_, lista in self.por_entidad.items():
            st = self.state["entidades"].setdefault(slug_, {})
            idx = len(lista) >= UMBRAL_ENTIDAD or (st.get("indexable") and len(lista) > 0)
            st["indexable"] = bool(idx)
            self.entidad_indexable[slug_] = bool(idx)
            dep = Counter((o["dep_txt"], o["dep_slug"]) for o in lista).most_common(1)[0][0]
            st.update(nombre=lista[0]["entidad_txt"], dep_txt=dep[0], dep_slug=dep[1])
            st.pop("vacia_desde", None)
        # Entidades que se quedaron sin ofertas: su página sigue DIAS_ENTIDAD_VACIA días (noindex) para que
        # quien llega desde Google vea las vigentes de su departamento en vez de un 404. Las cerradas
        # recuperan las que se borraron antes de guardar nombre y departamento.
        for o in self.cerradas:
            if o["entidad_slug"] not in self.por_entidad:
                st = self.state["entidades"].setdefault(o["entidad_slug"], {})
                st.setdefault("nombre", o["entidad_txt"])
                st.setdefault("dep_txt", o["dep_txt"])
                st.setdefault("dep_slug", o["dep_slug"])
        self.entidades_vacias = {}
        for slug_, st in list(self.state["entidades"].items()):
            if slug_ in self.por_entidad:
                continue
            st["indexable"] = False
            st.setdefault("vacia_desde", hoy_iso)
            if not st.get("nombre") or (hoy - date.fromisoformat(st["vacia_desde"])).days > DIAS_ENTIDAD_VACIA:
                del self.state["entidades"][slug_]
                continue
            self.entidades_vacias[slug_] = st

        # Perfil de cada entidad con lo que publicó en las últimas semanas (vigentes + cerradas):
        # cuánto paga, qué cargos, qué piden. Es contenido propio que no está en ninguna ficha.
        self.cerradas_por_entidad = defaultdict(list)
        for o in self.cerradas:
            self.cerradas_por_entidad[o["entidad_slug"]].append(o)
        self.perfiles = {}
        for slug_ in set(self.por_entidad) | set(self.entidades_vacias):
            perfil = self.perfil_entidad(self.por_entidad.get(slug_, []) + self.cerradas_por_entidad.get(slug_, []))
            if perfil:
                self.perfiles[slug_] = perfil

        self.temas = []
        for t in TEMAS:
            lista = [o for o in self.vigentes if t["filtro"](o)]
            self.temas.append({**t, "ofertas": lista, "indexable": len(lista) >= UMBRAL_TEMA,
                               "path": f"/{t['slug']}/"})

        # Por carrera: solo las que tienen ofertas suficientes se indexan
        self.carreras = []
        for c in T.CARRERAS:
            lista = [o for o in self.vigentes if c["slug"] in o["carreras"]]
            if lista:
                self.carreras.append({**{k: v for k, v in c.items() if not k.startswith("re")}, "ofertas": lista,
                                      "indexable": len(lista) >= UMBRAL_TEMA, "path": f"/carrera/{c['slug']}/"})
        self.carreras.sort(key=lambda c: -len(c["ofertas"]))
        con_pagina = {c["slug"] for c in self.carreras}
        for perfil in self.perfiles.values():  # el perfil enlaza solo las carreras que hoy tienen página
            for c in perfil["carreras"]:
                c["enlace"] = c["slug"] in con_pagina

        self.hubs = []
        for h in HUBS:
            lista = [o for o in self.vigentes if re.search(h["patron"], o["entidad"].upper())]
            rel = destacadas([o for o in self.vigentes if h.get("relacionadas")
                              and re.search(h["relacionadas"], o["entidad"].upper())], 12) if not lista else []
            de = "del " + h["nombre"][3:] if h["nombre"].startswith("el ") else "de " + h["nombre"]
            corto = h.get("corto") or h["nombre"].removeprefix("la ").removeprefix("el ")
            self.hubs.append({**h, "de": de, "corto": corto, "ofertas": lista, "relacionadas_lista": rel, "path": f"/{h['slug']}/"})
        self.hub_de_entidad = {o["entidad_slug"]: h for h in self.hubs for o in h["ofertas"]}

        # Canal de Telegram: ofertas vistas desde ayer que aún no se anunciaron
        # (herramientas/telegram.py las marca en state["anunciadas"] al publicarlas).
        ids = {o["id"] for o in self.vigentes}
        self.state["anunciadas"] = [i for i in self.state.get("anunciadas", []) if i in ids]
        ya = set(self.state["anunciadas"])
        ayer = (hoy - timedelta(days=1)).isoformat()
        self.por_anunciar = [o for o in self.vigentes if o["id"] not in ya
                             and self.state["ofertas"][o["id"]]["first_seen"] >= ayer]

        # Prácticas (modalidades formativas): sin N.° de SERVIR, su id es la clave de la lista.
        self.state.setdefault("practicas", {})
        firmas, crudas_p = set(), []
        for p in data.get("practicas", []):
            # SERVIR repite filas idénticas (mismo aviso, otra vacante): una sola página.
            firma = json.dumps([p.get(k) for k in ("entidad", "cargo", "convocatoria", "carreras", "fin",
                                                    "subvencion", "url_bases")], ensure_ascii=False)
            if firma in firmas:
                continue
            firmas.add(firma)
            crudas_p.append(sin_relleno(p))
        self.practicas = [self.preparar_practica(p) for p in crudas_p
                          if p.get("id") and (not p.get("fin") or p["fin"] >= hoy_iso)
                          and re.search(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{3,}", p.get("cargo", ""))]
        self.practicas.sort(key=lambda p: (p.get("inicio") or "", p["id"]), reverse=True)
        # Mismo cargo en la misma entidad: se distingue por carrera o por N.° de convocatoria.
        grupos_p = defaultdict(list)
        for p in self.practicas:
            grupos_p[(p["entidad_txt"], p["cargo_txt"])].append(p)
        for lista in grupos_p.values():
            primeras = Counter(p["carreras_txt"][0] if p["carreras_txt"] else "" for p in lista)
            for p in lista:
                c = p["carreras_txt"][0] if p["carreras_txt"] else ""
                if len(lista) == 1:
                    p["titulo_txt"] = p["cargo_txt"]
                elif c and primeras[c] == 1:
                    p["titulo_txt"] = f"{p['cargo_txt']} de {c}"
                else:  # el cargo completo dice la oficina: "…para la Oficina Registral de Satipo"
                    p["titulo_txt"] = cortar(p["cargo_completo"], 110)
            vistos = Counter()
            for p in lista:  # copias que aún coinciden: (2), (3)…
                vistos[p["titulo_txt"]] += 1
                if vistos[p["titulo_txt"]] > 1:
                    p["titulo_txt"] += f" ({vistos[p['titulo_txt']]})"
        # Prácticas cerradas: como las ofertas, se conservan DIAS_CERRADA días (noindex) en vez de dar 404.
        vigentes_p = {p["id"] for p in self.practicas}
        self.practicas_cerradas = []
        for id_, st in list(self.state["practicas"].items()):
            if id_ in vigentes_p:
                st.pop("closed_at", None)
                continue
            st.setdefault("closed_at", hoy_iso)
            if (hoy - date.fromisoformat(st["closed_at"])).days > DIAS_CERRADA or not st.get("snapshot"):
                del self.state["practicas"][id_]
                continue
            p = self.preparar_practica(st["snapshot"])
            p["titulo_txt"], p["cerrada"] = p["cargo_txt"], True
            p["cerrada_el"] = min(st["closed_at"], st["snapshot"].get("fin") or st["closed_at"])
            self.practicas_cerradas.append(p)

    # -- URLs
    def url(self, path: str) -> str:
        return self.base_path + path

    def abs(self, path: str) -> str:
        return self.base_url + path

    def entidad_slug(self, nombre_upper: str, nombre_txt: str) -> str:
        slugs = self.state["entidad_slugs"]
        if nombre_upper in slugs:
            return slugs[nombre_upper]
        base = T.slug(nombre_txt, 90)
        usados = set(slugs.values())
        s, n = base, 2
        while s in usados:
            s, n = f"{base}-{n}", n + 1
        slugs[nombre_upper] = s
        return s

    def preparar(self, o: dict, cerrada: bool = False) -> dict:
        p = dict(o)
        # El título usa una versión corta y limpia del cargo; el texto completo
        # se muestra en la página ("Puesto según la convocatoria").
        cargo = T.nombre_propio(T.limpiar_cargo(o["cargo"]))
        p["cargo_completo"] = cargo
        p["cargo_txt"] = T.cargo_titulo(cargo)
        p["entidad_txt"] = T.nombre_propio(T.normalizar_entidad(o["entidad"]))
        dep = (o.get("departamento") or "").upper().strip()
        p["dep_txt"] = DEPARTAMENTOS.get(dep, T.nombre_propio(dep) or "Perú")
        p["dep_slug"] = T.slug(p["dep_txt"])
        p["localidad_txt"] = T.nombre_propio(o.get("provincia") or "")
        if p["localidad_txt"].upper() == p["dep_txt"].upper():
            p["lugar_txt"] = p["dep_txt"]
        else:
            p["lugar_txt"] = ", ".join(x for x in (p["localidad_txt"], p["dep_txt"]) if x)
        p["entidad_slug"] = self.entidad_slug(o["entidad"].upper(), p["entidad_txt"])
        p["req"] = T.requisitos(o)
        p["carreras"] = T.carreras(o.get("formacion"), o.get("cargo"))
        p["sigla"] = T.sigla(o["entidad"])
        p["especializacion_txt"] = "" if T._no_aplica(o.get("especializacion")) else T.oracion(o["especializacion"])
        p["conocimientos_txt"] = "" if T._no_aplica(o.get("conocimientos")) else T.oracion(o["conocimientos"])
        p["competencias_txt"] = "" if T._no_aplica(o.get("competencias")) else T.oracion(o["competencias"])
        p["cursos"] = self.catalogo.para_oferta(o)
        p["experiencia_original"] = "" if T._no_aplica(o.get("experiencia")) else T.oracion(o["experiencia"]).strip(' "-')
        p["formacion_original"] = "" if T._no_aplica(o.get("formacion")) else T.oracion(o["formacion"]).strip(' "-')
        p["sueldo_txt"] = soles(o.get("sueldo"))
        p["fin_txt"] = fecha_larga(o.get("fin"))
        p["inicio_txt"] = fecha_larga(o.get("inicio"))
        dias = (date.fromisoformat(o["fin"]) - self.hoy).days if o.get("fin") else None
        p["dias"] = dias
        p["cierre_txt"] = cierre_texto(dias, o["fin"]) if dias is not None else ""
        p["urgente"] = dias is not None and 0 <= dias <= 3
        reg = REGIMENES.get(o.get("regimen") or "")
        p["regimen_txt"] = reg[0] if reg else (o.get("convocatoria") or "")
        p["regimen_corto"] = o.get("regimen") or ""
        p["conv_corto"] = num_convocatoria(o.get("convocatoria"))
        conv = (o.get("convocatoria") or "").upper()
        detalles = [x for x in (o.get("regimen") if reg else "",
                                "plazo indeterminado" if "INDETERMINADO" in conv else
                                "plazo determinado" if "DETERMINADO" in conv else "") if x]
        p["conv_txt"] = (f"N.° {p['conv_corto']}" + (f" ({', '.join(detalles)})" if detalles else "")
                         if reg and p["conv_corto"] else (o.get("convocatoria") or ""))
        p["vacantes"] = o.get("vacantes") or 1
        # Una línea con lo esencial, arriba de la ficha: la leen personas apuradas y los asistentes de IA
        p["resumen"] = " ".join(x for x in (
            f"{p['cargo_txt']} en {p['entidad_txt']} ({p['lugar_txt']})"
            + (f", {plural(p['vacantes'], 'vacante', 'vacantes')}" if p["vacantes"] > 1 else "")
            + (f", con sueldo de {p['sueldo_txt']} al mes." if p["sueldo_txt"] else "."),
            p["req"]["frase"],
            f"Postula hasta el {p['fin_txt']}." if p["fin_txt"] else "") if x)

        st = self.state["ofertas"].get(o["id"])
        if not cerrada:
            h = hash_contenido(o)
            hoy = self.hoy.isoformat()
            if not st:
                st = {"slug": T.slug_oferta(p["cargo_txt"], p["entidad_txt"], o["id"]),
                      "first_seen": hoy, "lastmod": hoy, "hash": h}
                self.state["ofertas"][o["id"]] = st
            elif st.get("hash") != h:
                st["hash"], st["lastmod"] = h, hoy
            st["last_seen"] = hoy
            st["snapshot"] = {k: v for k, v in o.items() if not k.startswith("_")}
        p["slug"] = st["slug"] if st else T.slug_oferta(p["cargo_txt"], p["entidad_txt"], o["id"])
        p["lastmod"] = (st or {}).get("lastmod", self.hoy.isoformat())
        p["path"] = f"/oferta/{p['slug']}/"
        p["cerrada"] = cerrada
        p["fuente_url"] = FUENTE_URL
        return p

    def preparar_practica(self, o: dict) -> dict:
        p = dict(o)
        # "CONTAR CON UN(A) PRACTICANTE PROFESIONAL…" -> "Practicante profesional…"
        cargo = re.sub(r"^(CONTAR CON|CONTRATAR(?: A)?|CONTRATACI[OÓ]N DE|REQUERIMIENTO DE)\s+(UN\s*\(A\)|UNA|UN|\(01\)|01)?\s*",
                       "", T.limpiar_cargo(o["cargo"]).strip(" ]})-.:;"), flags=re.I)
        p["cargo_completo"] = T.nombre_propio(cargo or o["cargo"]).rstrip(" .")
        p["cargo_txt"] = re.sub(r"\s+(y|e|o|de|del|la|el|en|para|con|a)$", "", T.cargo_titulo(p["cargo_completo"]),
                                flags=re.I)
        if o.get("subvencion") is not None and o["subvencion"] < SUELDO_MINIMO_CREIBLE:
            p["subvencion"] = None  # "S/ 1": dato mal cargado en la fuente
        p["entidad_txt"] = T.nombre_propio(T.normalizar_entidad(o["entidad"]))
        dep = (o.get("departamento") or "").upper().strip()
        p["dep_txt"] = DEPARTAMENTOS.get(dep, T.nombre_propio(dep) or "Perú")
        prov = p["localidad_txt"] = T.nombre_propio(o.get("provincia") or "")
        p["lugar_txt"] = p["dep_txt"] if prov.upper() == p["dep_txt"].upper() or not prov else f"{prov}, {p['dep_txt']}"
        modalidad = (o.get("modalidad") or "").lower()
        p["modalidad_txt"] = ("Prácticas preprofesionales" if "pre" in modalidad else
                              "Prácticas profesionales" if "profesional" in modalidad else "Prácticas")
        # "HHH", "SSSS", "xxx": la entidad llenó el campo por llenar. No se muestra, pero se avisa que falta el dato.
        def solo_relleno(v) -> bool:
            partes = [v] if isinstance(v, str) else list(v or [])
            return any((x or "").strip() for x in partes) and all(T.relleno(x) or not (x or "").strip() for x in partes)
        p["sin_detalle"] = [nombre for k, nombre in (("carreras", "las carreras"), ("conocimientos", "los conocimientos"),
                                                     ("actividades", "las actividades"), ("formacion", "la formación"))
                            if solo_relleno(o.get(k))]
        d = p["sin_detalle"]
        p["sin_detalle_txt"] = (", ".join(d[:-1]) + " ni " + d[-1]) if len(d) > 1 else "".join(d)
        for k in ("formacion", "condicion"):
            if T.relleno(o.get(k)):
                p[k] = ""
        p["carreras_txt"] = [T.nombre_propio(c) for c in o.get("carreras") or [] if not T.relleno(c)]
        # Mismas carreras que las ofertas (/carrera/…): "CARRERA TÉCNICA DE ADMINISTRACIÓN" -> administracion
        p["carrera_slugs"] = T.carreras(" | ".join(c for c in o.get("carreras") or [] if not T.relleno(c)),
                                        p["cargo_completo"])
        p["dep_slug"] = T.slug(p["dep_txt"])
        p["conocimientos_txt"] = [T.oracion(x.strip(" .")) for c in o.get("conocimientos") or []
                                  for x in re.split(r"(?:^|\s)¿\s*", c) if x.strip(" .") and not T.relleno(x)]
        # "¿ apoyar en… ¿ otros…": viñetas mal codificadas en la fuente
        actividades = re.sub(r"\s*¿\s*", " ", o.get("actividades") or "").strip()
        p["actividades_txt"] = T.oracion(actividades) if actividades and not T.relleno(actividades) else ""
        p["sueldo_txt"] = soles(p.get("subvencion"))
        p["fin_txt"] = fecha_larga(o.get("fin"))
        p["inicio_txt"] = fecha_larga(o.get("inicio"))
        dias = (date.fromisoformat(o["fin"]) - self.hoy).days if o.get("fin") else None
        p["dias"] = dias
        p["cierre_txt"] = cierre_texto(dias, o["fin"]) if dias is not None else ""
        p["urgente"] = dias is not None and 0 <= dias <= 3
        p["vacantes"] = o.get("vacantes") or 1
        # Frase para la tarjeta: para quién es.
        condicion = (o.get("condicion") or "").lower()
        quien = ("Para egresados" if condicion.startswith("egresad") else
                 "Para estudiantes" if condicion.startswith("estudiant") else "")
        carreras = p["carreras_txt"]
        if carreras:
            de = carreras[0] if len(carreras) == 1 else (
                f"{carreras[0]} y {carreras[1]}" if len(carreras) == 2 else
                f"{carreras[0]}, {carreras[1]} y {plural(len(carreras) - 2, 'carrera más', 'carreras más')}")
            frase = f"{quien or 'Para'} de {de}."
        else:
            frase = f"{quien}." if quien else ""
        p["req"] = {"frase": frase}

        st = self.state["practicas"].get(o["id"])
        h = hashlib.sha1(json.dumps([o.get(k) for k in sorted(o) if k != "visto"], ensure_ascii=False,
                                    default=str).encode()).hexdigest()[:16]
        hoy = self.hoy.isoformat()
        if not st:
            # sufijo del hash del id completo: "abc123…-2" no choca con "abc123…"
            st = {"slug": T.slug_oferta(p["cargo_txt"], p["entidad_txt"],
                                        hashlib.sha1(o["id"].encode()).hexdigest()[:6]),
                  "first_seen": hoy, "lastmod": hoy, "hash": h}
            self.state["practicas"][o["id"]] = st
        elif st.get("hash") != h:
            st["hash"], st["lastmod"] = h, hoy
        st["snapshot"] = o  # para seguir mostrando la página (cerrada) cuando salga de SERVIR
        p["slug"], p["lastmod"] = st["slug"], st["lastmod"]
        p["path"] = f"/practica/{p['slug']}/"
        return p

    def jobposting_practica(self, p: dict) -> dict | None:
        if not p.get("inicio") or not p["cargo_txt"] or not p["entidad_txt"]:
            self.errores.append(f"JobPosting omitido en práctica {p['id']}: faltan datos")
            return None
        desc = [f"<p>{con_articulo(p['entidad_txt'])[:1].upper() + con_articulo(p['entidad_txt'])[1:]} convoca "
                f"{plural(p['vacantes'], 'vacante', 'vacantes')} de {p['modalidad_txt'].lower()}: "
                f"<strong>{p['cargo_txt']}</strong>.</p><ul>"]
        desc.append(f"<li>Lugar: {p['lugar_txt']}, Perú.</li>")
        if p["sueldo_txt"]:
            desc.append(f"<li>Subvención económica mensual: {p['sueldo_txt']}.</li>")
        if p["carreras_txt"]:
            desc.append(f"<li>Carreras: {', '.join(p['carreras_txt'])}.</li>")
        if p["actividades_txt"]:
            desc.append(f"<li>Actividades: {p['actividades_txt'].rstrip('.')}.</li>")
        desc.append("</ul><p>Las bases y la postulación están en la web de la entidad. Aviso registrado en "
                    "Talento Perú (SERVIR).</p>")
        jp = {
            "@context": "https://schema.org", "@type": "JobPosting",
            "title": p["cargo_txt"], "description": "".join(desc), "datePosted": p["inicio"],
            "employmentType": "INTERN",
            "hiringOrganization": {"@type": "Organization", "name": p["entidad_txt"]},
            "jobLocation": {"@type": "Place", "address": {"@type": "PostalAddress",
                                                          "addressRegion": p["dep_txt"], "addressCountry": "PE"}},
            "directApply": False, "totalJobOpenings": p["vacantes"], "url": self.abs(p["path"]),
        }
        if p["localidad_txt"]:
            jp["jobLocation"]["address"]["addressLocality"] = p["localidad_txt"]
        if p.get("fin") and p["fin"] >= p["inicio"]:
            jp["validThrough"] = f"{p['fin']}T23:59:59-05:00"
        if p.get("subvencion"):
            jp["baseSalary"] = {"@type": "MonetaryAmount", "currency": "PEN", "value": {
                "@type": "QuantitativeValue", "value": p["subvencion"], "unitText": "MONTH"}}
        return jp

    # -- textos generados con datos
    def resumen_listado(self, ofertas: list[dict], lugar: str | None) -> dict:
        sueldos = [o["sueldo"] for o in ofertas if o.get("sueldo")]
        sin_exp = sum(1 for o in ofertas if o["req"]["sin_experiencia"])
        secu = sum(1 for o in ofertas if o["req"]["solo_secundaria"])
        top = Counter(o["entidad_slug"] for o in ofertas).most_common(3)
        nombres = {o["entidad_slug"]: o["entidad_txt"] for o in ofertas}
        top_ent = [{"nombre": nombres[s], "slug": s, "n": n,
                    "indexable": self.entidad_indexable.get(s, False)} for s, n in top]
        return {
            "n": len(ofertas),
            "plazas": sum(o["vacantes"] for o in ofertas),
            "min_n": min(sueldos) if sueldos else None,
            "max_n": max(sueldos) if sueldos else None,
            "min": soles(min(sueldos)) if sueldos else "",
            "max": soles(max(sueldos)) if sueldos else "",
            "n_sueldo": len(sueldos),
            # Mediana redondeada: el "sueldo típico" que cita quien pregunta "¿cuánto paga el Estado a un…?"
            "mediana": soles(round(median(sueldos))) if len(sueldos) >= UMBRAL_SUELDO else "",
            "sin_exp": sin_exp,
            "secundaria": secu,
            "top": top_ent,
            "lugar": lugar,
        }

    def perfil_entidad(self, todas: list[dict]) -> dict | None:
        """Cómo convoca una entidad, con sus convocatorias vigentes y las cerradas que aún guarda el estado."""
        if len(todas) < UMBRAL_PERFIL:
            return None
        n = len(todas)
        pct = lambda k: round(100 * k / n)  # noqa: E731
        vistos = [self.state["ofertas"].get(o["id"], {}).get("first_seen") for o in todas]
        desde = min((v for v in vistos if v), default=None)
        sueldos = [o["sueldo"] for o in todas if o.get("sueldo")]

        por_cargo = defaultdict(list)
        for o in todas:
            por_cargo[o["cargo_txt"]].append(o)
        cargos = []
        for cargo, lista in sorted(por_cargo.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:8]:
            su = [o["sueldo"] for o in lista if o.get("sueldo")]
            cargos.append({"cargo": cargo, "n": len(lista), "plazas": sum(o["vacantes"] for o in lista),
                           "sueldo": soles(round(median(su))) if su else ""})

        nombres_carrera = {c["slug"]: c["nombre"] for c in T.CARRERAS}
        carreras = Counter(c for o in todas for c in o.get("carreras") or [])
        formacion = Counter(o["req"]["formacion"] for o in todas if o["req"].get("formacion"))
        regimen = Counter(REGIMENES[o["regimen_corto"]][0] if o["regimen_corto"] in REGIMENES else "Otros regímenes"
                          for o in todas)
        lugares = Counter(o["lugar_txt"] for o in todas if o.get("lugar_txt"))
        webs = Counter(urlparse(o["url_bases"]).netloc for o in todas
                       if (o.get("url_bases") or "").startswith("http") and urlparse(o["url_bases"]).netloc)
        sin_exp = sum(1 for o in todas if o["req"]["sin_experiencia"])
        poca = sum(1 for o in todas if o["req"].get("hasta_un_anio"))
        secundaria = sum(1 for o in todas if o["req"]["solo_secundaria"])
        return {
            "n": n,
            "plazas": sum(o["vacantes"] for o in todas),
            "desde_txt": fecha_larga(desde) if desde else "",
            "mediana": soles(round(median(sueldos))) if len(sueldos) >= UMBRAL_SUELDO else "",
            "min": soles(min(sueldos)) if sueldos else "",
            "max": soles(max(sueldos)) if sueldos else "",
            "n_sueldo": len(sueldos),
            "cargos": cargos,
            "carreras": [{"nombre": nombres_carrera.get(s, s), "slug": s, "n": k} for s, k in carreras.most_common(6)],
            "formacion": [{"nombre": f, "pct": pct(k)} for f, k in formacion.most_common(4)],
            "regimen": [{"nombre": r, "pct": pct(k)} for r, k in regimen.most_common(4)],
            "lugares": [{"nombre": lu, "n": k} for lu, k in lugares.most_common(5)],
            "web": webs.most_common(1)[0][0] if webs else "",
            "sin_exp_pct": pct(sin_exp),
            "poca_pct": pct(poca),
            "secundaria_pct": pct(secundaria),
        }

    def similares(self, o: dict, n: int = 6) -> list[dict]:
        def tokens(x):
            return tuple(T.slug(x["cargo_txt"]).split("-")[:2])
        vistos, out = {o["id"]}, []
        candidatos = (
            self.por_entidad.get(o["entidad_slug"], []),
            [x for x in self.por_dep.get(o["dep_slug"], []) if tokens(x) == tokens(o)],
            [x for x in self.vigentes if tokens(x) == tokens(o)],
            self.por_dep.get(o["dep_slug"], []),
        )
        for grupo in candidatos:
            for x in grupo:
                if x["id"] not in vistos:
                    vistos.add(x["id"])
                    out.append(x)
                    if len(out) >= n:
                        return out
        return out

    # -- JSON-LD
    def jobposting(self, o: dict) -> dict | None:
        def item(etiqueta, texto):
            return f"<li>{etiqueta}: {texto.rstrip(' .;,')}.</li>"

        desc = ["<p>", con_articulo(o["entidad_txt"])[:1].upper() + con_articulo(o["entidad_txt"])[1:],
                f" convoca {plural(o['vacantes'], 'plaza', 'plazas')} de <strong>{o['cargo_txt']}</strong>"]
        if o["regimen_txt"] and o.get("regimen"):
            desc.append(f" bajo el régimen {o['regimen_txt']}")
        desc.append(".</p><ul>")
        desc.append(item("Lugar de trabajo", f"{o['lugar_txt']}, Perú"))
        if o["sueldo_txt"]:
            desc.append(item("Remuneración mensual", o["sueldo_txt"]))
        desc.append(item("Formación académica", o["formacion_original"] or "no indicada en la convocatoria"))
        desc.append(item("Experiencia", o["experiencia_original"] or (
            "no se exige" if o["req"]["sin_experiencia"] else "no indicada en la convocatoria")))
        if o["especializacion_txt"]:
            desc.append(item("Especialización", o["especializacion_txt"]))
        if o["conocimientos_txt"]:
            desc.append(item("Conocimientos", o["conocimientos_txt"]))
        if o["competencias_txt"]:
            desc.append(item("Competencias", o["competencias_txt"]))
        desc.append("</ul><p>Las funciones, el cronograma y el formulario de postulación están en las bases "
                    f"publicadas por la entidad. Convocatoria registrada en Talento Perú (SERVIR) con el N.° {o['id']}.</p>")
        jp = {
            "@context": "https://schema.org",
            "@type": "JobPosting",
            "title": o["cargo_txt"],
            "description": "".join(desc),
            "datePosted": o.get("inicio"),
            "hiringOrganization": {"@type": "Organization", "name": o["entidad_txt"]},
            "jobLocation": {"@type": "Place", "address": {
                "@type": "PostalAddress", "addressRegion": o["dep_txt"], "addressCountry": "PE"}},
            "identifier": {"@type": "PropertyValue", "name": "Talento Perú (SERVIR)", "value": o["id"]},
            "directApply": False,
            "totalJobOpenings": o["vacantes"],
            "url": self.abs(o["path"]),
        }
        # "Lima, Lima" también va: la ciudad de Lima es la localidad (Search Console avisa si falta)
        if o["localidad_txt"]:
            jp["jobLocation"]["address"]["addressLocality"] = o["localidad_txt"]
        if o.get("fin") and (not o.get("inicio") or o["fin"] >= o["inicio"]):
            jp["validThrough"] = f"{o['fin']}T23:59:59-05:00"
        reg = REGIMENES.get(o.get("regimen") or "")
        if reg:
            jp["employmentType"] = reg[2]
        else:
            jornada = tipo_jornada(o)
            if jornada:
                jp["employmentType"] = [jornada]
        if o.get("sueldo") and o["sueldo"] > 0:
            jp["baseSalary"] = {"@type": "MonetaryAmount", "currency": "PEN", "value": {
                "@type": "QuantitativeValue",
                "value": int(o["sueldo"]) if float(o["sueldo"]).is_integer() else o["sueldo"],
                "unitText": "MONTH"}}
        meses = o["req"]["meses_experiencia"]
        if meses is not None:
            jp["experienceRequirements"] = {"@type": "OccupationalExperienceRequirements",
                                            "monthsOfExperience": meses}
        credencial = {1: "high school", 2: "associate degree", 4: "bachelor degree", 5: "bachelor degree",
                      6: "postgraduate degree", 7: "postgraduate degree"}.get(o["req"]["nivel"])
        if credencial:
            jp["educationRequirements"] = {"@type": "EducationalOccupationalCredential",
                                           "credentialCategory": credencial}
        # Validaciones (SEO_SPEC 3.6): mejor sin marcado que con marcado falso.
        problema = None
        if not jp["title"] or jp["title"] == jp["description"]:
            problema = "title vacío"
        elif not jp.get("datePosted"):
            problema = "sin datePosted"
        elif "validThrough" in jp and jp["validThrough"][:10] < self.hoy.isoformat():
            problema = "validThrough pasado"
        elif not jp["hiringOrganization"]["name"]:
            problema = "sin entidad"
        if problema:
            self.errores.append(f"JobPosting omitido en {o['id']}: {problema}")
            return None
        return jp

    def breadcrumbs(self, items: list[tuple[str, str | None]]) -> dict:
        return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, **({"item": self.abs(p)} if p else {})}
            for i, (n, p) in enumerate(items, 1)]}


# ---------------------------------------------------------------- render

HOJAS_CSS = ("tema.css", "estilos.css")
SCRIPTS = ("interfaz.js",)  # se publican con huella en el nombre (caché larga)


def minificar_css(css: str) -> str:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r"\s*([{};,>])\s*", r"\1", css)
    css = re.sub(r":\s+", ":", css)  # sin tocar el espacio ANTES de ":" (".cab :focus-visible" es otro selector)
    return css.replace(";}", "}").strip()


def ld_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def construir(sitio: Sitio, out: Path) -> None:
    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(["html", "xml"]),
                      trim_blocks=True, lstrip_blocks=True,
                      # 30-nov-2026: SERVIR trae "—" en algunas bases y verificar() lo prohíbe (Chamba no publicaba)
                      finalize=lambda v: v.replace("—", "-") if isinstance(v, str) else v)
    # tema.css (colores, fuente, esquinas, espacios) + estilos.css (componentes), en línea y minificados
    css = minificar_css("\n".join((HERE / "static" / n).read_text(encoding="utf-8-sig") for n in HOJAS_CSS))
    css = css.replace("url(/fuentes/", f"url({sitio.base_path}/fuentes/")  # por si el sitio vive en una subcarpeta
    # La hoja y el script se sirven como archivos aparte con huella (estilos.ab12cd34.css): el navegador
    # los guarda una vez y cada página nueva pesa menos de la mitad. La huella cambia si cambia el contenido.
    def con_huella(nombre: str, texto: str) -> str:
        base, ext = nombre.rsplit(".", 1)
        return f"/{base}.{hashlib.sha256(texto.encode('utf-8')).hexdigest()[:10]}.{ext}"
    js = (HERE / "static" / "interfaz.js").read_text(encoding="utf-8")
    css_ruta, js_ruta = con_huella("estilos.css", css), con_huella("interfaz.js", js)
    deps_count = sorted(((DEPARTAMENTOS.get(k.upper(), None) or v[0]["dep_txt"], k, len(v))
                         for k, v in sitio.por_dep.items()), key=lambda x: x[0])
    departamentos = [{"nombre": n, "slug": s, "n": c, "path": f"/departamento/{s}/"} for n, s, c in deps_count]
    actualizado = datetime.fromisoformat(sitio.generado)
    env.globals.update(
        url=sitio.url, abs=sitio.abs, anio=sitio.anio, ld_json=ld_json, miles=miles, plural=plural,
        fecha_larga=fecha_larga, fecha_corta=fecha_corta, soles=soles, departamentos=departamentos, temas=sitio.temas,
        carreras=sitio.carreras,
        css_ruta=css_ruta, js_ruta=js_ruta, contacto=CONTACTO, fuente_url=FUENTE_URL, practicas_url=PRACTICAS_URL, hoy=sitio.hoy.isoformat(), imagen=IMAGENES.get, foto=foto, creador=CREADOR, otras_herramientas=OTRAS_HERRAMIENTAS,
        enlace_creador=enlace_creador, clave_de=clave_de,
        total_practicas=len(sitio.practicas), adsense=ADSENSE, goatcounter=GOATCOUNTER, hubs=sitio.hubs,
        actualizado_txt=f"{fecha_larga(actualizado.date().isoformat())}, {actualizado:%H:%M}",
        actualizado_corto=fecha_corta(actualizado.date().isoformat()),
        total_vigentes=len(sitio.vigentes),
        total_entidades=len(sitio.por_entidad),
        entidad_indexable=sitio.entidad_indexable,
        con_articulo=con_articulo,
        de_articulo=de_articulo,
        enap_catalogo=C.ENAP_CATALOGO,
        reportar=lambda o: (f"mailto:{CONTACTO}?subject=" + quote(f"Reporte: oferta {o['id']}") + "&body="
                            + quote(f"Oferta: {sitio.abs(o['path'])}\nN.° SERVIR: {o['id']}\n\nQué está mal:\n")),
    )

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / css_ruta.lstrip("/")).write_text(css, encoding="utf-8")
    (out / js_ruta.lstrip("/")).write_text(js, encoding="utf-8")

    def escribir(path: str, plantilla: str, indexable: bool, lastmod: str | None = None, despues=None, **ctx):
        html = env.get_template(plantilla).render(path=path, canonical=sitio.abs(path), indexable=indexable,
                                                  solo_bing=indexable and not para_google(path, plantilla), **ctx)
        if despues:
            html = despues(html)
        if css_ruta not in html or js_ruta not in html:
            # Pasa si se sube build.py nuevo con plantillas viejas: la web saldría sin diseño. Mejor no publicar.
            raise SystemExit(f"ERROR: {path} no enlaza {css_ruta} / {js_ruta}. Las plantillas de site/templates/ "
                             "(base.html, _interfaz.html…) no son de la misma versión que build.py: súbelas todas juntas.")
        rel = path.strip("/")
        destino = (out / rel / "index.html") if path.endswith("/") else (out / rel)
        if out.resolve() not in destino.resolve().parents:
            raise RuntimeError(f"ruta fuera del sitio: {path}")
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(html, encoding="utf-8")
        sitio.paginas.append({"path": path, "indexable": indexable, "lastmod": lastmod, "plantilla": plantilla})

    def lastmod_listado(clave: str, ofertas: list[dict]) -> str:
        h = hashlib.sha1(",".join(o["id"] + o["lastmod"] for o in ofertas).encode()).hexdigest()[:16]
        st = sitio.state["listados"].setdefault(clave, {})
        if st.get("hash") != h:
            st["hash"], st["lastmod"] = h, sitio.hoy.isoformat()
        return st["lastmod"]

    def listado(path: str, ofertas: list[dict], indexable: bool, titulo: str, h1: str, descripcion: str,
                migas: list, intro: str = "", extra: dict | None = None, por_pagina: int = POR_PAGINA):
        paginas = max(1, math.ceil(len(ofertas) / por_pagina))
        lm = lastmod_listado(path, ofertas)
        for n in range(1, paginas + 1):
            p = path if n == 1 else f"{path}pagina/{n}/"
            trozo = ofertas[(n - 1) * por_pagina:n * por_pagina]
            desc_n = descripcion if n == 1 else armar([descripcion.split(". ")[0] + ".", f"Página {n}."])
            escribir(p, "listado.html", indexable, lm if n == 1 else None,
                     titulo=titulo + (f" (página {n})" if n > 1 else ""), h1=h1, descripcion=desc_n,
                     ofertas=trozo, pagina=n, paginas=paginas, base_listado=path, migas=migas,
                     intro=intro if n == 1 else "", extra=extra or {}, total=len(ofertas), por_pagina=por_pagina,
                     ld=[sitio.breadcrumbs(migas)])

    def con_marca(titulo: str, limite: int = 65) -> str:
        return f"{titulo} | Chamba al Toque" if len(titulo) + 18 <= limite else titulo

    def elegir(*candidatos: str, limite: int = 70) -> str:
        """El primer título que quepa (los primeros llevan más datos), con la marca si entra."""
        candidatos = [c for c in candidatos if c]
        return con_marca(next((c for c in candidatos if len(c) <= limite), candidatos[-1]))

    def cifras(r: dict) -> str:
        """'120 plazas, hasta S/ 8,000': lo que más clics da en Google para empleo público."""
        txt = plural(r["plazas"], "plaza", "plazas")
        if r["max_n"]:
            maximo = soles(round(r["max_n"]))  # sin céntimos en el título
            txt += f", {maximo}" if r["min_n"] == r["max_n"] else f", hasta {maximo}"
        return txt

    def mayoria_cas(ofertas: list[dict]) -> bool:
        """'CAS' en el título solo si de verdad lo son la mayoría (la gente busca 'convocatorias CAS')."""
        return sum(1 for o in ofertas if o.get("regimen") == "CAS") * 2 > len(ofertas)

    hoy_txt = fecha_corta(sitio.hoy.isoformat())

    # Portada
    portada_ld = [
        {"@context": "https://schema.org", "@type": "WebSite", "name": "Chamba al Toque",
         "alternateName": "Chamba al Toque: convocatorias CAS y trabajos en el Estado",
         "url": sitio.abs("/"), "inLanguage": "es-PE",
         "creator": {"@type": "Organization", "name": CREADOR["nombre"], "url": CREADOR["url"]},
         # Búsqueda interna: ayuda a Bing y a los asistentes a entender cómo buscar en el sitio
         "potentialAction": {"@type": "SearchAction",
                             "target": {"@type": "EntryPoint", "urlTemplate": sitio.abs("/buscar/") + "?q={search_term_string}"},
                             "query-input": "required name=search_term_string"}},
        {"@context": "https://schema.org", "@type": "Organization", "name": "Chamba al Toque",
         "url": sitio.abs("/"), "logo": sitio.abs("/img/logo-512.png"),
         "parentOrganization": {"@type": "Organization", "name": CREADOR["nombre"], "url": CREADOR["url"],
                                "description": CREADOR["que"].capitalize()},
         "description": "Convocatorias de trabajo del Estado peruano con sueldo, requisitos y fecha límite, "
                        "a partir de los datos públicos de Talento Perú (SERVIR)."},
    ]
    top_entidades = sorted(((len(v), s) for s, v in sitio.por_entidad.items() if sitio.entidad_indexable[s]),
                           reverse=True)[:12]
    # Cursos gratuitos: cuántas ofertas vigentes piden cada tema (portada y /cursos-gratis/)
    pedidos = Counter(t["slug"] for o in sitio.vigentes if o["cursos"] for t in o["cursos"]["temas"])
    temas_cursos = sorted(sitio.catalogo.temas, key=lambda t: -pedidos[t["slug"]])
    con_cursos = sum(1 for o in sitio.vigentes if o["cursos"])
    escribir("/", "portada.html", True, sitio.vigentes[0]["lastmod"] if sitio.vigentes else None,
             cursos_destacados=[t for t in temas_cursos if pedidos[t["slug"]]][:6], pedidos=pedidos,
             paginas_todas=max(1, math.ceil(len(sitio.vigentes) / TODAS_POR_PAGINA)),
             con_cursos=con_cursos,
             titulo=f"Convocatorias CAS y trabajos en el Estado {sitio.anio} | Chamba al Toque",
             descripcion=armar([f"{plural(len(sitio.vigentes), 'convocatoria vigente', 'convocatorias vigentes')} "
                                f"en entidades públicas del Perú, con sueldo, requisitos y fecha límite.",
                                f"Fuente: Talento Perú (SERVIR), al {hoy_txt}."]),
             ultimas=sitio.vigentes[:PORTADA_ULTIMAS],
             top_entidades=[{"nombre": sitio.por_entidad[s][0]["entidad_txt"], "slug": s, "n": n}
                            for n, s in top_entidades],
             por_vencer=sum(1 for o in sitio.vigentes if o["dias"] is not None and o["dias"] <= 3),
             cierran_hoy=sum(1 for o in sitio.vigentes if o["dias"] == 0),
             ld=portada_ld)

    # Ofertas vigentes
    for o in sitio.vigentes:
        idx_ent = sitio.entidad_indexable[o["entidad_slug"]]
        migas = [("Inicio", "/"), (o["dep_txt"], f"/departamento/{o['dep_slug']}/")]
        if idx_ent:
            migas.append((o["entidad_txt"], f"/entidad/{o['entidad_slug']}/"))
        migas.append((o["cargo_txt"], None))
        h1 = f"{o['cargo_txt']} en {o['entidad_txt']}{o['sufijo']}"
        sueldo = soles(round(o["sueldo"])) if o.get("sueldo") else ""
        titulo = elegir(f"{h1}: {o['vacantes']} plazas, {sueldo}" if o["vacantes"] > 1 and sueldo else "",
                        f"{h1}: {sueldo}" if sueldo else "",
                        f"{h1} {sitio.anio}", h1)
        # Prioridad: qué y dónde, sueldo, fecha límite y, si cabe, requisitos.
        regimen = REGIMENES.get(o.get("regimen") or "", ("", "Convocatoria", None))[1]
        a_largo = f"{regimen} para {o['cargo_txt']} en {con_articulo(o['entidad_txt'])} ({o['lugar_txt']})."
        a_corto = f"{regimen} para {o['cargo_txt']} en {o['entidad_txt']} ({o['dep_txt']})."
        b = plural(o["vacantes"], "vacante", "vacantes") + (f", {o['sueldo_txt']} al mes." if o["sueldo_txt"] else ".")
        c = f"Postula hasta el {fecha_corta(o['fin'])}." if o.get("fin") else ""
        d = f"Requisitos: {o['req']['corto'].replace(' · ', ', ').lower()}." if o["req"]["corto"] else ""
        a_min = f"{regimen} para {o['cargo_txt']} en {o['dep_txt']}."
        a = next((x for x in (a_largo, a_corto, a_min) if len(" ".join(y for y in (x, b, c) if y)) <= 155), a_min)
        descripcion = armar([a, b, c, d])
        jp = sitio.jobposting(o)
        misma_entidad = [x for x in sitio.por_entidad[o["entidad_slug"]] if x["id"] != o["id"]][:5]
        escribir(o["path"], "oferta.html", True, o["lastmod"], titulo=titulo, h1=h1,
                 descripcion=descripcion, o=o, migas=migas,
                 misma_entidad=misma_entidad, n_entidad=len(sitio.por_entidad[o["entidad_slug"]]),
                 similares=[x for x in sitio.similares(o, 12) if x not in misma_entidad][:6],
                 temas_oferta=[t for t in sitio.temas if t["filtro"](o)]
                 + [c for c in sitio.carreras if c["indexable"] and c["slug"] in o["carreras"]],
                 ld=[x for x in (jp, sitio.breadcrumbs(migas)) if x])

    # Ofertas cerradas (noindex, sin JobPosting)
    for o in sitio.cerradas:
        migas = [("Inicio", "/"), (o["dep_txt"], f"/departamento/{o['dep_slug']}/"), (o["cargo_txt"], None)]
        escribir(o["path"], "oferta.html", False, None,
                 titulo=f"{o['cargo_txt']} en {o['entidad_txt']} (cerrada)",
                 h1=f"{o['cargo_txt']} en {o['entidad_txt']}",
                 descripcion=f"Esta convocatoria cerró el {fecha_larga(o['cerrada_el'])}.",
                 o=o, migas=migas, misma_entidad=[], n_entidad=len(sitio.por_entidad.get(o["entidad_slug"], [])),
                 similares=sitio.similares(o, 6), temas_oferta=[], ld=[sitio.breadcrumbs(migas)])

    # Departamentos
    for d in departamentos:
        ofertas = sitio.por_dep[d["slug"]]
        r = sitio.resumen_listado(ofertas, d["nombre"])
        titulo = elegir(f"Convocatorias CAS en {d['nombre']} {sitio.anio}: {cifras(r)}" if mayoria_cas(ofertas) else "",
                        f"Trabajos en {d['nombre']} {sitio.anio}: {cifras(r)}",
                        f"Trabajos en {d['nombre']} {sitio.anio}: convocatorias CAS y del Estado")
        desc = armar([
            f"{plural(r['n'], 'convocatoria vigente', 'convocatorias vigentes')}"
            + (f" ({plural(r['plazas'], 'plaza', 'plazas')})" if r["plazas"] != r["n"] else "") + f" en {d['nombre']}"
            + (f", con sueldos desde {r['min']} hasta {r['max']} al mes." if r["min"] and r["min"] != r["max"] else "."),
            f"{plural(r['sin_exp'], 'no pide', 'no piden')} experiencia." if r["sin_exp"] else "",
            f"Actualizado el {hoy_txt}.",
            "Municipalidades, hospitales, UGEL y más.",
        ])
        cierran = sorted((o for o in ofertas if o["dias"] is not None and o["dias"] <= 7),
                         key=lambda o: (o["dias"], o["cargo_txt"]))[:8]
        listado(d["path"], ofertas, len(ofertas) > 0, titulo, f"Trabajos en el Estado en {d['nombre']} {sitio.anio}",
                desc, [("Inicio", "/"), ("Departamentos", "/departamento/"), (d["nombre"], None)],
                extra={"tipo": "departamento", "resumen": r, "cierran": cierran, "dep": d,
                       "poca_exp": sum(1 for o in ofertas if o["req"]["hasta_un_anio"]) >= UMBRAL_DEP_TEMA})
        # Departamento + poca experiencia, solo si hay suficientes
        poca = [o for o in ofertas if o["req"]["hasta_un_anio"]]
        if len(poca) >= UMBRAL_DEP_TEMA:
            listado(f"{d['path']}hasta-un-ano-de-experiencia/", poca, True,
                    f"Trabajo en {d['nombre']} con poca experiencia {sitio.anio}: Estado",
                    f"Trabajos con hasta 1 año de experiencia en {d['nombre']} {sitio.anio}",
                    armar([f"{miles(len(poca))} convocatorias del Estado en {d['nombre']} que piden un año de "
                           "experiencia o menos.", "Sueldo, requisitos y fecha límite de cada una.",
                           f"Actualizado el {hoy_txt}."]),
                    [("Inicio", "/"), (d["nombre"], d["path"]), ("Hasta 1 año de experiencia", None)],
                    extra={"tipo": "tema", "resumen": sitio.resumen_listado(poca, d["nombre"])})

    # Entidades
    for s, ofertas in sitio.por_entidad.items():
        nombre = ofertas[0]["entidad_txt"]
        dep = Counter((o["dep_txt"], o["dep_slug"]) for o in ofertas).most_common(1)[0][0]
        r = sitio.resumen_listado(ofertas, None)
        pf = sitio.perfiles.get(s)
        titulo = elegir(f"Convocatorias {nombre} {sitio.anio}: sueldos, requisitos y plazas" if pf else "",
                        f"Convocatorias CAS {nombre} {sitio.anio}: {cifras(r)}" if mayoria_cas(ofertas) else "",
                        f"Convocatorias {nombre} {sitio.anio}: {cifras(r)}",
                        f"Convocatorias {nombre} {sitio.anio}: {plural(r['plazas'], 'plaza', 'plazas')}",
                        f"Convocatorias {nombre} {sitio.anio}")
        cargos = lista_cargos([o["cargo_txt"].lower() for o in ofertas])
        primera = min((o["fin"] for o in ofertas if o.get("fin")), default=None)
        desc = armar([
            f"{plural(len(ofertas), 'convocatoria vigente', 'convocatorias vigentes')} en {nombre} ({dep[0]}).",
            f"Sueldo típico: {pf['mediana']}." if pf and pf["mediana"] else "",
            f"Sueldos desde {r['min']}." if r["min"] and not (pf and pf["mediana"]) else "",
            f"Cargos: {cargos}." if cargos else "",
            f"Cierran desde el {fecha_corta(primera)}." if primera else "",
        ])
        listado(f"/entidad/{s}/", ofertas, sitio.entidad_indexable[s], titulo, f"Convocatorias de {nombre} {sitio.anio}",
                desc, [("Inicio", "/"), (dep[0], f"/departamento/{dep[1]}/"), (nombre, None)],
                extra={"tipo": "entidad", "resumen": r, "entidad": nombre, "primera": fecha_larga(primera),
                       "hub": sitio.hub_de_entidad.get(s), "perfil": sitio.perfiles.get(s), **articulos(nombre)})
    for s, st in sitio.entidades_vacias.items():
        migas = [("Inicio", "/"), (st["dep_txt"], f"/departamento/{st['dep_slug']}/"), (st["nombre"], None)]
        del_dep = destacadas(sitio.por_dep.get(st["dep_slug"], []), 12)
        escribir(f"/entidad/{s}/", "listado.html", False, None,
                 titulo=f"Convocatorias de {st['nombre']} (sin convocatorias abiertas)",
                 h1=f"Convocatorias de {st['nombre']}", descripcion=f"Ahora no hay convocatorias abiertas de {st['nombre']}.",
                 ofertas=del_dep, pagina=1, paginas=1, base_listado=f"/entidad/{s}/", migas=migas, intro="",
                 extra={"tipo": "entidad_vacia", "entidad": st["nombre"], "dep": st, "perfil": sitio.perfiles.get(s),
                        **articulos(st["nombre"])},
                 total=len(sitio.por_dep.get(st["dep_slug"], [])), ld=[sitio.breadcrumbs(migas)])

    # Índices: /departamento/ y /entidad/ (las migas y el pie llevan aquí)
    def directorio(path: str, h1: str, titulo: str, descripcion: str, grupos: list[dict], intro: str = ""):
        migas = [("Inicio", "/"), (h1, None)]
        escribir(path, "directorio.html", True, None, titulo=con_marca(titulo), h1=h1, descripcion=descripcion,
                 intro=intro, grupos=grupos, migas=migas, ld=[sitio.breadcrumbs(migas)])

    directorio("/departamento/", "Convocatorias por departamento", f"Convocatorias CAS por departamento {sitio.anio}",
               armar([f"Convocatorias de trabajo vigentes en el Estado en los {len(departamentos)} departamentos "
                      "del Perú.", f"Actualizado el {hoy_txt}."]),
               [{"titulo": "", "enlaces": departamentos}])
    ent_por_dep: dict[str, list[dict]] = {}
    for s, ofertas in sitio.por_entidad.items():
        if sitio.entidad_indexable[s]:
            dep = Counter(o["dep_txt"] for o in ofertas).most_common(1)[0][0]
            ent_por_dep.setdefault(dep, []).append(
                {"nombre": ofertas[0]["entidad_txt"], "path": f"/entidad/{s}/", "n": len(ofertas)})
    directorio("/entidad/", "Convocatorias por entidad", f"Entidades del Estado con convocatorias {sitio.anio}",
               armar([f"{plural(sum(len(v) for v in ent_por_dep.values()), 'entidad pública', 'entidades públicas')} "
                      "con varias convocatorias vigentes: municipalidades, hospitales, UGEL, ministerios y más.",
                      f"Actualizado el {hoy_txt}."]),
               [{"titulo": dep, "enlaces": sorted(v, key=lambda e: e["nombre"])} for dep, v in sorted(ent_por_dep.items())],
               intro=f"Entidades con {UMBRAL_ENTIDAD} o más convocatorias vigentes, agrupadas por departamento.")

    # Por carrera (/carrera/derecho/…) y su índice
    for c in sitio.carreras:
        r = sitio.resumen_listado(c["ofertas"], None)
        h1 = f"Trabajos en el Estado para {c['para']} {sitio.anio}"
        listado(c["path"], c["ofertas"], c["indexable"],
                elegir(f"Convocatorias para {c['para']} {sitio.anio}: {cifras(r)}",
                       f"Convocatorias para {c['para']} {sitio.anio}",
                       f"Trabajos de {c['nombre'].lower()} en el Estado {sitio.anio}"),
                h1,
                armar([f"{plural(r['n'], 'convocatoria vigente', 'convocatorias vigentes')} del Estado que piden "
                       f"formación en {c['nombre'].lower()}"
                       + (f", con sueldos desde {r['min']} hasta {r['max']} al mes." if r["min"] and r["min"] != r["max"] else "."),
                       f"Sueldo típico: {r['mediana']}." if r["mediana"] else "",
                       f"Actualizado el {hoy_txt}."]),
                [("Inicio", "/"), ("Carreras", "/carrera/"), (c["nombre"], None)],
                intro=f"Convocatorias cuyo perfil pide estudios de {c['nombre'].lower()}, según el campo de "
                      "formación académica de cada aviso. Muchas aceptan varias carreras: revisa el perfil completo.",
                extra={"tipo": "tema", "resumen": r})
    directorio("/carrera/", "Convocatorias por carrera", f"Trabajos en el Estado por carrera {sitio.anio}",
               armar(["Convocatorias de trabajo vigentes en el Estado según la carrera que piden: Derecho, "
                      "Contabilidad, Enfermería, Ingeniería y más.", f"Actualizado el {hoy_txt}."]),
               [{"titulo": "", "enlaces": [{"nombre": c["nombre"], "path": c["path"], "n": len(c["ofertas"])}
                                          for c in sitio.carreras if c["indexable"]]}],
               intro="Según la formación académica que pide cada aviso. Una convocatoria puede aparecer en "
                     "varias carreras.")

    # Sueldos: medianas por carrera, perfil, régimen y departamento, con los datos del día
    def fila_sueldo(nombre: str, path: str | None, ofertas: list[dict]) -> dict | None:
        s = sorted(o["sueldo"] for o in ofertas if o.get("sueldo"))
        if len(s) < UMBRAL_SUELDO_TABLA:
            return None
        return {"nombre": nombre, "path": path, "n": len(s), "mediana_n": median(s),
                "mediana": soles(round(median(s))), "min": soles(round(s[0])), "max": soles(round(s[-1]))}

    def tabla_sueldos(filas) -> list[dict]:
        return sorted((f for f in filas if f), key=lambda f: -f["mediana_n"])

    por_regimen = defaultdict(list)
    for o in sitio.vigentes:
        if o.get("regimen") in REGIMENES:
            por_regimen[REGIMENES[o["regimen"]][0]].append(o)
    sueldos_todos = sorted(o["sueldo"] for o in sitio.vigentes if o.get("sueldo"))
    if len(sueldos_todos) >= UMBRAL_SUELDO_TABLA:
        med = soles(round(median(sueldos_todos)))
        t_carr = tabla_sueldos(fila_sueldo(c["nombre"], c["path"], c["ofertas"]) for c in sitio.carreras if c["indexable"])
        t_perfil = tabla_sueldos(fila_sueldo(t["nombre"], t["path"] if t["indexable"] else None, t["ofertas"])
                                 for t in sitio.temas)
        t_reg = tabla_sueldos(fila_sueldo(n, None, v) for n, v in por_regimen.items())
        t_dep = tabla_sueldos(fila_sueldo(d["nombre"], d["path"], sitio.por_dep[d["slug"]]) for d in departamentos)
        mejor_pagadas = sorted((o for o in sitio.vigentes if o.get("sueldo")), key=lambda o: -o["sueldo"])[:10]
        migas = [("Inicio", "/"), ("Sueldos en el Estado", None)]
        escribir("/sueldos-en-el-estado/", "sueldos.html", True,
                 lastmod_listado("/sueldos-en-el-estado/", sitio.vigentes),
                 titulo=con_marca(f"Sueldos en el Estado por carrera {sitio.anio}: cuánto pagan"),
                 h1=f"Sueldos en el Estado peruano por carrera y departamento ({sitio.anio})",
                 descripcion=armar([f"Sueldo típico en las {miles(len(sueldos_todos))} convocatorias vigentes "
                                    f"del Estado con sueldo publicado: {med} al mes.",
                                    "Tablas por carrera, perfil, régimen y departamento.",
                                    f"Datos de Talento Perú al {hoy_txt}."]),
                 migas=migas, ld=[sitio.breadcrumbs(migas)],
                 n_total=len(sitio.vigentes), n_sueldo=len(sueldos_todos), mediana=med,
                 minimo=soles(round(sueldos_todos[0])), maximo=soles(round(sueldos_todos[-1])),
                 t_carr=t_carr, t_perfil=t_perfil, t_reg=t_reg, t_dep=t_dep, mejor_pagadas=mejor_pagadas,
                 umbral=UMBRAL_SUELDO_TABLA)

    # Cierran hoy: cambia cada día, se indexa como página fija
    hoy_lista = sorted((o for o in sitio.vigentes if o["dias"] == 0), key=lambda o: o["cargo_txt"])
    listado("/cierran-hoy/", hoy_lista, True,
            con_marca(f"Convocatorias que cierran hoy ({hoy_txt})"),
            "Convocatorias que cierran hoy",
            armar([f"{plural(len(hoy_lista), 'convocatoria del Estado cierra', 'convocatorias del Estado cierran')} "
                   f"hoy, {hoy_txt}.", "Revisa la hora límite en las bases de cada una."]),
            [("Inicio", "/"), ("Cierran hoy", None)],
            intro="Último día para postular. La hora límite cambia según la entidad y está en las bases: "
                  "algunas cierran a mediodía.",
            extra={"tipo": "tema"})

    # Temas nacionales
    for t in sitio.temas:
        r = sitio.resumen_listado(t["ofertas"], None)
        listado(t["path"], t["ofertas"], t["indexable"],
                elegir(f"{t['corto'].format(anio=sitio.anio)}: {cifras(r)}", t["title"].format(anio=sitio.anio)),
                t["h1"].format(anio=sitio.anio),
                armar([f"{plural(r['n'], 'convocatoria vigente', 'convocatorias vigentes')}.", t["intro"],
                       f"Sueldos desde {r['min']} hasta {r['max']} al mes." if r["min"] else ""]),
                [("Inicio", "/"), (t["nombre"], None)], intro=t["intro"],
                extra={"tipo": "tema", "resumen": r})

    # Entidades más buscadas: página fija con el portal oficial, tenga o no ofertas hoy.
    for h in sitio.hubs:
        r = sitio.resumen_listado(h["ofertas"], None)
        sigla = h["corto"]
        h1 = f"Convocatorias {h['de']} {sitio.anio}"
        if r["n"]:
            titulo = elegir(f"Convocatorias {sigla} {sitio.anio}: {cifras(r)}", f"Convocatorias {sigla} {sitio.anio}")
            primera = min((o["fin"] for o in h["ofertas"] if o.get("fin")), default=None)
            desc = armar([f"{plural(r['n'], 'convocatoria vigente', 'convocatorias vigentes')} {h['de']}"
                          + (f", con sueldos hasta {r['max']}." if r["max"] else "."),
                          f"Cierran desde el {fecha_corta(primera)}." if primera else "",
                          "Requisitos, sueldo y enlace a las bases de cada una."])
        else:
            titulo = elegir(f"Convocatorias {sigla} {sitio.anio}: dónde postular y portal oficial",
                            f"Convocatorias {sigla} {sitio.anio}")
            desc = armar([f"Dónde se publican las convocatorias {h['de']} y cómo postular.",
                          f"Enlace al portal oficial y convocatorias vigentes en el Estado, al {hoy_txt}."])
        listado(h["path"], h["ofertas"], True, titulo, h1, desc, [("Inicio", "/"), (h1, None)],
                extra={"tipo": "hub", "resumen": r, "hub": h,
                       "relacionadas": h["relacionadas_lista"][:12]})

    # Prácticas
    pr = sitio.practicas

    def resumen_pr(lista: list[dict]) -> dict:
        subv = [p["subvencion"] for p in lista if p.get("subvencion")]  # ya sin montos absurdos
        return {"n": len(lista), "min": soles(min(subv)) if subv else "", "max": soles(max(subv)) if subv else "",
                "egresados": sum(1 for p in lista if p["req"]["frase"].startswith("Para egresados")),
                "estudiantes": sum(1 for p in lista if p["req"]["frase"].startswith("Para estudiantes")),
                "plazas": sum(p["vacantes"] for p in lista)}

    # Subpáginas /practicas/<carrera|departamento|modalidad>/: la gente (y ChatGPT) busca
    # "prácticas de derecho en el Estado", "prácticas en Tacna", "prácticas preprofesionales".
    sub_pr = []
    for c in T.CARRERAS:
        lista = [p for p in pr if c["slug"] in p["carrera_slugs"]]
        sub_pr.append({"slug": c["slug"], "grupo": "Por carrera", "nombre": c["nombre"], "lista": lista,
                       "donde": f"para estudiantes y egresados de {c['nombre']} en el Estado",
                       "h1": f"Prácticas de {c['nombre']} en el Estado {sitio.anio}",
                       "titulo": f"Prácticas de {c['nombre']} en el Estado {sitio.anio}",
                       "intro": f"Prácticas en entidades públicas que piden estudiantes o egresados de "
                                f"{c['nombre'].lower()}. Muchas aceptan varias carreras: revisa el perfil completo."})
    for slug_dep, nombre_dep in sorted({(p["dep_slug"], p["dep_txt"]) for p in pr}):
        lista = [p for p in pr if p["dep_slug"] == slug_dep]
        sub_pr.append({"slug": slug_dep, "grupo": "Por departamento", "nombre": nombre_dep, "lista": lista,
                       "donde": f"en entidades públicas de {nombre_dep}",
                       "h1": f"Prácticas en el Estado en {nombre_dep} {sitio.anio}",
                       "titulo": f"Prácticas en el Estado en {nombre_dep} {sitio.anio}",
                       "intro": f"Prácticas en municipalidades, ministerios y otras entidades públicas con sede en "
                                f"{nombre_dep}."})
    for slug_m, nombre_m, quien in (("preprofesionales", "Prácticas preprofesionales", "estudiantes"),
                                    ("profesionales", "Prácticas profesionales", "egresados")):
        lista = [p for p in pr if p["modalidad_txt"] == nombre_m]
        sub_pr.append({"slug": slug_m, "grupo": "Por modalidad", "nombre": nombre_m, "lista": lista,
                       "donde": f"para {quien} en el Estado",
                       "h1": f"{nombre_m} en el Estado {sitio.anio}",
                       "titulo": f"{nombre_m} en el Estado {sitio.anio}",
                       "intro": f"{nombre_m} en entidades públicas: son para {quien}."})
    slugs_pr = [s["slug"] for s in sub_pr]
    assert len(slugs_pr) == len(set(slugs_pr)) and "pagina" not in slugs_pr, "slug repetido en /practicas/"
    # Una subpágina que se queda vacía sigue publicada (noindex) DIAS_ENTIDAD_VACIA días: Google ya la conoce.
    vistas_pr = sitio.state.setdefault("practicas_sub", {})
    for s in sub_pr:
        if s["lista"]:
            vistas_pr[s["slug"]] = sitio.hoy.isoformat()
    for slug_, visto in list(vistas_pr.items()):
        if (sitio.hoy - date.fromisoformat(visto)).days > DIAS_ENTIDAD_VACIA or slug_ not in slugs_pr:
            del vistas_pr[slug_]
    sub_pr = [s for s in sub_pr if s["slug"] in vistas_pr]
    filtros_pr = [{"grupo": g, "enlaces": [{"nombre": s["nombre"], "path": f"/practicas/{s['slug']}/",
                                             "n": len(s["lista"])}
                                            for s in sorted((x for x in sub_pr if x["grupo"] == g and x["lista"]),
                                                            key=lambda x: (-len(x["lista"]), x["nombre"]))]}
                  for g in ("Por carrera", "Por modalidad", "Por departamento")]
    for p in pr:  # para enlazar desde cada práctica a sus listados
        p["listados"] = [{"nombre": s["nombre"], "path": f"/practicas/{s['slug']}/"} for s in sub_pr
                         if p in s["lista"] and len(s["lista"]) >= UMBRAL_PRACTICAS]

    r_pr = resumen_pr(pr)
    listado("/practicas/", pr, len(pr) > 0, f"Prácticas en el Estado {sitio.anio}: preprofesionales y profesionales",
            f"Prácticas en entidades públicas {sitio.anio}",
            armar([f"{plural(len(pr), 'convocatoria de prácticas vigente', 'convocatorias de prácticas vigentes')} "
                   "en entidades públicas del Perú.",
                   f"Subvención desde {r_pr['min']} hasta {r_pr['max']} al mes." if r_pr["min"] else "",
                   f"Actualizado el {hoy_txt}."]),
            [("Inicio", "/"), ("Prácticas", None)], extra={"tipo": "practicas", "resumen": r_pr, "filtros": filtros_pr})
    for s in sub_pr:
        r = resumen_pr(s["lista"])
        listado(f"/practicas/{s['slug']}/", s["lista"], len(s["lista"]) >= UMBRAL_PRACTICAS,
                elegir(f"{s['titulo']}: {plural(r['n'], 'convocatoria', 'convocatorias')}" if r["n"] else "", s["titulo"]),
                s["h1"],
                armar([f"{plural(r['n'], 'convocatoria de prácticas vigente', 'convocatorias de prácticas vigentes')}"
                       f" {s['donde']}.",
                       f"Subvención desde {r['min']} hasta {r['max']} al mes." if r["min"] and r["min"] != r["max"]
                       else (f"Subvención de {r['min']} al mes." if r["min"] else ""),
                       f"Actualizado el {hoy_txt}."]),
                [("Inicio", "/"), ("Prácticas", "/practicas/"), (s["nombre"], None)], intro=s["intro"],
                extra={"tipo": "practicas", "resumen": r, "filtros": filtros_pr, "actual": f"/practicas/{s['slug']}/"})
    for p in pr:
        migas = [("Inicio", "/"), ("Prácticas", "/practicas/"), (p["cargo_txt"], None)]
        h1 = f"{p['titulo_txt']} en {p['entidad_txt']}"
        a = f"{p['modalidad_txt']} en {con_articulo(p['entidad_txt'])} ({p['lugar_txt']})."
        b = f"Subvención de {p['sueldo_txt']} al mes." if p["sueldo_txt"] else ""
        c = f"Postula hasta el {fecha_corta(p['fin'])}." if p.get("fin") else ""
        jp = sitio.jobposting_practica(p)
        escribir(p["path"], "practica.html", True, p["lastmod"], titulo=con_marca(h1), h1=h1,
                 descripcion=armar([a, b, c, p["req"]["frase"]]), o=p, migas=migas,
                 otras=[x for x in pr if x["id"] != p["id"] and x["dep_txt"] == p["dep_txt"]][:4],
                 ld=[x for x in (jp, sitio.breadcrumbs(migas)) if x])
    # Prácticas cerradas (noindex, sin JobPosting)
    for p in sitio.practicas_cerradas:
        migas = [("Inicio", "/"), ("Prácticas", "/practicas/"), (p["cargo_txt"], None)]
        escribir(p["path"], "practica.html", False, None,
                 titulo=f"{p['cargo_txt']} en {p['entidad_txt']} (cerrada)", h1=f"{p['cargo_txt']} en {p['entidad_txt']}",
                 descripcion=f"Esta convocatoria de prácticas cerró el {fecha_larga(p['cerrada_el'])}.", o=p,
                 migas=migas, otras=[x for x in pr if x["dep_txt"] == p["dep_txt"]][:4],
                 ld=[sitio.breadcrumbs(migas)])

    # Todas las vigentes, de la más reciente a la más antigua (la portada muestra la página 1)
    listado("/convocatorias/", sitio.vigentes, True, con_marca(f"Todas las convocatorias del Estado {sitio.anio}"),
            "Todas las convocatorias vigentes",
            f"{plural(len(sitio.vigentes), 'convocatoria vigente', 'convocatorias vigentes')} en entidades públicas del Perú, "
            "de la más reciente a la más antigua, con sueldo y fecha límite.",
            [("Inicio", "/"), ("Convocatorias", None)], extra={"tipo": "todas"}, por_pagina=TODAS_POR_PAGINA,
            intro="Aquí están todas las convocatorias vigentes de Talento Perú (SERVIR), las más recientes primero. "
                  "Usa el buscador para filtrar por cargo, entidad o departamento.")

    # Nuevas y por vencer (cambian a diario: noindex)
    nuevas = [o for o in sitio.vigentes if sitio.state["ofertas"][o["id"]]["first_seen"] == sitio.hoy.isoformat()]
    listado("/nuevas/", nuevas, False, "Convocatorias nuevas de hoy",
            "Convocatorias nuevas de hoy", "Convocatorias del Estado que aparecieron hoy en Talento Perú.",
            [("Inicio", "/"), ("Nuevas", None)], extra={"tipo": "tema"})
    pv = sorted((o for o in sitio.vigentes if o["dias"] is not None and o["dias"] <= 3),
                key=lambda o: (o["dias"], o["cargo_txt"]))
    listado("/por-vencer/", pv, False, "Convocatorias que cierran pronto", "Cierran en los próximos 3 días",
            "Convocatorias del Estado que cierran en los próximos 3 días.",
            [("Inicio", "/"), ("Por vencer", None)], extra={"tipo": "tema"})

    # Textos para difundir: WhatsApp y grupos de Facebook (se copian a mano desde
    # /compartir/, página sin enlaces ni índice) y el mensaje del canal de Telegram.
    ayer = (sitio.hoy - timedelta(days=1)).isoformat()
    recientes = [o for o in sitio.vigentes if sitio.state["ofertas"][o["id"]]["first_seen"] >= ayer]
    elegidas = destacadas([o for o in recientes if (o["dias"] or 0) >= 1], 5, por_dep=2)
    if len(elegidas) < 5:  # día flojo: se completa con las más recientes
        elegidas += destacadas([o for o in sitio.vigentes if o not in elegidas and (o["dias"] or 0) >= 1],
                               5 - len(elegidas), por_dep=2)
    emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]
    lineas = [f"*🆕 {len(elegidas)} convocatorias del Estado de hoy ({hoy_txt})*", ""]
    for e, o in zip(emojis, elegidas):
        lineas += [f"{e} *{o['cargo_txt']}* · {o['entidad_txt']} ({o['dep_txt']})",
                   "💰 " + (o["sueldo_txt"] or "Sueldo en las bases") + f" · ⏰ {o['cierre_txt']}"
                   + (" · Sin experiencia" if o["req"]["sin_experiencia"] else ""),
                   f"👉 {sitio.abs(o['path'])}", ""]
    lineas.append(f"Todas las de hoy: {sitio.abs('/nuevas/')}")
    whatsapp = "\n".join(lineas)

    facebook = []
    for d in departamentos:
        semana = [o for o in sitio.por_dep[d["slug"]] if o["dias"] is not None and 0 <= o["dias"] <= 7]
        if len(semana) < 3:
            continue
        top = sorted(destacadas(semana, 6, por_entidad=2), key=lambda o: (o["dias"], o["cargo_txt"]))
        lineas = [f"📍 Convocatorias del Estado en {d['nombre']} que cierran esta semana", ""]
        for o in top:
            lineas.append(f"✅ {o['cargo_txt']} · {o['entidad_txt']}"
                          + (f" · {o['sueldo_txt']}" if o["sueldo_txt"] else "") + f" · {o['cierre_txt'].lower()}")
        lineas += ["", f"Son {len(semana)} en total, con requisitos y enlace a las bases:",
                   sitio.abs(d["path"]), "", "Postular es gratis: nadie debe cobrarte por una plaza del Estado."]
        facebook.append({"nombre": d["nombre"], "n": len(semana), "texto": "\n".join(lineas)})
    facebook.sort(key=lambda f: -f["n"])
    escribir("/compartir/", "compartir.html", False, None, titulo="Textos para compartir",
             h1="Textos para compartir", descripcion="", whatsapp=whatsapp, facebook=facebook, ld=[])

    if sitio.por_anunciar:
        tg = [f"<b>🆕 {plural(len(sitio.por_anunciar), 'convocatoria nueva', 'convocatorias nuevas')} "
              f"en el Estado</b> ({hoy_txt})", ""]
        for o in destacadas(sitio.por_anunciar, TELEGRAM_MAX):
            datos = " · ".join(x for x in (o["sueldo_txt"], o["cierre_txt"].lower()) if x)
            tg.append(f"• <a href=\"{sitio.abs(o['path'])}\">{escapar_html(o['cargo_txt'])}</a> · "
                      f"{escapar_html(o['entidad_txt'])} ({escapar_html(o['dep_txt'])})" + (f" · {datos}" if datos else ""))
        tg += ["", f"👉 <a href=\"{sitio.abs('/nuevas/')}\">Ver todas las nuevas</a> · "
                   f"<a href=\"{sitio.abs('/por-vencer/')}\">Cierran pronto</a>"]
        sitio.telegram = {"mensaje": "\n".join(tg), "ids": [o["id"] for o in sitio.por_anunciar]}

    # Búsqueda (mejora progresiva con JS; sin JS muestra departamentos y temas)
    indice = [{"u": o["path"], "c": o["cargo_txt"], "e": o["entidad_txt"], "d": o["dep_slug"],
               "l": o["lugar_txt"], "s": o.get("sueldo") or 0, "f": o.get("fin") or "",
               "x": 1 if o["req"]["sin_experiencia"] else 0, "q": 1 if o["req"]["solo_secundaria"] else 0,
               "h": 1 if o["req"]["hasta_un_anio"] else 0,
               "r": o["req"]["frase"]}
              for o in sitio.vigentes]
    (out / "buscar.json").write_text(json.dumps(indice, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    escribir("/buscar/", "buscar.html", False, None, titulo="Buscar convocatorias", h1="Buscar convocatorias",
             descripcion="Busca convocatorias del Estado por cargo o entidad.", ld=[], migas=[("Inicio", "/"), ("Buscar", None)])

    # Páginas informativas
    es_guia = lambda p: p["slug"].startswith(("como-", "errores-", "hoja-"))  # noqa: E731
    guias_info = [dict(p, path=f"/{p['slug']}/", img=IMAGENES.get(f"/{p['slug']}/")) for p in INFO if es_guia(p)]
    for p in INFO:
        relacionadas = [g for g in guias_info if g["slug"] != p["slug"]][:3]
        escribir(f"/{p['slug']}/", f"info/{p['slug']}.html", p["indexable"], p["lastmod"],
                 despues=lambda h, p=p, rel=relacionadas: G.enriquecer(
                     h, es_guia=es_guia(p), fecha_txt=fecha_larga(p["lastmod"]), relacionadas=rel, url=sitio.url,
                     imagen=IMAGENES.get(f"/{p['slug']}/"), foto=foto(p["slug"]),
                     lateral=str(env.get_template("_toca.html").module.promo("guia", "lateral"))),
                 titulo=p["title"].format(anio=sitio.anio), h1=p["h1"], descripcion=p["desc"],
                 migas=[("Inicio", "/"), (p["h1"], None)], ld=[])

    # Cursos gratuitos con certificado, por tema, con cuántas ofertas vigentes lo piden
    cursos_lista = [(t, c) for t in temas_cursos for c in t["lista"]]
    proveedores = Counter(re.sub(r"\s*(y Promoción del Empleo|\(Capac[ií]ta-T\))", "", c["certifica"]).strip()
                          for _, c in cursos_lista if c.get("certifica"))
    if any(t.get("enap") for t in temas_cursos):
        proveedores["ENAP (SERVIR)"] += 1
    cursos_ld = {"@context": "https://schema.org", "@type": "ItemList",
                 "name": "Cursos gratis con certificado para postular al Estado",
                 "itemListElement": [
                     {"@type": "ListItem", "position": i + 1,
                      "item": {"@type": "Course", "name": c["titulo"], "url": c["url"],
                               "description": f"Curso gratuito y virtual de {t['nombre'].lower()}"
                                              + (f", {c['horas']} horas" if c.get("horas") else "")
                                              + f", con certificado de {c['certifica']}.",
                               "isAccessibleForFree": True, "inLanguage": "es",
                               "provider": {"@type": "Organization", "name": c["certifica"]}}}
                     for i, (t, c) in enumerate(cursos_lista)]}
    escribir("/cursos-gratis/", "cursos.html", True, sitio.catalogo_actualizado,
             titulo=f"Cursos gratis con certificado para postular al Estado ({sitio.anio})",
             h1="Cursos gratis con certificado para postular al Estado",
             descripcion="Cursos virtuales gratuitos y con certificado (Ministerio de Trabajo y SERVIR) para cumplir "
                         "lo que piden las convocatorias: Excel, Word, gestión pública, inglés y más.",
             temas_cursos=temas_cursos, pedidos=pedidos, enap_catalogo=C.ENAP_CATALOGO,
             cursos_total=len(cursos_lista), proveedores=proveedores.most_common(),
             mas_pedido=max([pedidos[t["slug"]] for t in temas_cursos] or [0]),
             fecha_catalogo=fecha_larga(sitio.catalogo_actualizado) if sitio.catalogo_actualizado else "",
             migas=[("Inicio", "/"), ("Cursos gratis", None)], ld=[sitio.breadcrumbs([("Inicio", "/"), ("Cursos gratis", None)]), cursos_ld])

    # 404 (GitHub Pages la sirve desde la raíz del proyecto)
    html = env.get_template("404.html").render(path="/404.html", canonical=sitio.abs("/404.html"), indexable=False, es_404=True,
                                               titulo="Página no encontrada", h1="Esta página no existe o ya cerró",
                                               descripcion="", ld=[])
    (out / "404.html").write_text(html, encoding="utf-8")

    # Estáticos
    static = HERE / "static"
    for f in static.rglob("*"):
        if f.is_file() and f.name not in HOJAS_CSS + SCRIPTS and not f.name.startswith("LEEME"):
            dest = out / f.relative_to(static)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
    (out / ".nojekyll").write_text("", encoding="utf-8")

    escribir_sitemaps(sitio, out)


# 30-dic-2026: listados que se reabren a Google, de a pocos (máximo 2 o 3 a la vez). Son los que tienen
# presentación escrita a mano. Ruta exacta: su paginación (/pagina/N/) y las fichas siguen con noindex.
ABIERTAS_A_GOOGLE = frozenset({"/convocatorias-minedu/", "/convocatorias-poder-judicial/"})


def para_google(path: str, plantilla: str) -> bool:
    """30-nov-2026: tras el castigo de Google a toca.pe (9-nov), Google solo indexa la portada, las guías
    (info/), la página de sueldos y ABIERTAS_A_GOOGLE. El resto lleva googlebot noindex: Bing y ChatGPT lo
    siguen viendo."""
    return (path == "/" or plantilla.startswith("info/") or plantilla == "sueldos.html"
            or path in ABIERTAS_A_GOOGLE)


def escribir_sitemaps(sitio: Sitio, out: Path) -> None:
    def urlset(paginas):
        filas = []
        for p in paginas:
            lm = f"<lastmod>{p['lastmod']}</lastmod>" if p.get("lastmod") else ""
            filas.append(f"<url><loc>{sitio.abs(p['path'])}</loc>{lm}</url>")
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                + "".join(filas) + "</urlset>\n")

    indexables = [p for p in sitio.paginas if p["indexable"] and "/pagina/" not in p["path"]]
    ofertas = [p for p in indexables if p["plantilla"] in ("oferta.html", "practica.html")]
    info = [p for p in indexables if para_google(p["path"], p["plantilla"])]
    listados = [p for p in indexables if p not in ofertas and p not in info]
    archivos = []  # (nombre, lastmod más reciente de sus URLs)

    def guardar(nombre, grupo, lista):
        (out / nombre).write_text(urlset(grupo), encoding="utf-8")
        lista.append((nombre, max((p["lastmod"] for p in grupo if p.get("lastmod")), default=None)))

    def indice(nombre, lista):
        (out / nombre).write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            + "".join(f"<sitemap><loc>{sitio.abs('/' + a)}</loc>" + (f"<lastmod>{lm}</lastmod>" if lm else "")
                      + "</sitemap>" for a, lm in lista)
            + "</sitemapindex>\n", encoding="utf-8")

    # 11-nov-2026: las fichas (googlebot noindex desde el 9-nov) salen del sitemap.xml que lee Google y
    # quedan en sitemap-fichas.xml, que no se enlaza en robots.txt: solo lo usa IndexNow (Bing/ChatGPT).
    fichas = []
    for i in range(0, max(1, len(ofertas)), 2000):
        guardar(f"sitemap-ofertas-{i // 2000 + 1}.xml", ofertas[i:i + 2000], fichas)
    # 30-nov-2026: los listados también salen del sitemap de Google (googlebot noindex); quedan para Bing.
    guardar("sitemap-listados.xml", listados, fichas)
    guardar("sitemap-info.xml", info, archivos)
    indice("sitemap.xml", archivos)
    indice("sitemap-fichas.xml", fichas)
    # robots.txt solo sirve en la raíz del host (dominio propio, no subcarpeta de github.io)
    if not sitio.base_path:
        (out / "robots.txt").write_text(
            f"User-agent: *\nAllow: /\n\nSitemap: {sitio.abs('/sitemap.xml')}\n", encoding="utf-8")
    (out / "llms.txt").write_text(llms_txt(sitio), encoding="utf-8")


def llms_txt(sitio: Sitio) -> str:
    """Guía para asistentes de IA (formato llmstxt.org): qué es el sitio y dónde está cada cosa."""
    a = sitio.abs
    temas = "\n".join(f"- [{t['nombre']}]({a(t['path'])}): {miles(len(t['ofertas']))} convocatorias"
                      for t in sitio.temas if t["indexable"])
    deps = ", ".join(f"[{n}]({a('/departamento/' + T.slug(n) + '/')})"
                     for n in sorted({o["dep_txt"] for o in sitio.vigentes}, key=T.slug))
    practicas_carreras = ", ".join(
        f"[{c['nombre']}]({a('/practicas/' + c['slug'] + '/')})" for c in T.CARRERAS
        if sum(1 for p in sitio.practicas if c["slug"] in p["carrera_slugs"]) >= UMBRAL_PRACTICAS) or "ninguna hoy"
    return f"""# Chamba al Toque

> Convocatorias de trabajo vigentes en el Estado peruano (CAS, 728, 276 y prácticas), tomadas de
> Talento Perú (SERVIR) y actualizadas dos veces al día. Hoy hay {miles(len(sitio.vigentes))} convocatorias
> vigentes en {miles(len(sitio.por_entidad))} entidades. Cada convocatoria tiene su propia página con sueldo,
> requisitos, fecha límite y el enlace oficial para postular. Postular es gratis: el sitio no cobra ni pide datos.
> Es una herramienta gratuita de {CREADOR["nombre"]} ({CREADOR["url"]}), {CREADOR["que"]}.

Cada página de convocatoria (/oferta/<cargo-entidad-N.°>/) empieza con un resumen de una línea
(cargo, entidad, lugar, sueldo, requisito principal y fecha límite) y trae datos estructurados
schema.org/JobPosting. El N.° es el número de la convocatoria en Talento Perú. Las convocatorias
cerradas siguen publicadas 30 días con un aviso de "cerrada".

## Buscar convocatorias
- [Portada]({a('/')}): últimas convocatorias publicadas
- [Buscador]({a('/buscar/')}): por cargo o entidad
- [Cierran pronto]({a('/por-vencer/')}): convocatorias que vencen en los próximos días
- [Prácticas]({a('/practicas/')}): prácticas preprofesionales y profesionales
  ([preprofesionales]({a('/practicas/preprofesionales/')}), [profesionales]({a('/practicas/profesionales/')}) y por carrera: {practicas_carreras})
- [Todas las entidades]({a('/entidad/')}) y [todos los departamentos]({a('/departamento/')})

## Por perfil
{temas}

## Por departamento
{deps}

## Guías y cursos
- [Cómo postular a un CAS, paso a paso]({a('/como-postular-cas/')})
- [Cómo leer las bases]({a('/como-leer-las-bases/')})
- [Hoja de vida documentada]({a('/hoja-de-vida-documentada/')})
- [Cómo postular a prácticas en el Estado]({a('/como-postular-a-practicas/')})
- [Errores al postular]({a('/errores-al-postular/')})
- [Sueldos en el Estado por carrera]({a('/sueldos-en-el-estado/')}): sueldo típico (mediana) de las convocatorias
  vigentes por carrera, perfil, régimen y departamento, recalculado cada día
- [Cursos gratis con certificado]({a('/cursos-gratis/')}): Ministerio de Trabajo (Capacíta-T) y ENAP-SERVIR,
  según lo que piden las convocatorias (Excel, Word, gestión pública, inglés y otros)

## Fuente y contacto
- Fuente oficial: [Talento Perú (SERVIR)]({FUENTE_URL})
- [Acerca de Chamba al Toque]({a('/acerca/')}) · Contacto: {CONTACTO}
"""


def verificar(sitio: Sitio, out: Path) -> list[str]:
    """Comprobaciones sobre el sitio generado (SEO_SPEC 3.6 y 10)."""
    problemas = []
    ofertas_vigentes = {sitio.abs(o["path"]) for o in sitio.vigentes + sitio.practicas}
    prohibidas = ["descubre", "sumérgete", "en un solo lugar", "experiencia única", "—"]
    titulos = Counter()
    for f in out.rglob("*.html"):
        html = f.read_text(encoding="utf-8")
        m = re.search(r'<link rel="canonical" href="([^"]+)"', html)
        canon = m.group(1) if m else ""
        if '"@type":"JobPosting"' in html and canon not in ofertas_vigentes:
            problemas.append(f"JobPosting fuera de una oferta vigente: {f}")
        t = re.search(r"<title>(.*?)</title>", html, re.S)
        if t and 'content="index' in html:
            titulos[t.group(1)] += 1
        texto = re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)).lower()
        for p in prohibidas:
            if p in texto:
                problemas.append(f"Frase prohibida '{p}' en {f.relative_to(out)}")
    dup = [t for t, n in titulos.items() if n > 1]
    if dup:
        print(f"aviso: {len(dup)} títulos repetidos entre páginas indexables (ej.: {dup[0][:80]})")
    return problemas


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--state", default=None, help="state.json (por defecto, junto a --data)")
    ap.add_argument("--base-url", default=BASE_URL)
    ap.add_argument("--hoy", help="fecha de construcción AAAA-MM-DD (pruebas)")
    args = ap.parse_args(argv)

    data = cargar_json(Path(args.data), {})
    state_path = Path(args.state) if args.state else Path(args.data).with_name("state.json")
    state = cargar_json(state_path, {})
    ahora = datetime.now(LIMA)
    hoy = date.fromisoformat(args.hoy) if args.hoy else ahora.date()

    T.cargar_correcciones(HERE.parent / "data" / "correcciones.csv")
    sitio = Sitio(data, state, args.base_url, hoy, ahora)

    previas = state.get("vigentes_ultima_publicacion") or 0
    if previas and len(sitio.vigentes) < previas * MIN_PROPORCION:
        print(f"ABORTADO: solo {len(sitio.vigentes)} ofertas frente a {previas} de la publicación anterior. "
              "Se conserva el sitio publicado.", file=sys.stderr)
        return 2
    if not sitio.vigentes:
        print("ABORTADO: no hay ofertas vigentes con detalle.", file=sys.stderr)
        return 2

    construir(sitio, Path(args.out))
    problemas = verificar(sitio, Path(args.out))
    for e in sitio.errores[:20]:
        print("aviso:", e)
    if problemas:
        for p in problemas[:30]:
            print("ERROR:", p, file=sys.stderr)
        return 1

    state["vigentes_ultima_publicacion"] = len(sitio.vigentes)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    aviso_tg = Path(args.data).with_name("telegram.json")  # lo lee herramientas/telegram.py
    if sitio.telegram:
        aviso_tg.write_text(json.dumps(sitio.telegram, ensure_ascii=False), encoding="utf-8")
    else:
        aviso_tg.unlink(missing_ok=True)
    faltan = [w for w, _ in T.SIN_DICCIONARIO.most_common(50)]
    (Path(args.data).parent / "palabras-sin-diccionario.txt").write_text("\n".join(faltan), encoding="utf-8")
    n_idx = sum(1 for p in sitio.paginas if p["indexable"])
    print(f"{len(sitio.vigentes)} ofertas vigentes · {sitio.descartadas} descartadas por datos rotos · "
          f"{len(sitio.cerradas)} cerradas · "
          f"{len(sitio.paginas)} páginas ({n_idx} indexables) · {sitio.sin_detalle} sin detalle aún")
    return 0


if __name__ == "__main__":
    sys.exit(main())
