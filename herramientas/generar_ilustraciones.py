"""Genera las ilustraciones SVG de site/static/img/ilustraciones/ (colores de la marca, modo oscuro incluido).
Uso: python herramientas/generar_ilustraciones.py"""
import os
OUT=str(__import__("pathlib").Path(__file__).resolve().parent.parent / "site/static/img/ilustraciones") + "/"
CSS=(".bg{fill:#fdeef0}.bg2{fill:#f1f5f9}.c{fill:#fff;stroke:#e2e8f0;stroke-width:2}.t{fill:#cbd5e1}.t2{fill:#e2e8f0}"
".k{fill:#0f172a}.ks{stroke:#0f172a}.r{fill:#c8102e}.rs{stroke:#c8102e}.rl{fill:#fbd5da}.g{fill:#10b981}.gl{fill:#d1fae5}"
".y{fill:#f59e0b}.yl{fill:#fef3c7}.w{fill:#fff}.wk{fill:#fff}.cb{stroke:#fbd5da}.ws{stroke:#fff}.sh{fill:#0f172a;opacity:.07}.n{fill:none}.d{fill:#c8102e;opacity:.18}"
"text{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;font-weight:800}"
"@media(prefers-color-scheme:dark){.bg{fill:#2a1416}.bg2{fill:#16213a}.c{fill:#111a2e;stroke:#2c3a5a}.t{fill:#334155}.t2{fill:#1f2a44}"
".k{fill:#e2e8f0}.ks{stroke:#e2e8f0}.r{fill:#e11d48}.rs{stroke:#f87171}.rl{fill:#5c1a22}.gl{fill:#06281f}.yl{fill:#2a1f05}.sh{opacity:.35;fill:#000}.wk{fill:#0f172a}.cb{stroke:#5c1a22}.d{fill:#f87171;opacity:.25}}")
def svg(nombre, titulo, cuerpo):
    s=(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 300" role="img" aria-labelledby="t">'
       f'<title id="t">{titulo}</title><style>{CSS}</style>'
       '<path class="bg" d="M52 160c-6-74 58-128 160-130 96-2 214 22 222 112 8 88-74 138-196 136C122 276 58 236 52 160z"/>'
       + puntos() + cuerpo + '</svg>')
    open(OUT+nombre+".svg","w").write(svg_min(s))
def svg_min(s): return " ".join(s.split())
def puntos(x=396,y=34):
    return "".join(f'<circle class="d" cx="{x+i*12}" cy="{y+j*12}" r="2"/>' for i in range(5) for j in range(4))
def lineas(x,y,anchos,clase="t",h=8,paso=16):
    return "".join(f'<rect class="{clase}" x="{x}" y="{y+i*paso}" width="{w}" height="{h}" rx="4"/>' for i,w in enumerate(anchos))
def tarjeta(x,y,w,h,rx=14):
    return f'<rect class="sh" x="{x+6}" y="{y+10}" width="{w}" height="{h}" rx="{rx}"/><rect class="c" x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/>'
def check(cx,cy,r=20,clase="g"):
    s=r/20
    return (f'<circle class="{clase}" cx="{cx}" cy="{cy}" r="{r}"/><path class="n ws" stroke-width="{4*s:.1f}" stroke-linecap="round" stroke-linejoin="round" '
            f'd="M{cx-8*s:.1f} {cy+0.5*s:.1f}l{5.5*s:.1f} {5.5*s:.1f} {10.5*s:.1f}-{11*s:.1f}"/>')
def calendario(x,y,w=74,h=70):
    s=tarjeta(x,y,w,h,12)+f'<path class="r" d="M{x} {y+12}a12 12 0 0 1 12-12h{w-24}a12 12 0 0 1 12 12v8H{x}z"/>'
    s+=f'<rect class="k" x="{x+16}" y="{y-6}" width="6" height="14" rx="3"/><rect class="k" x="{x+w-22}" y="{y-6}" width="6" height="14" rx="3"/>'
    for i in range(3):
        for j in range(2):
            cl="r" if (i,j)==(1,1) else "t"
            s+=f'<rect class="{cl}" x="{x+12+i*19}" y="{y+30+j*17}" width="12" height="10" rx="3"/>'
    return s
def lupa(cx,cy,r=40):
    return (f'<path class="n ks" stroke-width="14" stroke-linecap="round" d="M{cx+r*0.72:.0f} {cy+r*0.72:.0f}l{r*0.75:.0f} {r*0.75:.0f}"/>'
            f'<circle class="c" style="fill-opacity:.55" cx="{cx}" cy="{cy}" r="{r}"/><circle class="n ks" stroke-width="10" cx="{cx}" cy="{cy}" r="{r}"/>'
            f'<path class="n ws" stroke-width="5" stroke-linecap="round" opacity=".9" d="M{cx-r*0.55:.0f} {cy-r*0.1:.0f}a{r*0.55:.0f} {r*0.55:.0f} 0 0 1 {r*0.45:.0f}-{r*0.45:.0f}"/>')
