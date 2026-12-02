"""Arte da TELA DE TÍTULO, LOGO e FONTE do menu (tudo gerado por código, nada copiado).

Estilo: pôster geométrico com as cores do Brasil (azul-marinho, azul, verde, verde-limão,
amarelo), cacos de vidro em diagonal, o traçado REAL de Interlagos como uma fita e o carro
do jogo renderizado em tons chapados (se o modelo .obj opcional estiver na pasta).

Saídas (usadas por gerar_texturas.py):
  arte()  -> RGB  1024x768  (tela 640x480 esticada)
  logo()  -> RGBA 512x256
  fonte() -> RGBA 256x256 (ASCII 32..95, células 32x32) + larguras de cada caractere
Uso solto para prévia:  py -I gerar_titulo.py pasta_saida
"""
import math, os, re, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

AQUI = os.path.dirname(os.path.abspath(__file__))
FONTES = "C:/Windows/Fonts/"
NAVY, AZUL, AZUL2 = (10, 36, 86), (24, 86, 170), (58, 140, 214)
VERDE, LIMA, AMARELO, CREME = (22, 150, 70), (140, 200, 60), (255, 210, 30), (255, 244, 190)


def fonte_ttf(nomes, tam):
    for n in nomes:
        try: return ImageFont.truetype(FONTES + n, tam)
        except OSError: pass
    return ImageFont.load_default()


# ------------------------------------------------------------------ traçado
def tracado():
    txt = open(os.path.join(AQUI, "pista_interlagos.h"), encoding="utf-8").read()
    i = txt.index("INTERLAGOS_RUMO["); j = txt.index("};", i)
    rumo = [int(x) for x in re.findall(r"-?\d+", txt[txt.index("{", i) + 1:j])]
    x = z = 0.0; P = []
    for r in rumo:
        P.append((x, z)); th = r * math.pi / 1800; x += math.cos(th); z -= math.sin(th)
    n = len(P)
    P = np.array([(px - x * k / n, pz - z * k / n) for k, (px, pz) in enumerate(P)])
    return P[::6]


