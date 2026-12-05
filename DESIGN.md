# DESIGN.md: Chamba al Toque

Reglas de diseño del sitio. Léelas antes de tocar `site/static/estilos.css` o
las plantillas. El objetivo: que una persona entienda en 3 segundos qué
puesto es, cuánto pagan, hasta cuándo postula y qué piden, desde un celular
barato y con pocos datos.

## Paleta "Rojo y blanco" (tokens en `estilos.css`)

Rojo = marca y acción. Blanco = fondo. Neutros zinc para texto y bordes.
Los estados (éxito, aviso, error, info) tienen colores propios para no
confundirse con la marca. Todos los pares texto/fondo cumplen WCAG AA.

| Token | Claro | Oscuro | Uso |
|---|---|---|---|
| `--papel` / `--caja` | `#ffffff` | `#121214` / `#1b1b1f` | Fondo y tarjetas |
| `--tinta` | `#18181b` | `#f4f4f5` | Texto (16.7:1) |
| `--mute` | `#52525b` | `#a1a1aa` | Texto secundario (7.7:1) |
| `--linea` / `--linea-fuerte` | `#e4e4e7` / `#d4d4d8` | `#2e2e34` / `#3f3f46` | Bordes |
| `--pri` (rojo 600) | `#c8102e` | `#ff6b7a` | Marca, enlaces (5.9:1) |
| `--pri-hover` / `--pri-activo` | `#a50d26` / `#850b1f` | — | Hover y presionado |
| `--pri-suave` / `--pri-borde` | `#fff1f2` / `#fdbcc3` | — | Fondos y bordes de hover |
| `--boton` | `#c8102e` texto blanco | `#d6203a` | Botones de acción |
| `--dato` | `#166534` | `#4ade80` | El sueldo (verde = dinero) |
| `--aviso` / `--aviso-fondo` | `#92400e` / `#fef3c7` | | "Cierra en N días" (con ⏰) |
| `--ok` / `--ok-fondo` | `#15803d` / `#dcfce7` | | Confianza, requisitos simples |
| `--error` / `--error-fondo` | `#b91c1c` / `#fee2e2` | | Convocatoria cerrada |
| `--info` / `--info-fondo` | `#1e3a8a` / `#dbeafe` | | Cursos gratis, avisos de portal |
| `--foco` | `#1d4ed8` | `#93c5fd` | Anillo de foco (azul: se ve sobre rojo) |

Escala de espacio `--e1`…`--e7` (4, 8, 12, 16, 24, 32, 48 px). Radios
`--r-s` 6, `--r-m` 10, `--r-l` 14, `--r-pill`. Sombras `--sombra-s` (reposo)
y `--sombra-m` (hover y buscador).

Prohibido: crema con terracota, violetas, y usar el rojo para errores (el
error es `--error`, más oscuro y con caja propia).

## Tipografía y forma
- Pila del sistema, sin fuentes web. Jerarquía con peso (800–900) y tamaño.
- Títulos de sección con una barra roja de 5 px a la izquierda.
- Números tabulares en sueldos, fechas y conteos. `text-wrap: balance` en títulos.
- Tarjetas con esquinas de 14 px; botones y campos de 10 px; atajos y chips en píldora.
- Un solo botón primario: rojo lleno con texto blanco, hover y presionado más oscuros.

## Componentes
- **Tarjeta:** entidad (gris) → cargo (negrita) → sueldo grande → lugar y cierre → una frase de requisitos → "Ver convocatoria". Toda la tarjeta es un solo enlace (`::after` absoluto), sin botones duplicados.
- **Urgencia:** "Cierra hoy/mañana/en N días" en píldora ámbar con ⏰. Se distingue por la forma y el ícono, no solo por el color.
- **Campo vacío ≠ "no pide".** Si la fuente trae "-" o ".", se muestra "No indicada en la convocatoria".

## Interacción y accesibilidad (Web Interface Guidelines de Vercel)
- Áreas táctiles de al menos 44 px, foco visible y enlace "Saltar al contenido".
- `touch-action: manipulation`, y `color-scheme` y `theme-color` coherentes con el tema.
- El estado de la búsqueda (`q`, `d`, `exp`, `sec`, `sueldo`) vive en la URL.
- Placeholders con un ejemplo y "…". Nada de pop-ups ni anuncios que tapen la oferta.
- CSS en línea de 25 KB minificado como máximo (unos 6 KB con gzip). Sin JS obligatorio, salvo en /buscar/.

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
