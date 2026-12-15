"""Video en cámara lenta: cómo estudian un fotograma C++ (TFLM + ESP-NN) y Rust v5 en la ESP32-S3.

Datos reales:
  - ciclos por paso medidos en la placa (Fase III v5, arranque 1, wv-anas-benalla);
  - activaciones calculadas en el PC con TFLite BUILTIN_REF (la placa da los mismos bytes).
Escala: 1 ms en el chip = 1 s de video (cámara lenta ×1000).
"""
import csv, os, shutil, subprocess, numpy as np, cv2
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[3]
POR_PASO = REPO / "results/fases/fase3/2026-12-14-v5-arranque1/por_paso.csv"
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
SALIDA = "fotograma-camara-lenta-cpp-vs-rust.mp4"
W, H, FPS, MHZ = 1920, 1080, 30, 240.0
LENTO = 1000.0                      # 1 ms del chip = 1 s de video
F = lambda n, b=False: ImageFont.truetype(f"C:/Windows/Fonts/segoeui{'b' if b else ''}.ttf", n)
FONDO, TXT, TENUE = (16, 20, 28), (235, 238, 242), (140, 150, 165)
C_CPP, C_RUST = (90, 160, 255), (255, 140, 60)
C_OP = {"CONV_2D": (70, 130, 220), "DEPTHWISE_CONV_2D": (235, 160, 60)}
C_OTRO = (130, 135, 145)
ETIQ = ["no persona", "persona"]

def dec(x, n=2): return f"{x:.{n}f}".replace(".", ",")

# ---------- datos ----------
pasos = {"tflm-esp-nn": [], "rust-optimizado": []}
for r in csv.DictReader(open(POR_PASO, encoding="utf-8")):
    if r["modelo"] == "wv-anas-benalla" and r["arranque"] == "1":
        pasos[r["motor"]].append((int(r["paso"]), r["operador"], int(r["ciclos"])))
act = np.load("activaciones.npz")
entrada = np.load("entrada.npy")[0]
salida_q = act["salida"][0]; prob = salida_q / 256.0

def op_tflite(motor, i):
    return 32 if (motor == "rust-optimizado" and i == 31) else i

def descripcion(op, idx):
    k = act[f"k{idx}"] if f"k{idx}" in act else None
    if op == "CONV_2D":
        kk = f"{k[1]}×{k[2]}" if k is not None else ""
        return f"Convolución {kk}", "combina canales y busca patrones"
    if op == "DEPTHWISE_CONV_2D":
        return f"Filtro por canal {k[1]}×{k[2]}", "bordes y texturas en cada canal"
    if op.startswith("QUANTIZE") and idx == 0:
        return "Prepara la imagen", "la pasa al formato de 8 bits de la red"
    if op == "MEAN": return "Promedio global", "resume toda la imagen en 64 números"
    if op == "FULLY_CONNECTED": return "Capa de decisión", "puntúa «persona» y «no persona»"
    if op.startswith("SOFTMAX"): return "Probabilidades", "convierte las puntuaciones en %" + (" (fusionado con la salida)" if "+" in op else "")
    if op == "QUANTIZE": return "Salida", "entrega el resultado en 8 bits"
    return op, ""

