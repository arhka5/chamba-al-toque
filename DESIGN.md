# DESIGN.md: Chamba al Toque

Reglas de diseño del sitio. Léelas antes de tocar `site/static/estilos.css` o
las plantillas. El objetivo: que una persona entienda en 3 segundos qué
puesto es, cuánto pagan, hasta cuándo postula y qué piden, desde un celular
barato y con pocos datos.


## Cómo modificar el diseño (guía rápida)

| Quiero cambiar… | Dónde |
|---|---|
| El color principal, los grises, los colores de estado | `site/static/tema.css` (variables `--azul-*`, `--pri`, `--boton`, etc.) y `theme-color` en `templates/base.html` |
| La fuente | `--f` y el `@font-face` en `site/static/tema.css` (el archivo va en `site/static/fuentes/`) |
| Esquinas, sombras, espacios | `--r-*`, `--sombra-*`, `--e1`…`--e8` en `tema.css` |
| El modo oscuro | el bloque `@media(prefers-color-scheme:dark)` de `tema.css` |
| El logo | `templates/_logo.html` (sus colores: `--logo-fondo` y `--logo-trazo` en `tema.css`) |
| El menú, las guías del pie, los enlaces legales | las listas `MENU`, `GUIAS` y `LEGALES` al inicio de `templates/base.html` |
| La portada (orden de secciones, textos) | `templates/portada.html` (cada sección es un `<section class="bloque">`) |
| La tarjeta de oferta | `templates/_tarjeta.html` y la sección "Tarjeta de oferta" de `estilos.css` |
| Un componente | `site/static/estilos.css`, ordenado por secciones (índice al inicio del archivo) |

El build junta `tema.css` + `estilos.css`, los minifica y los pone en línea en
cada página. Después de un cambio: `python site/build.py --data … --out public`
y revisa con `herramientas/mirar.py`.

## SEO (qué hace el sitio)
- Título, descripción, `canonical`, Open Graph y Twitter Card en cada página; `lang="es-PE"`.
- Datos estructurados: `JobPosting` en cada oferta, `BreadcrumbList`, `WebSite` con `SearchAction` y `Organization` con logo.
- Sitemaps con `lastmod` real, `robots.txt`, `llms.txt` e IndexNow (Bing/ChatGPT).
- Velocidad: CSS en línea, fuente propia de 27 KB precargada (sin pedir nada a Google Fonts), sin JS obligatorio, imágenes con medidas.
- `site.webmanifest` para que el sitio pueda instalarse en el celular.
- Decisión vigente: Google solo indexa portada, guías y sueldos (ver `para_google()` en `build.py`).

## Paleta "Rojo sutil" (v6, tokens en `site/static/tema.css`)

Rojo como **acento**, no como fondo: botones, enlaces, menú activo, logo, la
palabra destacada del título y pequeños puntos. Las superficies grandes son
blancas o gris muy claro; el pie es pizarra oscura. Verde solo para el sueldo y
ámbar solo para la urgencia. Contraste WCAG AA en todo texto.

| Token | Valor | Uso |
|---|---|---|
| `--marca-600` (`--boton`) | `#c8102e` | Botones y logo (5.9:1 con blanco) |
| `--marca-700` (`--pri`) | `#a50d26` | Enlaces y textos de marca (7.8:1) |
| `--marca-800` / `--marca-900` | `#850b1f` / `#6b0a1a` | Hover y presionado |
| `--marca-50` / `--marca-200` | `#fef2f2` / `#fecaca` | Fondos suaves (menú activo, halo del héroe) |
| `--tinta` / `--mute` | `#0f172a` / `#475569` | Texto |
| `--linea` / `--suave` | `#e2e8f0` / `#f8fafc` | Bordes y fondos de apoyo |
| `--oscuro` | `#0f172a` | Franja superior y pie |
| `--dato` | `#047857` | Sueldo |
| `--aviso` / `--aviso-fondo` | `#92400e` / `#fffbeb` | "Cierra en N días" |
| `--info` | `#1e3a8a` | Avisos informativos (cursos, portal) |
| `--foco` | `#2563eb` | Anillo de foco azul: se distingue del rojo |

## Tipografía y forma
- Una sola familia: **Plus Jakarta Sans** 400–800 (Google Fonts, `display=swap`, respaldo del sistema).
- Títulos en 800 con interletraje negativo; botones y menú en oración (sin mayúsculas forzadas).
- Esquinas de 8 a 16 px, bordes de 1 px, sombras suaves y difusas. Píldoras para filtros, atajos y etiquetas.
- Héroe claro con fondo de puntos y halos de color muy suaves; el buscador y el panel flotan con sombra.

## Estructura de la portada
Héroe claro en dos columnas (texto + buscador + "Lo más buscado" | panel blanco
"Hoy en el Estado" con cifras) → tres tarjetas de ventajas montadas sobre el
borde → últimas convocatorias → "Explora" (carrera, entidades, cursos) →
guías numeradas → departamentos → entidades con más plazas → "¿Qué es Chamba
al Toque?". Cada sección abre con ceja + título y, a la derecha, "Ver todo".