def chispa(x,y,s=1,clase="y"):
    return f'<path class="{clase}" transform="translate({x} {y}) scale({s})" d="M0-12C2-3 3-2 12 0 3 2 2 3 0 12-2 3-3 2-12 0-3-2-2-3 0-12z"/>'

# 1. Cómo leer las bases: documento + lupa sobre lo importante
c = tarjeta(150,36,176,222)
c += '<rect class="r" x="170" y="58" width="74" height="10" rx="5"/>' + lineas(170,84,[136,112,124])
c += '<rect class="rl" x="162" y="134" width="152" height="50" rx="10"/>' + lineas(176,146,[118,86],"r")
c += lineas(170,198,[124,104,70])
c += lupa(318,166,40) + check(124,92,22) + calendario(78,176) + chispa(372,92,1.1) + chispa(118,52,.7,"r")
svg("como-leer-las-bases","Documento de bases con una lupa sobre los requisitos",c)

# 2. Cómo postular a un CAS: ficha de convocatoria con pasos
c = tarjeta(140,46,206,204)
c += '<rect class="r" x="160" y="66" width="40" height="40" rx="10"/><text x="180" y="92" text-anchor="middle" font-size="14" class="w">CAS</text>'
c += lineas(212,70,[110,76])
c += '<rect class="gl" x="160" y="122" width="112" height="30" rx="15"/><text x="174" y="142" font-size="15" class="g">S/ 2 500</text>'
c += lineas(160,166,[166,140,152])
c += '<rect class="r" x="160" y="212" width="166" height="24" rx="12"/><rect class="w" x="214" y="221" width="58" height="6" rx="3"/>'
for i,(x,y) in enumerate([(92,82),(76,148),(92,214)]):
    cl = "g" if i < 2 else "r"
    c += f'<circle class="{cl}" cx="{x}" cy="{y}" r="17"/>' if i==2 else check(x,y,17)
c += '<text x="92" y="220" text-anchor="middle" font-size="16" class="w">3</text>'
c += '<path class="n rs" stroke-width="3" stroke-dasharray="2 8" stroke-linecap="round" d="M92 100c-14 14-16 28-16 30M76 166c0 14 8 26 16 30"/>'
c += calendario(354,70) + chispa(392,196,1.2) + chispa(130,32,.7,"r")
svg("como-postular-cas","Ficha de una convocatoria CAS con los pasos para postular",c)

# 3. Hoja de vida documentada: CV + certificados + sello
c = '<g transform="rotate(-8 300 150)">' + tarjeta(250,70,150,110,12) + '<circle class="r" cx="372" cy="150" r="14"/><path class="r" d="M364 160l-6 22 14-8 14 8-6-22z"/>' + lineas(266,92,[100,80,60],"t") + '</g>'
c += '<g transform="rotate(6 300 150)">' + tarjeta(262,104,140,100,12) + '<circle class="y" cx="374" cy="178" r="13"/>' + lineas(278,124,[96,72,84]) + '</g>'
c += tarjeta(112,40,170,222)
c += '<circle class="rl" cx="152" cy="84" r="24"/><circle class="r" cx="152" cy="78" r="9"/><path class="r" d="M136 100a16 14 0 0 1 32 0z"/>'
c += lineas(186,70,[76,54]) + '<rect class="r" x="132" y="126" width="54" height="8" rx="4"/>' + lineas(132,144,[128,110,120])
c += '<rect class="r" x="132" y="198" width="54" height="8" rx="4"/>' + lineas(132,216,[118,94])
c += '<path class="n ks" stroke-width="5" stroke-linecap="round" d="M262 30v40a12 12 0 0 1-24 0V36a7 7 0 0 1 14 0v32"/>'
c += check(272,246,26) + chispa(88,206,1) + chispa(420,240,.8,"r")
svg("hoja-de-vida-documentada","Hoja de vida con certificados adjuntos y un sello de aprobado",c)

# 4. Errores al postular: documento con error, alerta y reloj
c = tarjeta(146,40,180,220)
c += '<rect class="k" x="166" y="62" width="80" height="10" rx="5"/>' + lineas(166,88,[138,114])
c += '<rect class="rl" x="158" y="124" width="156" height="34" rx="9"/><rect class="r" x="172" y="137" width="96" height="8" rx="4"/>'
c += '<path class="n rs" stroke-width="3" stroke-linecap="round" d="M166 141h128"/>'
c += lineas(166,174,[132,120,90,110])
c += '<circle class="r" cx="326" cy="52" r="24"/><path class="n ws" stroke-width="5" stroke-linecap="round" d="M317 43l18 18M335 43l-18 18"/>'
c += '<path class="y" d="M110 162l38 66H72z" stroke="#f59e0b" stroke-width="10" stroke-linejoin="round"/><rect class="w" x="106" y="182" width="8" height="22" rx="4"/><circle class="w" cx="110" cy="214" r="5"/>'
c += '<circle class="c" cx="366" cy="200" r="38"/><circle class="n ks" stroke-width="6" cx="366" cy="200" r="38"/><path class="n rs" stroke-width="6" stroke-linecap="round" d="M366 178v22l14 10"/>'
c += chispa(96,70,.8,"r") + chispa(414,110,1)
svg("errores-al-postular","Documento con un error marcado, una alerta y un reloj",c)

