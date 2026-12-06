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

## v14: cabecera cápsula
- La cabecera es una cápsula flotante (bordes redondeados, vidrio esmerilado, sombra) que se queda arriba al bajar.
- Computadora: menú como grupo segmentado; la página actual es una pastilla blanca con texto rojo. Buscador y "Cursos gratis" en forma de píldora.
- Celular/tablet: cápsula con lupa y botón de menú rojo que se convierte en X. El menú lateral es un panel flotante redondeado con cabecera roja e íconos por sección (diccionario ICONOS en base.html).

## v15: revisión completa y rendimiento
- La hoja de estilos y el JS de interfaz ya no van en línea en cada página: build.py los publica como `estilos.<hash>.css` e `interfaz.<hash>.js` (el JS vive en `site/static/interfaz.js`). Cada página pasó de ~23 KB a ~7 KB con gzip (el original pesaba ~9 KB).
- Arreglado el minificador: ya no borraba el espacio antes de ":" (rompía selectores como `.cab :focus-visible`).
- Revalidado: mismas páginas que el original (+ /convocatorias/), 0 enlaces rotos, mismos datos estructurados, búsqueda y filtros idénticos, sin errores de JS, sin desborde de 360 a 1440 px, también en subcarpeta de GitHub Pages.

## v16: pie nuevo y configuración propia
- Pie reestructurado (`<footer class="pz">` en base.html, estilos `.pz-*`): franja con colores de la bandera, llamado rojo "Que no se te pase la fecha", columna de marca con sellos (datos SERVIR, gratis, actualizado), Guías, Explorar, departamentos como fichas y barra legal. En celular las listas son acordeones.
- Se borraron los estilos del pie anterior (`.pie-*`).
- AdSense y GoatCounter ya no traen las cuentas del dueño original: se activan solo con las variables `CHAMBA_ADSENSE` y `CHAMBA_GOATCOUNTER` (y `CHAMBA_CONTACTO` para el correo). En GitHub: Settings → Secrets and variables → Actions → Variables.

## v17: guías y páginas informativas modernas
- Las plantillas de `site/templates/info/` siguen siendo HTML simple (h1, p, h2, listas). Al generar, `site/guias.py` (función `enriquecer`) les da forma de guía sin cambiar el texto ni los enlaces:
  - encabezado con etiqueta ("Guía para postular" o "Información"), resumen, minutos de lectura, fecha y número de pasos;
  - índice "En esta guía/página" fijo a la derecha en computadora (resalta la sección que estás leyendo) y plegable en celular;
  - barra de progreso de lectura arriba;
  - los h2 "1. …" se vuelven tarjetas de paso numeradas (el número sigue en el h2 para Google);
  - h2 con "cuidado", "estafa", "cobros"… se vuelven recuadro de alerta; "Antes de postular, pregúntate" se vuelve lista de control;
  - listas `<li><strong>Título:</strong> texto` se vuelven tarjetas con check;
  - al final de las guías: "Sigue aprendiendo" (3 guías) y un buscador rojo.
- Para escribir una guía nueva basta seguir ese patrón en la plantilla; las palabras clave están en `ALERTA` y `CONTROL` de guias.py. Estilos: `.g-*` en estilos.css.

## v18: imágenes y desplazamiento suave
- Ilustraciones propias en `site/static/img/ilustraciones/` (SVG de 3 a 4 KB, se adaptan solas al modo oscuro). Se generan con `herramientas/generar_ilustraciones.py`.
- Dónde aparecen: encabezado de cada guía y de Cursos gratis, tarjetas "Guías para postular" de la portada, tarjetas "Sigue aprendiendo", bloque "¿Qué es Chamba al Toque?", página 404 y búsqueda sin resultados.
- Para cambiar una por una foto: guárdala en `site/static/img/` y cambia la ruta en el diccionario `IMAGENES` de `site/build.py` (recomendado 960×600, proporción 8:5, .webp o .jpg de menos de 120 KB). Borrar la línea quita la imagen sin romper nada.
- Cursos gratis ahora usa el mismo diseño de guía (encabezado, índice "Temas"); los enlaces `#tema` de la portada siguen funcionando.
- Rueda del mouse con desplazamiento suave (`interfaz.js`, valor `SUAVIDAD`): solo con mouse en computadora, no en celular ni panel táctil, respeta "reducir movimiento" y no interfiere con el desplegable ni el menú lateral. Los enlaces internos y "volver arriba" también se desplazan suave.

## v19: espacios para tus fotos
- Las ilustraciones de v18 se mantienen. Además hay espacios vacíos para fotos propias: se activan solos al guardar el archivo en `site/static/img/fotos/` con el nombre del espacio. Sin archivo no se muestra nada.
- Espacios: `portada-heroe` (fondo del rojo de la portada), `portada-banner`, `departamento-<slug>` (cabecera del departamento y su tarjeta en la portada), cualquier listado por su dirección (`practicas`, `convocatorias-essalud`…), `logo-<página de entidad>` y `<guía>` (foto dentro de la guía). Lista y medidas: `site/static/img/fotos/LEEME.txt`.
- Ver dónde va cada uno: `CHAMBA_VER_ESPACIOS=1 python site/build.py …` dibuja recuadros rayados con el nombre y la medida.
- Código: función `foto()` en build.py y macro `espacio()` en `templates/_foto.html`; estilos al final de estilos.css (bloque v19).