## Cabecera y pie: iguales en todas las páginas
- Viven solo en `base.html`. Ninguna plantilla los cambia según la ruta (lo único que cambia es qué enlace del menú lleva `aria-current`).
- Cabecera: franja oscura (actualización) + barra blanca translúcida fija en escritorio con marca, menú, buscador y botón "Cursos gratis". En celular no queda fija y el menú se desliza de lado.
- Pie: tarjeta azul "postula a tiempo" que monta sobre el pie oscuro + 4 columnas (marca, guías, explorar, departamentos) + barra legal.

## Componentes
- **Tarjeta:** entidad (gris) → cargo (negrita) → sueldo grande → lugar y cierre → una frase de requisitos → "Ver convocatoria". Toda la tarjeta es un solo enlace (`::after` absoluto), sin botones duplicados.
- **Urgencia:** "Cierra hoy/mañana/en N días" en píldora ámbar con ⏰. Se distingue por la forma y el ícono, no solo por el color.
- **Campo vacío ≠ "no pide".** Si la fuente trae "-" o ".", se muestra "No indicada en la convocatoria".

## Interacción y accesibilidad (Web Interface Guidelines de Vercel)
- Áreas táctiles de al menos 44 px, foco visible y enlace "Saltar al contenido".
- `touch-action: manipulation`, y `color-scheme` y `theme-color` coherentes con el tema.
- El estado de la búsqueda (`q`, `d`, `exp`, `sec`, `sueldo`) vive en la URL.
- Placeholders con un ejemplo y "…". Nada de pop-ups ni anuncios que tapen la oferta.
- CSS en línea de 36 KB minificado como máximo (unos 8 KB con gzip). Sin JS obligatorio, salvo en /buscar/.

## Cómo revisar un cambio (los "ojos")

```sh
.venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python site/build.py --data out/ofertas.json --out public-prev --base-url http://127.0.0.1:8795
.venv/Scripts/python -m http.server 8795 --directory public-prev
.venv/Scripts/python herramientas/mirar.py http://127.0.0.1:8795 / /departamento/cusco/ "/buscar/?q=chofer"
.venv/Scripts/python herramientas/mirar.py http://127.0.0.1:8795 / --oscuro
```

`mirar.py` toma capturas en 390, 768 y 1440 px y avisa de scroll horizontal,
áreas táctiles chicas, imágenes sin medidas y errores de consola. Hay que
mirar las capturas, corregir los 3 peores problemas y repetir (máximo 3 rondas).

## Paginador (v8)
- Un solo paginador para todo el sitio: `site/templates/_paginador.html` (macro `paginador(pagina, paginas, base, total, por_pagina)`).
- La portada muestra la página 1 de `/convocatorias/` (todas las vigentes, 12 por página: `TODAS_POR_PAGINA` en `build.py`) y debajo el paginador que lleva a `/convocatorias/pagina/N/`.
- Colores del paginador: `--pag-actual` y `--sobre-pag-actual` en `tema.css`.
- En móvil (<600px) las tarjetas son compactas: sin la fila "Ver convocatoria" (toda la tarjeta es enlace) y requisito en 1 línea.
- Validado sin desborde horizontal en 360, 390, 768, 1024 y 1440 px.

## Revisión v9 (validación completa)
- Comparado contra el original página por página: mismas 142 páginas (+5 de `/convocatorias/`), mismo JSON-LD (ampliado en portada), mismos scripts (anuncios, GoatCounter, buscador, compartir), mismos formularios y 0 enlaces internos rotos.
- Lo único que se retiró a propósito: la barra de búsqueda flotante con JS de la portada (ahora el buscador está en la cabecera; en portada y /buscar/ se oculta en móvil para no duplicarlo).
- Menú móvil: al cargar se desliza solo hasta la sección actual (script en línea de 1 línea en base.html).

## Móvil (v10)
- Pie: Guías, Explorar y Departamentos son acordeones (`<details class="pie-acordeon">`) plegados en móvil; abiertos sin JS y en pantallas ≥600px.
- Guías de la portada: filas compactas con número y flecha en móvil.
- Botón flotante "Volver arriba" (`.arriba`), se sube sobre la barra "Postular" en la página de oferta.
- "Más trabajos" en la oferta: fichas táctiles (`.mas-chips`) en vez de enlaces separados por "·".
- Todos los objetivos táctiles ≥44px; campos a 16px para que iOS no haga zoom; respuesta visual al tocar tarjetas.

## v12: desplegable, hover y cargador
- `site/templates/_interfaz.html`: desplegable propio para `<select data-desplegable>` (filtro escribiendo, flechas, Enter, Esc; en móvil hoja inferior). El `<select>` nativo sigue oculto y es el que se envía, así que sin JS todo funciona igual.
- Cargador al navegar: barra superior roja y, si tarda más de 350 ms, la diana del logo con ondas. Respeta `prefers-reduced-motion`.
- Hover solo en dispositivos con puntero: tarjetas que se elevan con línea roja, brillo en botones rojos, subrayado animado en el menú.
- Cabecera y pie: verificado que son idénticos en las 147 páginas.

## v13: menú lateral
- En celular y tablet (<1080px) la cabecera es una sola fila: logo, lupa (solo <760px) y botón ☰. El menú (`.cajon` en base.html) se abre desde la derecha con buscador, secciones, guías y departamentos plegables y datos del sitio. Esc, tocar el fondo o la X lo cierran; el foco queda dentro mientras está abierto.
- La cabecera se oculta al bajar y reaparece al subir (solo <1080px).
- Sin JavaScript se mantiene el menú horizontal anterior (clase `js` en <html>).