def mosaico(idx, tam):
    """Imagen de la activación del paso (hasta 16 canales con más contraste)."""
    a = act[f"a{idx}"][0].astype(np.float32)
    lienzo = Image.new("RGB", (tam, tam), (8, 10, 14))
    if a.ndim == 3:
        h, w, c = a.shape
        if idx == 0:
            img = cv2.resize(a.astype(np.uint8), (tam, tam), interpolation=cv2.INTER_NEAREST)
            return Image.fromarray(img)
        var = a.reshape(-1, c).std(0); sel = np.argsort(-var)[:16]; n = int(np.ceil(np.sqrt(len(sel))))
        celda = tam // n
        for j, ch in enumerate(sel):
            m = a[..., ch]; lo, hi = m.min(), m.max()
            g = ((m - lo) / (hi - lo + 1e-9) * 255).astype(np.uint8)
            g = cv2.applyColorMap(cv2.resize(g, (celda - 3, celda - 3), interpolation=cv2.INTER_NEAREST), cv2.COLORMAP_VIRIDIS)
            lienzo.paste(Image.fromarray(cv2.cvtColor(g, cv2.COLOR_BGR2RGB)), ((j % n) * celda, (j // n) * celda))
        return lienzo
    v = a.reshape(-1); d = ImageDraw.Draw(lienzo)
    if v.size <= 2:
        s, z = act[f"q{idx}"]; p = (v - z) * s if idx >= 31 else v
        for j in range(v.size):
            y = 40 + j * 110; val = float(p[j]) if idx >= 31 else float(v[j])
            d.text((10, y), ETIQ[j], font=F(26), fill=TXT)
            frac = val if idx >= 31 else (val - v.min()) / (v.max() - v.min() + 1e-9)
            d.rectangle([10, y + 40, 10 + int((tam - 90) * frac), y + 80], fill=(80, 200, 120) if j == 1 else (120, 120, 130))
            d.text((18 + int((tam - 90) * frac), y + 44), f"{dec(100 * val, 1)} %" if idx >= 31 else dec(val, 0), font=F(24, True), fill=TXT)
        return lienzo
    lo, hi = v.min(), v.max(); bw = tam / v.size
    for j, x in enumerate(v):
        hh = int((x - lo) / (hi - lo + 1e-9) * (tam - 20))
        d.rectangle([int(j * bw), tam - hh, int((j + 1) * bw) - 1, tam], fill=(120, 190, 255))
    return lienzo

TAM = 300
for m in pasos:
    pasos[m] = [(i, op, cy, mosaico(op_tflite(m, i), TAM), *descripcion(op, op_tflite(m, i))) for i, op, cy in pasos[m]]
tot = {m: sum(p[2] for p in pasos[m]) / (MHZ * 1e3) for m in pasos}       # ms
T_MAX = max(tot.values())
orig_img = Image.fromarray(cv2.resize(entrada, (TAM, TAM), interpolation=cv2.INTER_NEAREST))

# ---------- dibujo ----------
def carril(d, lienzo, y0, motor, nombre, color, t_ms):
    ps = pasos[motor]; x0, x1 = 60, W - 60; esc = (x1 - x0) / T_MAX
    d.text((x0, y0), nombre, font=F(40, True), fill=color)
    acum, actual, fin = 0.0, None, t_ms >= tot[motor]
    for k, (i, op, cy, mos, tit, sub) in enumerate(ps):
        ms = cy / (MHZ * 1e3); a, b = x0 + acum * esc, x0 + (acum + ms) * esc
        col = C_OP.get(op, C_OTRO); hecho = t_ms >= acum + ms; en = acum <= t_ms < acum + ms
        fill = col if hecho or en else tuple(int(c * 0.28) for c in col)
        d.rectangle([a, y0 + 375, max(a + 1, b - 1), y0 + 410], fill=fill, outline=(255, 255, 255) if en else None, width=3 if en else 0)
        if en: actual = (k, i, op, cy, mos, tit, sub, acum)
        acum += ms
    px = x0 + min(t_ms, tot[motor]) * esc
    d.line([px, y0 + 368, px, y0 + 417], fill=(255, 255, 255), width=3)
    d.text((W - 520, y0), f"t = {dec(min(t_ms, tot[motor]), 3)} ms", font=F(40, True), fill=TXT)
    if fin:
        k, (i, op, cy, mos, tit, sub) = len(ps) - 1, ps[-1]
        lienzo.paste(mos, (x0, y0 + 60))
        d.text((x0 + TAM + 40, y0 + 80), f"Terminó en {dec(tot[motor])} ms", font=F(48, True), fill=(110, 220, 140))
        d.text((x0 + TAM + 40, y0 + 150), f"Resultado: persona {dec(100 * prob[1], 1)} %", font=F(36), fill=TXT)
        d.text((x0 + TAM + 40, y0 + 200), f"{len(ps)} pasos · {dec(sum(p[2] for p in ps) / 1e6, 3)} millones de ciclos", font=F(28), fill=TENUE)
        return
    k, i, op, cy, mos, tit, sub, ini = actual
    lienzo.paste(mos, (x0, y0 + 60))
    tx = x0 + TAM + 40
    d.text((tx, y0 + 70), f"Paso {k + 1} de {len(ps)}", font=F(30), fill=TENUE)
    d.text((tx, y0 + 108), tit, font=F(48, True), fill=C_OP.get(op, TXT))
    d.text((tx, y0 + 170), sub, font=F(32), fill=TXT)
    sh = act[f"a{op_tflite(motor, i)}"].shape
    forma = "×".join(str(s) for s in sh[1:])
    d.text((tx, y0 + 220), f"{op} · salida {forma} · {dec(cy / (MHZ * 1e3), 3)} ms · " + f"{cy:,}".replace(",", ".") + " ciclos", font=F(26), fill=TENUE)
    fr = (t_ms - ini) / (cy / (MHZ * 1e3))
    d.rectangle([tx, y0 + 268, tx + 500, y0 + 282], outline=TENUE)
    d.rectangle([tx, y0 + 268, tx + int(500 * fr), y0 + 282], fill=color)

def cuadro_principal(t_ms):
    im = Image.new("RGB", (W, H), FONDO); d = ImageDraw.Draw(im)
    d.text((60, 22), "Un fotograma en cámara lenta ×1000", font=F(44, True), fill=TXT)
    d.text((60, 82), "WV-Anas-Benalla en la ESP32-S3 · 1 segundo de video = 1 milisegundo en el chip", font=F(28), fill=TENUE)
    im.paste(orig_img.resize((150, 150), Image.NEAREST), (W - 210, 18))
    d.text((W - 395, 70), "entrada 50×50", font=F(24), fill=TENUE)
    carril(d, im, 140, "tflm-esp-nn", "C++  (TFLM + ESP-NN)", C_CPP, t_ms)
    carril(d, im, 560, "rust-optimizado", "Rust  (optimizado v5)", C_RUST, t_ms)
    for j, (n, c) in enumerate([("Convolución", C_OP["CONV_2D"]), ("Filtro por canal", C_OP["DEPTHWISE_CONV_2D"]), ("Otros", C_OTRO)]):
        d.rectangle([60 + j * 300, 1000, 84 + j * 300, 1024], fill=c); d.text((94 + j * 300, 995), n, font=F(24), fill=TENUE)
    d.text((1000, 990), "Tiempos: ciclos medidos en la placa en cada paso (240 MHz, Fase III v5). Activaciones\ncalculadas en el PC con el mismo modelo: la placa produce los mismos bytes.", font=F(20), fill=TENUE)
    return im

def cuadro_titulo(alfa):
    im = Image.new("RGB", (W, H), FONDO); d = ImageDraw.Draw(im)
    c = tuple(int(x * alfa) for x in TXT)
    d.text((W // 2, 330), "¿Cómo estudia la IA un fotograma?", font=F(80, True), fill=c, anchor="mm")
    d.text((W // 2, 440), "C++ frente a Rust en la ESP32-S3, paso a paso y en cámara lenta ×1000", font=F(40), fill=c, anchor="mm")
    im.paste(orig_img, (W // 2 - TAM // 2, 520))
    d.text((W // 2, 860), f"Modelo WV-Anas-Benalla · imagen de 50×50 · {len(pasos['tflm-esp-nn'])} pasos en C++, {len(pasos['rust-optimizado'])} en Rust", font=F(32), fill=tuple(int(x * alfa) for x in TENUE), anchor="mm")
    return im

def cuadro_resumen(alfa):
    im = Image.new("RGB", (W, H), FONDO); d = ImageDraw.Draw(im)
    a = lambda col: tuple(int(x * alfa) for x in col)
    d.text((W // 2, 90), "Resultado del fotograma", font=F(64, True), fill=a(TXT), anchor="mm")
    grupos = [("Convoluciones", lambda op: op == "CONV_2D"), ("Filtros por canal", lambda op: op == "DEPTHWISE_CONV_2D"),
              ("Otros pasos", lambda op: op not in ("CONV_2D", "DEPTHWISE_CONV_2D"))]
    esc = 1150 / max(sum(p[2] for p in pasos["tflm-esp-nn"] if f(p[1])) for _, f in grupos[:2])
    for g, (nombre, f) in enumerate(grupos):
        y = 200 + g * 170
        d.text((80, y + 20), nombre, font=F(36, True), fill=a(TXT))
        for j, (m, col, et) in enumerate([("tflm-esp-nn", C_CPP, "C++"), ("rust-optimizado", C_RUST, "Rust")]):
            cy = sum(p[2] for p in pasos[m] if f(p[1])); ms = cy / (MHZ * 1e3)
            yy = y + 10 + j * 60
            d.rectangle([480, yy, 480 + int(cy * esc), yy + 44], fill=a(col))
            d.text((490 + int(cy * esc), yy + 4), f"{et} {dec(ms)} ms", font=F(30), fill=a(TXT))
    mc, mr = tot["tflm-esp-nn"], tot["rust-optimizado"]
    d.text((W // 2, 760), f"Total: C++ {dec(mc)} ms · Rust {dec(mr)} ms", font=F(52, True), fill=a(TXT), anchor="mm")
    d.text((W // 2, 840), f"Rust fue un {dec(100 * (mc - mr) / mc, 1)} % más rápido ({dec(mc / mr)}×) con exactamente las mismas salidas",
           font=F(40), fill=a((110, 220, 140)), anchor="mm")
    d.text((W // 2, 905), f"Los dos dicen: persona {dec(100 * prob[1], 1)} %", font=F(36), fill=a(TXT), anchor="mm")
    d.text((W // 2, 1010), "Rust gana en las convoluciones; C++ (ESP-NN) es algo más rápido en los filtros por canal.",
           font=F(26), fill=a(TENUE), anchor="mm")
    return im

# ---------- render ----------
p = subprocess.Popen([FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                      "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart", SALIDA], stdin=subprocess.PIPE)
def emitir(im): p.stdin.write(im.tobytes())
for f in range(FPS * 4):
    emitir(cuadro_titulo(min(1.0, f / FPS)))
dur = T_MAX * LENTO / 1000.0 + 3.0                               # segundos
for f in range(int(dur * FPS)):
    t_ms = (f / FPS) * 1000.0 / LENTO
    emitir(cuadro_principal(t_ms))
for f in range(FPS * 8):
    emitir(cuadro_resumen(min(1.0, f / (FPS * 0.8))))
p.stdin.close(); p.wait()
print("listo", SALIDA, {k: round(v, 3) for k, v in tot.items()}, "prob", prob)