# ------------------------------------------------------------------ carro
def render_carro(W, H):
    """carro do jogo (modelo f1 opcional) em 3/4 de frente, tons chapados; RGBA ou None"""
    try:
        sys.path.insert(0, AQUI)
        import conv_obj
        if conv_obj.fonte() != "f1": return None
        tri, _ = conv_obj.converter(os.path.join(conv_obj.PASTA_F1, f"{conv_obj.F1_EQUIPES[0][0]}.obj"), "f1")
        tex = np.asarray(Image.open(conv_obj.pinturas()[0][0]).convert("RGB").filter(ImageFilter.GaussianBlur(3)), np.float32)   # pôster: sem letreiros miúdos
    except Exception as e:
        print("titulo: sem carro (", e, ")"); return None
    P = np.array([[c[0] for c in t] for t, p in tri], np.float64)
    UV = np.array([[c[1] for c in t] for t, p in tri], np.float64)
    N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    # câmera: frente-esquerda, baixa, lente um pouco aberta (pôster dinâmico)
    cam = np.array([-3.6, 1.15, 5.4]); alvo = np.array([0.15, 0.35, 0.2])
    f = alvo - cam; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    rel = P - cam
    xc, yc, zc = rel @ r, rel @ u, rel @ f
    foco = W * 1.30
    sx = W * 0.46 + foco * xc / zc
    sy = H * 0.50 - foco * yc / zc
    luz = np.array([-0.5, 0.8, 0.45]); luz /= np.linalg.norm(luz)
    dif = np.clip(N @ luz, 0, 1) * 0.75 + 0.30 + 0.12 * np.clip(N[:, 1], 0, 1)
    zb = np.full((H, W), 1e9); cor = np.zeros((H, W, 3)); ok = np.zeros((H, W), bool)
    th, tw = tex.shape[:2]
    for t in range(len(P)):
        if N[t] @ (cam - P[t].mean(0)) <= 0: continue
        x0, x1 = int(max(0, sx[t].min())), int(min(W - 1, sx[t].max() + 1))
        y0, y1 = int(max(0, sy[t].min())), int(min(H - 1, sy[t].max() + 1))
        if x1 < x0 or y1 < y0: continue
        ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1] + 0.5
        ax, ay, bx, by, cx, cy = sx[t, 0], sy[t, 0], sx[t, 1], sy[t, 1], sx[t, 2], sy[t, 2]
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-9: continue
        w0 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / den
        w1 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / den
        w2 = 1 - w0 - w1
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        if not m.any(): continue
        z = w0 * zc[t, 0] + w1 * zc[t, 1] + w2 * zc[t, 2]
        yy, xx = ys.astype(int), xs.astype(int)
        m &= z < zb[yy, xx]
        if not m.any(): continue
        uu = (w0 * UV[t, 0, 0] + w1 * UV[t, 1, 0] + w2 * UV[t, 2, 0]) % 1.0
        vv = (w0 * UV[t, 0, 1] + w1 * UV[t, 1, 1] + w2 * UV[t, 2, 1]) % 1.0
        c = tex[(vv * (th - 1)).astype(int), (uu * (tw - 1)).astype(int)] * dif[t]
        zb[yy[m], xx[m]] = z[m]; cor[yy[m], xx[m]] = c[m]; ok[yy[m], xx[m]] = True
    # POSTERIZA: luminância -> rampa marinho, azul, verde, limão, amarelo, creme
    L = (cor @ np.array([0.30, 0.55, 0.15])) / 255.0
    rampa = [(0.20, NAVY), (0.36, AZUL), (0.74, VERDE), (0.87, LIMA), (0.97, AMARELO), (9.0, CREME)]
    out = np.zeros((H, W, 3))
    for lim, c in reversed(rampa): out[L < lim] = c
    # contorno: onde a profundidade salta (silhueta e peças) -> marinho
    zz = np.where(ok, zb, 1e3)
    dz = np.maximum(np.abs(np.diff(zz, axis=0, prepend=zz[:1])), np.abs(np.diff(zz, axis=1, prepend=zz[:, :1])))
    borda = dz > 0.12
    from scipy import ndimage as nd
    borda = nd.binary_dilation(borda, iterations=2) & nd.binary_dilation(ok, iterations=2)
    out = nd.median_filter(out, size=(5, 5, 1))                # tira o granulado da posterização
    out[borda] = NAVY
    alfa = nd.binary_dilation(ok, iterations=2)
    rgba = np.dstack([out, alfa * 255.0])
    return rgba


