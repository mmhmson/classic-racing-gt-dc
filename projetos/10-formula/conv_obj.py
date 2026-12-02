"""Converte o carro .obj de terceiros (opcional, fora do git) para o jogo:
- carro_obj.h: triângulos (posição, UV, normal) já na escala/eixos do jogo,
  parte de cada triângulo (0 carroceria, 1..4 rodas no padrão do jogo, 5 capacete/piloto),
  centro das rodas e as 2 cores principais de cada pintura (HUD/reflexos/cockpit)
- texturas (VQ com mipmap) entram no texturas.bin pelo gerar_texturas.py (obj_texturas())

Dois modelos possíveis (escolha: py -I conv_obj.py [f1|car]; padrão = f1 se existir):
- "f1":  modelos_novos/modelo f1/carros/<equipe>.obj (+ _lod1), 6 pinturas tex_<equipe>_256.png.
         Já vem em metros e nos eixos do jogo; tem grupos (rodas, piloto...). Gera DUAS malhas:
         OBJ_* (LOD0, jogador e rival mais perto) e OBJ1_* (LOD1, demais rivais).
- "car": modelo_obj/Car.obj, 11 pinturas TeamXX.png. Maior e mais largo (anos 2000):
         escala 0,85 e largura x0,80 para a bitola estreita de 1998 e o entre-eixos do jogo.

Eixos do jogo: x = direita, y = cima (chão = 0), z = frente; origem entre os eixos."""
import os
import sys
import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
PASTA_CAR = os.path.join(AQUI, "modelo_obj")
PASTA_F1 = os.environ.get("CARRO_F1_PASTA") or os.path.join(AQUI, "modelos_novos", "modelo f1", "carros")   # CARRO_F1_PASTA: modelo em outra pasta
SATURACAO = 1.30          # realce de cor das pinturas antes da compressão VQ
def _equipes_f1():
    """equipes do modelo f1: lidas de 'equipes.txt' na pasta do modelo (fora do git), uma por
    linha 'arquivo;NOME' (arquivo = <arquivo>.obj e tex_<arquivo>_256.png). Sem o arquivo, usa
    as pinturas encontradas na pasta com nomes genéricos."""
    arq = os.path.join(PASTA_F1, "..", "equipes.txt")
    if os.path.isfile(arq):
        out = []
        for ln in open(arq, encoding="utf-8"):
            ln = ln.strip()
            if not ln or ln.startswith("#") or ";" not in ln: continue
            e, n = ln.split(";", 1)
            out.append((e.strip(), n.strip().upper()))
        if out: return out
    if not os.path.isdir(PASTA_F1): return []
    ids = sorted(f[4:-8] for f in os.listdir(PASTA_F1) if f.startswith("tex_") and f.endswith("_256.png"))
    return [(e, NOMES_FICTICIOS[k] if k < len(NOMES_FICTICIOS) else f"EQUIPE {k + 1:02d}") for k, e in enumerate(ids)]


# nomes FICTÍCIOS (só inspirados nas equipes de 1999/2000), na ordem alfabética dos arquivos
# das pinturas; usados quando não há equipes.txt
NOMES_FICTICIOS = ["ROSSO CORSA R399", "GROVE GW22", "HORNET GP H199", "WOKING MK-14", "JAGUATIRICA R1", "HIGHLAND HS3"]


F1_EQUIPES = _equipes_f1()


def fonte():
    pedido = os.environ.get("CARRO_OBJ", "")
    if pedido == "car" or (pedido != "f1" and not os.path.isdir(PASTA_F1)):
        return "car" if os.path.isfile(os.path.join(PASTA_CAR, "Car.obj")) else None
    return "f1" if os.path.isdir(PASTA_F1) else None


def disponivel():
    return fonte() is not None