# 5. Prácticas: laptop + birrete
c = '<rect class="sh" x="122" y="118" width="250" height="150" rx="14"/>'
c += '<rect class="c" x="134" y="96" width="212" height="140" rx="12"/><rect class="r" x="134" y="96" width="212" height="26" rx="12"/><rect class="r" x="134" y="110" width="212" height="12"/>'
c += '<circle class="w" cx="150" cy="109" r="4"/><circle class="w" cx="163" cy="109" r="4"/>'
c += lineas(154,138,[110,150,130],"t") + '<rect class="gl" x="154" y="190" width="80" height="26" rx="13"/><text x="194" y="208" text-anchor="middle" font-size="13" class="g">Prácticas</text>'
c += '<path class="k" d="M112 236h256l-14 22H126z"/>'
c += '<path class="k" d="M240 30l92 36-92 36-92-36z"/><path class="k" d="M196 84v26c0 12 88 12 88 0V84l-44 18z"/><path class="n rs" stroke-width="4" stroke-linecap="round" d="M320 72v36"/><circle class="r" cx="320" cy="112" r="7"/>'
c += check(372,176,22) + chispa(104,120,1) + chispa(404,236,.8,"r")
svg("como-postular-a-practicas","Laptop con una oferta de prácticas y un birrete",c)

# 6. Entidades públicas (portada, ¿Qué es?)
c = '<path class="r" d="M240 46l118 52H122z"/><rect class="r" x="130" y="98" width="220" height="12" rx="3"/>'
c += "".join(f'<rect class="c" x="{x}" y="118" width="26" height="104" rx="5"/>' for x in (146,196,258,308))
c += '<rect class="k" x="118" y="222" width="244" height="14" rx="4"/><rect class="k" x="104" y="240" width="272" height="14" rx="4"/>'
c += '<circle class="w" cx="240" cy="80" r="9"/>'
c += tarjeta(40,130,96,62,10) + '<rect class="r" x="52" y="142" width="18" height="18" rx="5"/>' + lineas(76,144,[48,32]) + '<rect class="gl" x="52" y="168" width="58" height="14" rx="7"/>'
c += tarjeta(352,140,96,62,10) + '<rect class="y" x="364" y="152" width="18" height="18" rx="5"/>' + lineas(388,154,[48,32]) + '<rect class="gl" x="364" y="178" width="58" height="14" rx="7"/>'
c += lupa(398,74,26) + check(70,96,18) + chispa(176,40,.9)
svg("entidades","Edificio público rodeado de fichas de convocatorias",c)

# 7. Cursos gratis: certificado + play
c = tarjeta(120,50,240,180)
c += '<rect x="134" y="64" width="212" height="152" rx="8" class="n cb" stroke-width="3"/>'
c += '<rect class="k" x="196" y="84" width="88" height="10" rx="5"/>' + lineas(170,108,[140,110],"t")
c += '<rect class="r" x="166" y="150" width="70" height="6" rx="3"/><rect class="t" x="252" y="150" width="62" height="6" rx="3"/>'
c += '<circle class="r" cx="312" cy="196" r="22"/><path class="r" d="M300 210l-8 30 20-10 20 10-8-30z"/><circle class="n ws" stroke-width="3" cx="312" cy="196" r="13"/>'
c += '<circle class="k" cx="110" cy="204" r="34"/><path class="wk" d="M100 188v32l26-16z"/>'
c += '<rect class="gl" x="330" y="34" width="92" height="32" rx="16"/><text x="376" y="56" text-anchor="middle" font-size="15" class="g">Gratis</text>'
c += chispa(400,170,1.1) + chispa(90,70,.8,"r")
svg("cursos","Certificado de un curso gratuito con un botón de reproducir",c)

# 8. Sin resultados / 404
c = '<rect class="n" x="128" y="58" width="190" height="190" rx="16" stroke="#cbd5e1" stroke-width="3" stroke-dasharray="10 10"/>'
c += tarjeta(150,82,146,48,10) + lineas(166,98,[90,60]) + tarjeta(150,148,146,48,10) + lineas(166,164,[70,96])
c += lupa(320,150,46) + '<text x="320" y="166" text-anchor="middle" font-size="44" class="r">?</text>'
c += chispa(110,80,1) + chispa(410,240,.8,"r")
svg("sin-resultados","Lupa buscando entre fichas vacías",c)
print(sorted(os.listdir(OUT)))
for f in sorted(os.listdir(OUT)): print(f, os.path.getsize(OUT+f))