## v20: crédito a toca.pe
- Chamba al Toque se presenta como herramienta gratuita de toca.pe, de forma discreta: franja en el pie (marca toca.pe, otras herramientas y "¿Necesitas una web?"), línea en el menú lateral, "hecho en Perú por toca.pe" en la barra legal, sección "Quién lo hace" en /acerca/, `creator`/`parentOrganization` en los datos estructurados, `meta author` y llms.txt.
- Todo sale de `CREADOR` y `OTRAS_HERRAMIENTAS` en build.py. Los enlaces llevan `utm_source=chambearhoy` (y `utm_campaign` = pie, menu, legal o acerca) para medir en la analítica de toca.pe cuántos llegan desde aquí.

## v21: toca.pe más visible
- `templates/_toca.html`, macro `promo(lugar, tipo)`: bloque grande oscuro con naranja de toca.pe en la portada (después de las guías: servicios, otras herramientas, "Cotiza gratis"), franja compacta en cada oferta, práctica y listado, y tarjeta bajo el índice de las guías. En la franja superior: "Hecho por toca.pe".
- Textos, servicios y enlaces en `CREADOR` de build.py; cada bloque manda su `utm_campaign` (portada, oferta, practica, listado, guia, franja, pie, menu, legal, acerca).

## v22: sin video y pasada general de diseño
- Se quitó el video de YouTube de "Cómo postular a un CAS" (y su imagen, su mención en las ofertas y en Privacidad).
- Ofertas: encabezado en tarjeta; en computadora, panel fijo a la derecha con sueldo, fecha, lugar y "Ver convocatoria y postular" mientras se leen los requisitos; requisitos como tarjetas; pasos numerados en rojo.
- Listados: encabezado en tarjeta con franja, sueldo típico en verde, "Actualizado" con punto vivo, "Cierran esta semana" como filas con hover.
- Efectos (interfaz.js, todo decorativo y respeta "reducir movimiento"): luz que sigue al mouse en tarjetas, secciones que aparecen al bajar, cifras de "Hoy en el Estado" que cuentan, subrayado animado en enlaces.

## v23: datos de relleno y revisión de fallas
- Algunas entidades llenan campos en Talento Perú solo por llenar ("HHH", "SSSS", "xxx", "---", "prueba"). `textos.relleno()` los detecta y `_vacio()` los trata como dato no indicado: no se muestran y nunca se leen como "no exige" (una experiencia "SSSS" sale "No indicada; revisa las bases", no "Sin experiencia").
- Prácticas: se quitan las carreras, conocimientos, actividades y formación de relleno, y la página avisa qué no detalla el aviso para que la persona revise la convocatoria completa.
- Datos cortos de relleno (convocatoria, departamento, provincia, modo, condición, régimen) se limpian al leer los datos (`sin_relleno()` en build.py): ya no se crean páginas como /departamento/hhh/.
- Probado con ~600 registros con campos vacíos, nulos o de relleno: el sitio se genera sin errores y sin texto basura. El orden de ofertas ya no falla si un N.° no es numérico.

## v24: cabecera de ancho completo, scroll progresivo y pantalla de entrada
- La página ya no "baja un poco" al recargar. Causas: la animación de entrada de `main` usaba `translateY(6px)` (el navegador restauraba la posición 6 px más abajo) y `scroll-behavior:smooth` animaba la restauración. Ahora la entrada es solo de opacidad y el desplazamiento suave de anclas se activa después de cargar (`html.suave`). La cabecera tiene alto fijo para que nada salte al bajar.
- Cabecera de ancho completo (se dejó la cápsula de v14): barra blanca translúcida con desenfoque, contenido alineado con la página, menú con subrayado rojo animado en la sección actual y fondo suave al pasar el mouse, sombra al bajar y una barra roja de avance de lectura en el borde inferior (`.cab-avance`, `--avance`).
- Rueda del mouse: desplazamiento progresivo con inercia (`SUAVIDAD` en interfaz.js; más bajo = más largo), igual de suave a 60/120/144 Hz. Se corta si la persona usa el teclado, la barra o un enlace.
- Pantalla de entrada (`.intro-velo` en base.html): logo con anillo girando, barra de carga y lema. Sale al abrir el sitio y al recargar, no en cada clic (ahí sigue el cargador de v12); dura ~1 s, nunca más de 3 s aunque falle el JS, y no aparece con "reducir movimiento".

## v25: cursos gratis con diseño de catálogo
- /cursos-gratis/ deja de ser una guía de texto (ya no pasa por guias.py) y usa su propia plantilla (`templates/cursos.html`, clases `.cu-*`): cabecera con cifras (cursos, temas, S/ 0, 100% en línea), certificado dibujado y quién certifica; aviso de horas mínimas; temas con ícono y cuántas convocatorias los piden (fijos a la izquierda en computadora, deslizables en celular, se marca el tema que se está viendo); cada curso es una tarjeta clicable con entidad, horas, "Con certificado" e inscripción; SIAF/SIGA como aviso oscuro.
- Se mantienen los textos, los enlaces y las anclas de cada tema (#excel, #word…) que usan la portada y las ofertas.
- SEO: JSON-LD `ItemList` de `Course` (gratis, en español, con quién certifica) y migas.
- Íconos por tema en `ICONO_TEMA` al inicio de cursos.html; un tema nuevo sin ícono usa el de libro.