def ler(caminho):
    V, T, N, F, G = [], [], [], [], []
    g = ""
    for ln in open(caminho, encoding="utf-8", errors="ignore"):
        p = ln.split()
        if not p: continue
        if p[0] == "v": V.append([float(x) for x in p[1:4]])
        elif p[0] == "vt": T.append([float(x) for x in p[1:3]])
        elif p[0] == "vn": N.append([float(x) for x in p[1:4]])
        elif p[0] == "g": g = p[1] if len(p) > 1 else ""
        elif p[0] == "f":
            f = []
            for c in p[1:]:
                k = c.split("/")
                f.append((int(k[0]) - 1, int(k[1]) - 1, int(k[2]) - 1))
            for i in range(1, len(f) - 1):
                F.append((f[0], f[i], f[i + 1])); G.append(g)
    return np.array(V), np.array(T), np.array(N), F, G


def componentes(V, F):
    par = list(range(len(V)))
    def r(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for f in F:
        for c in f[1:]:
            par[r(c[0])] = r(f[0][0])
    return [r(f[0][0]) for f in F]


def partes_car(V, F):
    """Car.obj: rodas = componentes de 60 triângulos; capacete = componente de 28 no alto"""
    comp = componentes(V, F)
    grupos = {}
    for k, cc in enumerate(comp): grupos.setdefault(cc, []).append(k)
    parte = [0] * len(F)
    rodas = []
    for cc, fs in grupos.items():
        P = V[sorted(set(c[0] for k in fs for c in F[k]))]
        mn, mx = P.min(0), P.max(0)
        if len(fs) == 60: rodas.append(((mn + mx) / 2, fs))
        elif len(fs) == 28 and mn[1] > 0.3:
            for k in fs: parte[k] = 5
    return parte, rodas


def partes_f1(V, F, G):
    """F1: grupo "rodas" separado pelos 4 quadrantes; grupo "piloto" = parte 5 (some no cockpit)"""
    parte = [5 if g == "piloto" else 0 for g in G]
    quad = {}
    for k, f in enumerate(F):
        if G[k] != "rodas": continue
        c = V[[x[0] for x in f]].mean(0)
        quad.setdefault((c[0] > 0, c[2] > 0), []).append(k)
    rodas = []
    for fs in quad.values():
        P = V[sorted(set(c[0] for k in fs for c in F[k]))]
        rodas.append(((P.min(0) + P.max(0)) / 2, fs))
    return parte, rodas


def espelhado(caminho):
    """o cabeçalho do .obj diz 'X=esquerda': o modelo vem espelhado em relação ao jogo"""
    with open(caminho, encoding="utf-8", errors="ignore") as f:
        cab = "".join(next(f, "") for _ in range(4))
    return "X=esquerda" in cab and os.environ.get("SEM_ESPELHO_OBJ") != "1"


def modelo_de(equipe):
    """nome da MALHA da equipe: a do 1º carro (base) se tiver a mesma contagem de faces;
    senão a própria (ex.: um carro de outra época na mesma grade)"""
    def nf(e):
        return sum(1 for ln in open(os.path.join(PASTA_F1, f"{e}.obj"), encoding="utf-8", errors="ignore") if ln.startswith("f "))
    base = F1_EQUIPES[0][0]
    return base if equipe == base or nf(equipe) == nf(base) else equipe


def converter(caminho, tipo):
    V, T, N, F, G = ler(caminho)
    if espelhado(caminho):                                  # X=esquerda -> X=direita (a ordem dos cantos é refeita abaixo)
        V = V * np.array([-1.0, 1, 1]); N = N * np.array([-1.0, 1, 1])
    if tipo == "car": parte, rodas = partes_car(V, F); S, SX = 0.85, 0.80
    else: parte, rodas = partes_f1(V, F, G); S, SX = 1.0, 1.0
    assert len(rodas) == 4, f"{caminho}: achei {len(rodas)} rodas"
    frente = [w for w in rodas if w[0][2] > 0]
    tras = [w for w in rodas if w[0][2] < 0]
    zc = (np.mean([w[0][2] for w in frente]) + np.mean([w[0][2] for w in tras])) / 2
    ymin = V[:, 1].min()
    def tr(p):
        return np.array([p[0] * S * SX, (p[1] - ymin) * S, (p[2] - zc) * S])
    centros = {}
    for c, fs in rodas:                                     # padrão do jogo: 1 = esq. frente, 2 = dir. frente, 3 = esq. trás, 4 = dir. trás
        idx = (1 if c[0] < 0 else 2) if c[2] > 0 else (3 if c[0] < 0 else 4)
        for k in fs: parte[k] = idx
        centros[idx] = tr(c)
    tri = []
    for k, f in enumerate(F):
        cs = []
        for (vi, ti, ni) in f:
            p = tr(V[vi])
            n = N[ni] / np.array([S * SX, S, S]); n /= np.linalg.norm(n) + 1e-9
            u, v = T[ti]
            cs.append((p, (u, 1.0 - v), n, vi, ni))
        # ordem dos cantos coerente com a normal (o teste de "costas" no jogo usa a ordem)
        fn = np.cross(cs[1][0] - cs[0][0], cs[2][0] - cs[0][0])
        if fn @ (cs[0][2] + cs[1][2] + cs[2][2]) < 0:
            cs = [cs[0], cs[2], cs[1]]
        tri.append((cs, parte[k]))
    tri.sort(key=lambda t: t[1])                            # carroceria, rodas 1..4, capacete
    return tri, centros


def pinturas():
    """[(arquivo png, nome)] na ordem das equipes"""
    if fonte() == "f1":
        return [(os.path.join(PASTA_F1, f"tex_{e}_256.png"), n) for e, n in F1_EQUIPES]
    return [(os.path.join(PASTA_CAR, f"Team{i + 1:02d}.png"), f"EQUIPE {i + 1:02d}") for i in range(11)]


def cores_pinturas(tri, tris_por_pint=None):
    """as 2 cores mais presentes na carroceria de cada pintura (k-médias simples)"""
    res = []
    for ip, (arq, _) in enumerate(pinturas()):
        if tris_por_pint: tri = tris_por_pint[ip]
        img = Image.open(arq).convert("RGBA")
        a = np.asarray(img, np.float32)
        h, w = a.shape[:2]
        pts = []
        rs = np.random.RandomState(1)
        for _ in range(3000):                               # amostras dentro dos triângulos da carroceria
            t, p = tri[rs.randint(len(tri))]
            if p != 0: continue
            b = rs.dirichlet((1, 1, 1))
            u = sum(b[j] * t[j][1][0] for j in range(3)); v = sum(b[j] * t[j][1][1] for j in range(3))
            px = a[int(np.clip(v * h, 0, h - 1)), int(np.clip(u * w, 0, w - 1))]
            if px[3] > 128: pts.append(px[:3])
        X = np.array(pts)
        C = X[rs.choice(len(X), 4, replace=False)].copy()
        for _ in range(15):
            lab = ((X[:, None, :] - C[None]) ** 2).sum(2).argmin(1)
            for k in range(4):
                if (lab == k).any(): C[k] = X[lab == k].mean(0)
        cont = np.bincount(lab, minlength=4)
        ordem = np.argsort(-cont)
        c1 = C[ordem[0]]
        c2 = next((C[o] for o in ordem[1:] if np.abs(C[o] - c1).sum() > 120), C[ordem[1]])
        res.append(tuple(int(x) for x in c1) + tuple(int(x) for x in c2))
    return res


def malha_h(tri, centros, px, plano=False):
    """arrays C de uma malha com o prefixo px (OBJ ou OBJ1).
    plano=True (modelo facetado, uma normal por face): vértices únicos só por POSIÇÃO e
    a normal vai por triângulo em {px}_TN (luz por face) -> ~3x menos vértices a transformar"""
    # vértices ÚNICOS (posição [+ normal]) por parte: cada um é transformado uma vez por carro
    vid, verts, vparte, idx = {}, [], [], []
    for t, p in tri:
        ii = []
        for c in t:
            chave = (p, c[3]) if plano else (p, c[3], c[4])
            if chave not in vid:
                vid[chave] = len(verts); verts.append((c[0], c[2])); vparte.append(p)
            ii.append(vid[chave])
        idx.append(ii)
    ordem = sorted(range(len(verts)), key=lambda i: vparte[i])
    novo = {o: k for k, o in enumerate(ordem)}
    verts = [verts[o] for o in ordem]; vparte = [vparte[o] for o in ordem]
    idx = [[novo[i] for i in ii] for ii in idx]
    NL = chr(10)
    L = []
    L.append(f"#define {px}_NTRI {len(tri)}")
    L.append(f"#define {px}_NV {len(verts)}")
    tini = [sum(1 for t in tri if t[1] < p) for p in range(7)]
    vini = [sum(1 for q in vparte if q < p) for p in range(7)]
    L.append(f"static const int {px}_PARTE_INI[7] = {{ " + ", ".join(map(str, tini)) + " };   /* triângulos: 0 carroceria, 1..4 rodas, 5 capacete */")
    L.append(f"static const int {px}_VPARTE_INI[7] = {{ " + ", ".join(map(str, vini)) + " };  /* vértices por parte */")
    L.append(f"static const float {px}_V[{len(verts)}][6] = {{   /* x, y, z, nx, ny, nz */")
    for pp, nn in verts:
        L.append("  {" + ", ".join(f"{x:.4f}f" for x in list(pp) + list(nn)) + "},")
    L.append("};")
    if plano:
        L.append(f"static const float {px}_TN[{len(tri)}][3] = {{   /* normal de cada triângulo */")
        for t, p in tri:
            n = t[0][2] + t[1][2] + t[2][2]; n = n / (np.linalg.norm(n) + 1e-9)
            L.append("  {" + ", ".join(f"{x:.4f}f" for x in n) + "},")
        L.append("};")
        ao = oclusao(tri)
        L.append(f"static const uint8_t {px}_TAO[{len(tri)}] = {{   /* oclusão ambiente pré-calculada (255 = céu aberto) */")
        L.append(", ".join(str(int(round(a * 255))) for a in ao))
        L.append("};")
    L.append(f"static const uint16_t {px}_T[{len(tri)}][3] = {{")
    L.append(("," + NL).join("  {" + ", ".join(map(str, ii)) + "}" for ii in idx))
    L.append("};")
    L.append(f"static const float {px}_UV[{len(tri)}][3][2] = {{")
    L.append(("," + NL).join("  {" + ", ".join(f"{{{c[1][0]:.4f}f, {c[1][1]:.4f}f}}" for c in t) + "}" for t, p in tri))
    L.append("};")
    L.append(f"static const float {px}_RODA[5][3] = {{ {{0,0,0}}, " + ", ".join(
        "{" + ", ".join(f"{x:.4f}f" for x in centros[i]) + "}" for i in range(1, 5)) + " };")
    if plano:
        L += strips_h(tri, idx, px)
    print(f"{px}: {len(tri)} triângulos, {len(verts)} vértices únicos", tini, vini)
    return L


def oclusao(tri, nraios=64, alcance=0.8):
    """OCLUSÃO AMBIENTE por triângulo (como nos jogos da época, pré-calculada no PC):
    do centro de cada face saem raios na semiesfera da normal; a fração que bate em outra
    peça (ou no chão, a menos de `alcance` m) escurece a face. Rodas ignoram o chão
    (giram: o chão escureceria só a banda de baixo, que depois rodaria para cima)."""
    P = np.array([[c[0] for c in t] for t, p in tri])          # (T, 3, 3)
    parte = np.array([p for t, p in tri])
    A, E1, E2 = P[:, 0], P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    Nf = np.cross(E1, E2); Nf /= np.linalg.norm(Nf, axis=1, keepdims=True) + 1e-12
    rs = np.random.RandomState(7)
    u1, u2 = rs.rand(nraios), rs.rand(nraios)                  # cosseno-ponderado
    r, phi = np.sqrt(u1), 2 * np.pi * u2
    loc = np.stack([r * np.cos(phi), r * np.sin(phi), np.sqrt(1 - u1)], 1)
    ao = np.ones(len(tri))
    for i in range(len(tri)):
        n = Nf[i]
        a = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 1.0, 0])
        tx = np.cross(n, a); tx /= np.linalg.norm(tx); ty = np.cross(n, tx)
        D = loc[:, :1] * tx + loc[:, 1:2] * ty + loc[:, 2:] * n  # (R, 3)
        O = P[i].mean(0) + n * 0.004
        # Möller–Trumbore vetorizado: raios x triângulos
        pv = np.cross(D[:, None, :], E2[None])                  # (R, T, 3)
        det = (E1[None] * pv).sum(2)
        ok = np.abs(det) > 1e-9
        inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
        tv = O - A                                               # (T, 3)
        uu = (tv[None] * pv).sum(2) * inv
        qv = np.cross(tv[None], E1[None])                        # (1, T, 3)
        vv = (D[:, None, :] * qv).sum(2) * inv
        tt = (E2[None] * qv).sum(2) * inv
        bate = ok & (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (tt > 1e-4) & (tt < alcance)
        bate[:, i] = False
        hit = bate.any(1)
        if not (1 <= parte[i] <= 4):                             # chão (y = 0)
            tc = np.where(D[:, 1] < -1e-6, -O[1] / np.where(D[:, 1] < -1e-6, D[:, 1], -1), 1e9)
            hit |= tc < alcance
        occ = hit.mean()
        ao[i] = 1.0 - 0.62 * occ
    return np.clip(ao, 0.42, 1.0)


def faixas(tris):
    """triangle strips (guloso) de uma lista de triângulos [(k, (a, b, c))] já orientados.
    No strip, o triângulo j é (s[j], s[j+1], s[j+2]) se j par, (s[j+1], s[j], s[j+2]) se ímpar
    — a mesma orientação do original. Devolve [(vértices, triângulo que cada vértice fecha)]"""
    aresta = {}
    for k, (a, b, c) in tris:
        for u, v, w in ((a, b, c), (b, c, a), (c, a, b)):
            aresta.setdefault((u, v), []).append((k, w))
    livre = {k for k, _ in tris}
    def crescer(s, ks, usados):
        while True:
            j = len(s) - 2                                   # índice do próximo triângulo
            e = (s[-2], s[-1]) if j % 2 == 0 else (s[-1], s[-2])
            prox = next(((k, w) for k, w in aresta.get(e, []) if k in livre and k not in usados), None)
            if not prox: return s, ks
            usados.add(prox[0]); s.append(prox[1]); ks.append(prox[0])
    res = []
    viz = {k: 0 for k, _ in tris}                            # começa pelos triângulos com menos vizinhos
    for k, (a, b, c) in tris:
        for u, v in ((a, b), (b, c), (c, a)):
            viz[k] += sum(1 for kk, _ in aresta.get((v, u), []) if kk != k)
    for k, (a, b, c) in sorted(tris, key=lambda t: viz[t[0]]):
        if k not in livre: continue
        melhor = None
        for r in ((a, b, c), (b, c, a), (c, a, b)):
            s, ks = crescer(list(r), [k, k, k], {k})
            if not melhor or len(s) > len(melhor[0]): melhor = (s, ks)
        for kk in melhor[1]: livre.discard(kk)
        res.append(melhor)
    return res


def strips_h(tri, idx, px):
    """strips por parte: {px}_SLEN (tamanho de cada strip), {px}_SPINI (strips por parte),
    {px}_SV (posição), {px}_SUV (u, v), {px}_ST (triângulo que o vértice fecha -> luz da face,
    PVR_SHADE_FLAT usa a cor do ÚLTIMO vértice de cada triângulo)"""
    chave, vk = {}, []                                       # vértice do strip = posição + UV
    def vid(t, j):
        c = (idx[t][j], round(tri[t][0][j][1][0], 5), round(tri[t][0][j][1][1], 5))
        if c not in chave: chave[c] = len(vk); vk.append(c)
        return chave[c]
    slen, spini, sv, suv, st = [], [], [], [], []
    for p in range(6):
        spini.append(len(slen))
        ts = [(t, (vid(t, 0), vid(t, 1), vid(t, 2))) for t in range(len(tri)) if tri[t][1] == p]
        for s, ks in faixas(ts):
            while len(s) > 3:                                # quebra strips longos (tamanho cabe em uint8)
                n = min(len(s), 255)
                if n % 2 == 1 and n < len(s): n -= 1          # o próximo recomeça no triângulo n-2 (par): mantém a orientação
                slen.append(n); sv += [vk[x][0] for x in s[:n]]; suv += [vk[x][1:] for x in s[:n]]; st += ks[:n]
                if n == len(s): s = []; break
                s, ks = s[n - 2:], [ks[n - 2]] * 2 + ks[n:]
            if len(s) == 3:
                slen.append(3); sv += [vk[x][0] for x in s]; suv += [vk[x][1:] for x in s]; st += ks
    spini.append(len(slen))
    NL = chr(10)
    L = [f"#define {px}_NS {len(slen)}", f"#define {px}_NSV {len(sv)}"]
    L.append(f"static const int {px}_SPINI[7] = {{ " + ", ".join(map(str, spini)) + " };   /* strips por parte */")
    L.append(f"static const uint8_t {px}_SLEN[{len(slen)}] = {{ " + ", ".join(map(str, slen)) + " };")
    L.append(f"static const uint16_t {px}_SV[{len(sv)}] = {{ " + ", ".join(map(str, sv)) + " };")
    L.append(f"static const uint16_t {px}_ST[{len(st)}] = {{ " + ", ".join(map(str, st)) + " };")
    L.append(f"static const float {px}_SUV[{len(suv)}][2] = {{")
    L.append(("," + NL).join(f"  {{{u:.4f}f, {v:.4f}f}}" for u, v in suv))
    L.append("};")
    print(f"{px}: {len(slen)} strips, {len(sv)} vértices enviados (lista de triângulos: {3 * len(tri)})")
    return L


def escrever_h():
    tipo = fonte()
    if tipo == "f1":
        e0 = F1_EQUIPES[0][0]
        m0 = converter(os.path.join(PASTA_F1, f"{e0}.obj"), "f1")
        m1 = converter(os.path.join(PASTA_F1, f"{e0}_lod1.obj"), "f1")
        mods = [modelo_de(e) for e, _ in F1_EQUIPES]
        alt = []
        for m in mods:                                      # malhas extras na ordem das equipes (até 3)
            if m != e0 and m not in alt: alt.append(m)
        if len(alt) > 3: print("conv_obj: cabem 3 malhas extras; ignorando", alt[3:]); alt = alt[:3]
        extras = [(converter(os.path.join(PASTA_F1, f"{a}.obj"), "f1"), converter(os.path.join(PASTA_F1, f"{a}_lod1.obj"), "f1")) for a in alt]
        idx_mod = [alt.index(m) + 1 if m in alt else 0 for m in mods]
    else:
        m0 = converter(os.path.join(PASTA_CAR, "Car.obj"), "car")
        m1 = None; extras = []; idx_mod = None
    cores = cores_pinturas(m0[0], [(extras[k - 1][0] if k else m0)[0] for k in idx_mod] if idx_mod else None)
    nomes = [n for _, n in pinturas()]
    L = [f"/* gerado por conv_obj.py (modelo \"{tipo}\") — eixos e escala do jogo */"]
    L.append(f"#define OBJ_NPINT {len(nomes)}")
    plano = tipo == "f1"
    if plano: L.append("#define OBJ_PLANO 1      /* luz por face: {px}_TN */")
    L += malha_h(*m0, "OBJ", plano)
    if m1:
        L.append("#define OBJ_TEM_LOD1 1")
        L += malha_h(*m1, "OBJ1", plano)
    for k, (ma, mb) in enumerate(extras):                   # malhas extras (equipes com carro próprio)
        px = "OBJ" + "BCD"[k]
        L.append(f"#define OBJ_TEM_MOD{k + 2} 1")
        L += malha_h(*ma, px, plano)
        L += malha_h(*mb, px + "1", plano)
    if idx_mod:
        L.append(f"static const uint8_t OBJ_MOD[{len(idx_mod)}] = {{ " + ", ".join(map(str, idx_mod)) + " };   /* 0 = malha base, k = k-ésima malha extra */")
    L.append(f"static const uint32_t OBJ_COR[{len(cores)}][2] = {{")
    for c in cores:
        L.append(f"  {{ 0xFF{c[0]:02X}{c[1]:02X}{c[2]:02X}, 0xFF{c[3]:02X}{c[4]:02X}{c[5]:02X} }},")
    L.append("};")
    L.append(f"static const char *const OBJ_NOME[{len(nomes)}] = {{ " + ", ".join(f'"{n}"' for n in nomes) + " };")
    open(os.path.join(AQUI, "carro_obj.h"), "w", encoding="utf-8").write(chr(10).join(L) + chr(10))
    print("carro_obj.h pronto:", tipo, len(nomes), "pinturas")


def obj_texturas(textura_vq_mip):
    """as pinturas em VQ com mipmap, 256x256 (o transparente é preenchido pela cor vizinha)"""
    from scipy import ndimage as nd
    out = []
    for arq, _ in pinturas():
        img = Image.open(arq).convert("RGBA")
        if img.size != (256, 256): img = img.resize((256, 256), Image.LANCZOS)
        if fonte() == "f1":                       # o VQ puxa as cores para tons médios: realça antes
            from PIL import ImageEnhance
            alfa = img.getchannel("A")
            img = ImageEnhance.Contrast(ImageEnhance.Color(img.convert("RGB")).enhance(SATURACAO)).enhance(1.06).convert("RGBA")
            img.putalpha(alfa)
        a = np.asarray(img, np.float32)
        rgb, al = a[..., :3], a[..., 3] > 128
        if (~al).any():
            _, (iy, ix) = nd.distance_transform_edt(~al, return_indices=True)
            rgb = rgb[iy, ix]
        out.append(textura_vq_mip(rgb))
    return out


# IMPOSTORES: cada pintura "fotografada" em 16 ângulos (câmera um pouco acima), quadros de
# 32x16 px = 5,6 m x 2,8 m, com fundo transparente. Atlas 128x512 (ARGB4444): pintura L nas
# linhas L*64.., quadro k na coluna (k%4)*32, linha (k//4)*16. Quadro k = câmera na direção
# phi = k*22,5° do carro (0 = de frente; no espaço do carro: x = sen phi, z = cos phi).
IMP_N, IMP_W, IMP_H, IMP_LARG, IMP_ALT, IMP_BASE, IMP_ELEV = 16, 32, 16, 5.6, 2.8, -0.35, 6.0


def obj_impostores():
    """atlas RGBA (512, 128, 4) dos impostores (só no modelo f1)"""
    from PIL import ImageEnhance
    from scipy import ndimage as nd
    cache = {}
    def malha(e):                                           # cada equipe com a SUA malha
        m = modelo_de(e)
        if m not in cache:
            tri, _ = converter(os.path.join(PASTA_F1, f"{m}_lod1.obj"), "f1")
            ao = oclusao(tri, nraios=32)
            P = np.array([[c[0] for c in t] for t, p in tri])
            UV = np.array([[c[1] for c in t] for t, p in tri])
            N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
            cache[m] = (P, UV, N, (0.78 + 0.22 * N[:, 1]) * ao)
        return cache[m]
    S = 4                                                       # supersampling
    W, H = IMP_W * S, IMP_H * S
    atlas = np.zeros((512, 128, 4), np.float32)
    e = np.radians(IMP_ELEV)
    for L, (arq, _) in enumerate(pinturas()):
        P, UV, N, luz = malha(F1_EQUIPES[L][0])
        img = Image.open(arq).convert("RGB")
        img = ImageEnhance.Contrast(ImageEnhance.Color(img).enhance(SATURACAO)).enhance(1.06)
        tex = np.asarray(img, np.float32); th, tw = tex.shape[:2]
        for k in range(IMP_N):
            phi = np.radians(k * 360.0 / IMP_N)
            d = np.array([np.sin(phi) * np.cos(e), np.sin(e), np.cos(phi) * np.cos(e)])   # carro -> câmera
            v = -d
            dir_ = np.array([v[2], 0.0, -v[0]]); dir_ /= np.linalg.norm(dir_)          # direita da tela
            up = np.array([0, 1.0, 0]) - v[1] * v; up /= np.linalg.norm(up)
            sx = (P @ dir_ + IMP_LARG / 2) / IMP_LARG * W           # (T, 3)
            sy = (IMP_BASE + IMP_ALT - P @ up) / IMP_ALT * H
            sz = P @ v
            zb = np.full((H, W), 1e9); cor = np.zeros((H, W, 3)); ok = np.zeros((H, W), bool)
            frente = (N @ v) < 0
            for t in np.nonzero(frente)[0]:
                x0, x1 = int(max(0, np.floor(sx[t].min()))), int(min(W - 1, np.ceil(sx[t].max())))
                y0, y1 = int(max(0, np.floor(sy[t].min()))), int(min(H - 1, np.ceil(sy[t].max())))
                if x1 < x0 or y1 < y0: continue
                ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1] + 0.5
                ax, ay, bx, by, cx, cy = sx[t, 0], sy[t, 0], sx[t, 1], sy[t, 1], sx[t, 2], sy[t, 2]
                den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
                if abs(den) < 1e-9: continue
                w0 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / den
                w1 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / den
                w2 = 1 - w0 - w1
                dentro = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
                if not dentro.any(): continue
                z = w0 * sz[t, 0] + w1 * sz[t, 1] + w2 * sz[t, 2]
                yy, xx = ys.astype(int), xs.astype(int)
                m = dentro & (z < zb[yy, xx])
                if not m.any(): continue
                u = w0 * UV[t, 0, 0] + w1 * UV[t, 1, 0] + w2 * UV[t, 2, 0]
                vv = w0 * UV[t, 0, 1] + w1 * UV[t, 1, 1] + w2 * UV[t, 2, 1]
                tx = np.clip((u % 1.0) * tw, 0, tw - 1).astype(int); ty = np.clip((vv % 1.0) * th, 0, th - 1).astype(int)
                c = tex[ty, tx] * luz[t]
                zb[yy[m], xx[m]] = z[m]; cor[yy[m], xx[m]] = c[m]; ok[yy[m], xx[m]] = True
            # reduz 4x4 -> quadro 32x16
            okf = ok.reshape(IMP_H, S, IMP_W, S).astype(np.float32)
            cob = okf.mean((1, 3))
            soma = (cor * ok[..., None]).reshape(IMP_H, S, IMP_W, S, 3).sum((1, 3))
            rgb = soma / np.maximum(okf.sum((1, 3)), 1)[..., None]
            a = (cob >= 0.45)
            if (~a).any() and a.any():                          # borda: cor vizinha nos transparentes
                _, (iy, ix) = nd.distance_transform_edt(~a, return_indices=True)
                rgb = rgb[iy, ix]
            r0, c0 = L * 64 + (k // 4) * IMP_H, (k % 4) * IMP_W
            atlas[r0:r0 + IMP_H, c0:c0 + IMP_W, :3] = rgb
            atlas[r0:r0 + IMP_H, c0:c0 + IMP_W, 3] = a * 255
    return atlas


if __name__ == "__main__":
    if len(sys.argv) > 1: os.environ["CARRO_OBJ"] = sys.argv[1]
    escrever_h()
