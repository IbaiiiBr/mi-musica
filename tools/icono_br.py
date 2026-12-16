"""Icono de la app: "BR" con barras de ecualizador en neon (amarillo y morado).
Genera tres propuestas en player-web/sesion/propuestas/ (icono_a/b/c.png, 1024 px).
Uso: python -X utf8 -I tools/icono_br.py"""
import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
N = 1024
AMARILLO = (255, 222, 40)
MORADO = (176, 70, 255)
FUENTE = "C:/Windows/Fonts/ariblk.ttf"


def fondo():
    im = Image.new("RGB", (N, N), (8, 6, 16))
    capa = Image.new("RGB", (N, N), (0, 0, 0))
    d = ImageDraw.Draw(capa)
    d.ellipse((N * 0.05, N * 0.25, N * 0.95, N * 1.15), fill=(60, 18, 95))
    d.ellipse((N * 0.25, -N * 0.35, N * 0.95, N * 0.3), fill=(70, 60, 8))
    capa = capa.filter(ImageFilter.GaussianBlur(160))
    return ImageChops.add(im, capa)


def neon(capa, fuerte=1.0):
    """Brillo de neon: la capa nitida + dos halos difuminados."""
    oscura = lambda im, k: Image.eval(im, lambda v: int(v * k))
    h1 = oscura(capa.filter(ImageFilter.GaussianBlur(45)), 0.75)
    h2 = oscura(capa.filter(ImageFilter.GaussianBlur(10)), 0.45)
    out = ImageChops.add(ImageChops.add(h1, h2), oscura(capa, 0.85))
    if fuerte != 1.0:
        out = Image.eval(out, lambda v: min(255, int(v * fuerte)))
    return out


def degradado(alto, c1, c2):
    g = Image.new("RGB", (1, alto))
    for y in range(alto):
        t = y / (alto - 1)
        g.putpixel((0, y), tuple(int(a + (b - a) * t) for a, b in zip(c1, c2)))
    return g.resize((N, alto))


def mascara_letras(texto, tam, y_centro, x_centro=N / 2, espacio=-20):
    m = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(m)
    f = ImageFont.truetype(FUENTE, tam)
    anchos = [d.textbbox((0, 0), c, font=f) for c in texto]
    total = sum(b[2] - b[0] for b in anchos) + espacio * (len(texto) - 1)
    x = x_centro - total / 2
    for c, b in zip(texto, anchos):
        alto = b[3] - b[1]
        d.text((x - b[0], y_centro - alto / 2 - b[1]), c, font=f, fill=255)
        x += b[2] - b[0] + espacio
    caja = m.getbbox()
    dx = int(x_centro - (caja[0] + caja[2]) / 2)
    dy = int(y_centro - (caja[1] + caja[3]) / 2)
    return ImageChops.offset(m, dx, dy)


def barras(ancho_barra, hueco, x0=0, x1=N):
    m = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(m)
    x = x0
    while x < x1:
        d.rounded_rectangle((x, 0, x + ancho_barra, N), radius=ancho_barra // 2, fill=255)
        x += ancho_barra + hueco
    return m


def propuesta_a():
    """Letras hechas de barras verticales, degradado amarillo -> morado."""
    letras = mascara_letras("BR", 430, N * 0.5)
    m = ImageChops.multiply(letras, barras(26, 12))
    c = letras.getbbox()
    color = Image.new("RGB", (N, N), MORADO)
    color.paste(degradado(c[3] - c[1], AMARILLO, MORADO), (0, c[1]))
    capa = Image.composite(color, Image.new("RGB", (N, N)), m)
    return ImageChops.add(fondo(), neon(capa))


def ecualizador(x0, x1, y_base, alto_max, ancho=30, hueco=14, semilla=4):
    rnd = random.Random(semilla)
    m = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(m)
    x = x0
    k = 0
    while x + ancho <= x1:
        t = (x - x0) / (x1 - x0)
        h = alto_max * (0.25 + 0.75 * abs(math.sin(t * math.pi * 2.3 + 0.6)) * (0.7 + 0.3 * rnd.random()))
        d.rounded_rectangle((x, y_base - h, x + ancho, y_base), radius=ancho // 2, fill=255)
        x += ancho + hueco
        k += 1
    return m


def propuesta_b():
    """BR en neon amarillo (solo el contorno) sobre un ecualizador morado."""
    letras = mascara_letras("BR", 400, N * 0.40)
    borde = ImageChops.subtract(letras.filter(ImageFilter.MaxFilter(23)), letras.filter(ImageFilter.MinFilter(9)))
    capa = Image.composite(Image.new("RGB", (N, N), AMARILLO), Image.new("RGB", (N, N)), borde)
    eq = ecualizador(140, 884, N * 0.88, 190)
    capa_eq = Image.composite(degradado(N, (255, 120, 220), MORADO), Image.new("RGB", (N, N)), eq)
    return ImageChops.add(fondo(), ImageChops.add(neon(capa), neon(capa_eq)))


def propuesta_c():
    """Las letras son el ecualizador: barras que suben desde abajo y dibujan BR,
    B en amarillo y R en morado, con su reflejo como en una pista de baile."""
    letras = mascara_letras("BR", 420, N * 0.42)
    m = ImageChops.multiply(letras, barras(22, 10))
    izq = Image.new("L", (N, N), 0)
    ImageDraw.Draw(izq).rectangle((0, 0, N // 2, N), fill=255)
    color = Image.composite(Image.new("RGB", (N, N), AMARILLO), Image.new("RGB", (N, N), MORADO), izq)
    capa = Image.composite(color, Image.new("RGB", (N, N)), m)
    # reflejo
    caja = letras.getbbox()
    abajo = caja[3]
    refl = capa.crop((0, caja[1], N, abajo)).transpose(Image.FLIP_TOP_BOTTOM)
    desv = Image.linear_gradient("L").resize(refl.size).point(lambda v: int(max(0, 255 - v * 2.2) * 0.35))
    capa_r = Image.new("RGB", (N, N))
    capa_r.paste(refl, (0, abajo + 18), desv)
    return ImageChops.add(fondo(), ImageChops.add(neon(capa), capa_r.filter(ImageFilter.GaussianBlur(3))))


def main():
    sal = RAIZ / "player-web" / "sesion" / "propuestas"
    sal.mkdir(exist_ok=True)
    for nombre, f in [("a", propuesta_a), ("b", propuesta_b), ("c", propuesta_c)]:
        f().save(sal / f"icono_{nombre}.png")
        print("hecho", nombre)


if __name__ == "__main__":
    main()