# ------------------------------------------------------------------ arte
def arte(W=1024, H=768):
    from scipy.spatial import Delaunay
    rs = np.random.RandomState(1999)
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    # 1) cacos: triângulos de Delaunay, cor pela faixa diagonal (azul em cima/esq., amarelo-verde no meio)
    pts = np.vstack([rs.rand(110, 2) * [W, H], [[0, 0], [W, 0], [0, H], [W, H]],
                     np.c_[np.linspace(0, W, 9), np.zeros(9)], np.c_[np.linspace(0, W, 9), np.full(9, H)],
                     np.c_[np.zeros(7), np.linspace(0, H, 7)], np.c_[np.full(7, W), np.linspace(0, H, 7)]])
    tri = Delaunay(pts)
    for s in tri.simplices:
        c = pts[s].mean(0)
        k = (c[0] / W * 0.55 + (1 - c[1] / H) * 0.45)          # 0 = canto de baixo/esq., 1 = de cima/dir.
        faixa = (c[0] / W - c[1] / H * 0.9 + rs.rand() * 0.25)   # bandas diagonais
        if faixa > 0.62: base = [AZUL, AZUL2, NAVY][rs.randint(3)]
        elif faixa > 0.30: base = [AMARELO, LIMA, CREME, AMARELO][rs.randint(4)]
        elif faixa > 0.05: base = [VERDE, LIMA, VERDE][rs.randint(3)]
        else: base = [NAVY, AZUL, VERDE][rs.randint(3)]
        j = 0.82 + 0.3 * rs.rand() + 0.1 * (k - 0.5)
        d.polygon([tuple(p) for p in pts[s]], fill=tuple(int(min(255, v * j)) for v in base))
    # 2) faixas de velocidade (diagonais finas, claras)
    for i in range(6):
        y0 = rs.randint(-200, H)
        w = rs.randint(3, 14)
        c = [CREME, AMARELO, LIMA, AZUL2][rs.randint(4)]
        d.polygon([(-50, y0 + 400), (-50, y0 + 400 + w), (W + 50, y0 - 300 + w), (W + 50, y0 - 300)], fill=c)
    # 3) esfera azul com estrelas (céu do Brasil), canto de cima à direita
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); do = ImageDraw.Draw(ov)
    cx, cy, R = int(W * 0.80), int(H * 0.17), int(H * 0.30)
    do.ellipse([cx - R, cy - R, cx + R, cy + R], fill=AZUL + (255,))
    do.ellipse([cx - R + 10, cy - R + 10, cx + R - 10, cy + R - 10], fill=(18, 64, 140, 255))
    for _ in range(26):
        a, rr = rs.rand() * 2 * math.pi, R * (0.25 + 0.7 * rs.rand())
        x, y = cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.9 + R * 0.12
        if math.hypot(x - cx, y - cy) > R - 18: continue
        e = 2 + rs.rand() * 4
        do.polygon([(x + e * math.cos(t * math.pi / 5 - math.pi / 2) * (1 if t % 2 == 0 else 0.42),
                     y + e * math.sin(t * math.pi / 5 - math.pi / 2) * (1 if t % 2 == 0 else 0.42)) for t in range(10)],
                   fill=(255, 255, 255, 255))
    img.paste(ov, (0, 0), ov)
    # 4) traçado de Interlagos como fita (em perspectiva, por cima da esfera)
    T = tracado()
    T = T - T.mean(0); T /= np.abs(T).max()
    ang = -0.35
    rx = T[:, 0] * math.cos(ang) - T[:, 1] * math.sin(ang); ry = T[:, 0] * math.sin(ang) + T[:, 1] * math.cos(ang)
    X = W * 0.77 + rx * W * 0.20; Y = H * 0.20 + ry * H * 0.13
    linha = [tuple(p) for p in np.c_[X, Y]] + [(X[0], Y[0])]
    d = ImageDraw.Draw(img)
    d.line(linha, fill=VERDE, width=22, joint="curve")
    d.line(linha, fill=AMARELO, width=12, joint="curve")
    d.line(linha, fill=CREME, width=3, joint="curve")
    # fita que desce do traçado até a pista do carro (curva de Bézier larga)
    def bez(p0, p1, p2, p3, n=80):
        t = np.linspace(0, 1, n)[:, None]
        return ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3
    B = bez(np.array([X[5], Y[5]]), np.array([W * 0.98, H * 0.45]), np.array([W * 0.55, H * 0.55]), np.array([W * 0.15, H * 1.02]))
    for wdt, c in ((70, VERDE), (52, AMARELO), (16, CREME)):
        d.line([tuple(p) for p in B], fill=c, width=wdt, joint="curve")
    # 5) carro
    car = render_carro(1500, 860)
    if car is not None:
        car_img = Image.fromarray(np.clip(car, 0, 255).astype(np.uint8), "RGBA").resize((880, 505), Image.LANCZOS)
        sombra = Image.new("RGBA", car_img.size, (0, 0, 0, 0))
        a = np.asarray(car_img)[..., 3]
        sombra.putalpha(Image.fromarray((a * 0.55).astype(np.uint8)).filter(ImageFilter.GaussianBlur(10)))
        img.paste(Image.new("RGB", car_img.size, NAVY), (W - 860 + 14, H - 520 + 24), sombra)
        img.paste(car_img, (W - 860, H - 520), car_img)
    # 6) vinheta suave nas bordas (o menu fica legível)
    v = np.asarray(img, np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    vig = 1 - 0.35 * np.clip(((xx / W - 0.55) ** 2 * 1.4 + (yy / H - 0.5) ** 2) - 0.12, 0, 1)
    v = v * vig[..., None]
    return np.clip(v, 0, 255)


# ------------------------------------------------------------------ logo
def logo(W=512, H=256):
    S = 2
    im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f1 = fonte_ttf(["ariblk.ttf", "bahnschrift.ttf"], 50 * S)
    f2 = fonte_ttf(["ariblk.ttf", "impact.ttf"], 168 * S)
    f3 = fonte_ttf(["segoeuib.ttf", "arialbd.ttf"], 26 * S)
    try: f1.set_variation_by_name("Bold")
    except Exception: pass
    # faixas de velocidade atrás do GT
    for i, c in enumerate((VERDE, AMARELO, AZUL2)):
        y = (128 + i * 30) * S
        d.polygon([(10 * S, y), (250 * S, y), (236 * S, y + 18 * S), (0, y + 18 * S)], fill=c + (255,))
    def texto(x, y, s, f, preench, borda, eb):
        for dx in range(-eb, eb + 1, 2):
            for dy in range(-eb, eb + 1, 2):
                if dx * dx + dy * dy <= eb * eb: d.text((x + dx, y + dy), s, font=f, fill=borda)
        d.text((x, y), s, font=f, fill=preench)
    texto(30 * S, 14 * S, "CLASSIC RACING", f1, (255, 255, 255, 255), NAVY + (255,), 5 * S)
    # GT com degradê amarelo -> limão
    gt = Image.new("L", im.size, 0); ImageDraw.Draw(gt).text((178 * S, 56 * S), "GT", font=f2, fill=255)
    texto(178 * S, 56 * S, "GT", f2, (0, 0, 0, 0), NAVY + (255,), 8 * S)
    grad = np.zeros((H * S, W * S, 4), np.uint8)
    t = np.linspace(0, 1, H * S)[:, None]
    for k in range(3): grad[..., k] = (AMARELO[k] * (1 - t) + LIMA[k] * t).astype(np.uint8)
    grad[..., 3] = np.asarray(gt)
    im.alpha_composite(Image.fromarray(grad, "RGBA"))
    # selo "DC EDITION"
    d.rounded_rectangle([18 * S, 214 * S, 200 * S, 248 * S], radius=16 * S, fill=AZUL + (255,), outline=(255, 255, 255, 255), width=3 * S)
    d.text((109 * S, 231 * S), "DC EDITION", font=f3, fill=(255, 255, 255, 255), anchor="mm")
    # inclinação (itálico) para dar movimento
    im = im.transform(im.size, Image.AFFINE, (1, 0.18, -20 * S, 0, 1, 0), Image.BICUBIC)
    return np.asarray(im.resize((W, H), Image.LANCZOS), np.float32)


# ------------------------------------------------------------------ fonte
def fonte():
    f = fonte_ttf(["segoeuib.ttf", "arialbd.ttf"], 26)
    img = Image.new("RGBA", (256, 256), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    larg = []
    for c in range(32, 96):
        k = c - 32
        x0, y0 = (k & 7) * 32, (k >> 3) * 32
        ch = chr(c)
        w = d.textlength(ch, font=f) if ch != " " else 9
        d.text((x0 + 1, y0 + 2), ch, font=f, fill=(255, 255, 255, 255))
        larg.append(int(math.ceil(w)) + 1)
    return np.asarray(img, np.float32), larg


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else AQUI
    Image.fromarray(arte().astype(np.uint8)).save(os.path.join(out, "titulo_arte.png"))
    Image.fromarray(logo().astype(np.uint8), "RGBA").save(os.path.join(out, "titulo_logo.png"))
    fi, _ = fonte(); Image.fromarray(fi.astype(np.uint8), "RGBA").save(os.path.join(out, "titulo_fonte.png"))
