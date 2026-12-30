"""Las cuentas de FOTOGRAMETRÍA. No sabe nada de la ventana.

Lo de la foto va en sus píxeles (x hacia la derecha, y hacia abajo) y lo de la realidad,
en metros. Los puntos y las rectas de la foto, en coordenadas homogéneas: el punto (x, y)
es (x, y, 1) y la recta ax + by + c = 0 es (a, b, c). Un punto con la última a 0 está en
el infinito: es una dirección (el punto de fuga de unas paralelas que en la foto no se
cortan).

Lo que se supone de la cámara, como casi todos los programas de esto: el centro óptico
en el centro de la foto (es decir, la foto sin recortar) y los píxeles cuadrados.

Las cuatro maneras de medir:
- Escala: algo de medida conocida y, en el mismo plano y a la misma distancia, lo que se
  quiere medir. Una regla de tres.
- Perspectiva (Plano): un rectángulo del suelo de medidas conocidas. Con sus 4 esquinas
  sale la homografía, que pasa de la foto al suelo visto desde arriba: ahí se mide
  cualquier cosa del suelo, aunque esté lejos o torcida.
- Alturas (Escena): con el horizonte (la recta de fuga del suelo) y el punto de fuga de
  las verticales, la altura de algo que está de pie en el suelo sale comparándola con la
  de otra cosa conocida (Criminisi, Reid y Zisserman, "Single View Metrology", 2000). Si
  el rectángulo tiene medidas y la cámara se puede calibrar, sin comparar con nada.
- Ángulos: entre dos rectas de la foto, o de verdad, en el suelo visto desde arriba.
"""
import math
import random

PEQUENO = 1e-12


class SinSolucion(ValueError):
    """Las cuentas no salen: puntos repetidos o en línea, un rectángulo con las esquinas
    cruzadas, algo por encima del horizonte..."""


# ---------- Vectores y matrices de 3 ----------
def cruz(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def escalar(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norma(a):
    return math.sqrt(escalar(a, a))


def por_numero(a, k):
    return tuple(x * k for x in a)


def homogeneo(p):
    return (float(p[0]), float(p[1]), 1.0)


def cartesiano(v):
    if abs(v[2]) <= PEQUENO * max(1.0, abs(v[0]), abs(v[1])):
        raise SinSolucion("el punto está en el infinito")
    return (v[0] / v[2], v[1] / v[2])


def aplicar(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def transformar(m, p):
    """El punto p (x, y) pasado por la matriz m."""
    return cartesiano(aplicar(m, homogeneo(p)))


def multiplicar(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3))
                 for i in range(3))


def columna(m, j):
    return (m[0][j], m[1][j], m[2][j])


def inversa(m):
    a, b, c = m[0]
    d, e, f = m[1]
    g, h, i = m[2]
    c11, c12, c13 = e * i - f * h, f * g - d * i, d * h - e * g
    det = a * c11 + b * c12 + c * c13
    tamano = max(abs(x) for fila in m for x in fila) or 1.0
    if abs(det) <= PEQUENO * tamano ** 3:
        raise SinSolucion("la matriz no tiene inversa")
    return ((c11 / det, (c * h - b * i) / det, (b * f - c * e) / det),
            (c12 / det, (a * i - c * g) / det, (c * d - a * f) / det),
            (c13 / det, (b * g - a * h) / det, (a * e - b * d) / det))


def _a_escala(m):
    """La misma matriz (de una homografía solo importa la proporción): con la última casilla
    a 1 si se puede; si no, de tamaño 1."""
    tamano = max(abs(x) for fila in m for x in fila)
    k = 1 / m[2][2] if abs(m[2][2]) > 1e-9 * tamano else 1 / math.sqrt(
        sum(x * x for fila in m for x in fila))
    return tuple(tuple(x * k for x in fila) for fila in m)


def resolver(filas, valores):
    """La solución del sistema filas · x = valores (eliminación de Gauss con pivote)."""
    n = len(valores)
    m = [[float(x) for x in fila] + [float(v)] for fila, v in zip(filas, valores)]
    for col in range(n):
        pivote = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[pivote][col]) < 1e-12:
            raise SinSolucion("el sistema no tiene solución")
        m[col], m[pivote] = m[pivote], m[col]
        for r in range(col + 1, n):
            k = m[r][col] / m[col][col]
            if k:
                for c in range(col, n + 1):
                    m[r][c] -= k * m[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][c] * x[c] for c in range(r + 1, n))) / m[r][r]
    return x


# ---------- Puntos y rectas de la foto ----------
def distancia(p, q):
    return math.hypot(q[0] - p[0], q[1] - p[1])


def angulo(vertice, a, b):
    """El ángulo en vertice entre las rectas que van a a y a b, en grados (de 0 a 180)."""
    u = (a[0] - vertice[0], a[1] - vertice[1])
    v = (b[0] - vertice[0], b[1] - vertice[1])
    if math.hypot(*u) < PEQUENO or math.hypot(*v) < PEQUENO:
        raise SinSolucion("un lado del ángulo no tiene largo")
    return math.degrees(abs(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])))


def recta(p, q):
    """La recta que pasa por p y q."""
    linea = cruz(homogeneo(p), homogeneo(q))
    if math.hypot(linea[0], linea[1]) < PEQUENO:
        raise SinSolucion("los dos puntos son el mismo")
    return linea


def proyectar(p, linea):
    """El punto de la recta más cercano a p."""
    a, b, c = linea
    n = a * a + b * b
    if n < PEQUENO:
        raise SinSolucion("no es una recta")
    d = (a * p[0] + b * p[1] + c) / n
    return (p[0] - a * d, p[1] - b * d)


def area(puntos):
    """El área del polígono, con signo (positiva si va en el sentido de las agujas del reloj
    en la foto, que tiene la y hacia abajo)."""
    n = len(puntos)
    return sum(puntos[i][0] * puntos[(i + 1) % n][1] - puntos[(i + 1) % n][0] * puntos[i][1]
               for i in range(n)) / 2


def convexo(puntos, minimo=2.0):
    """¿Las esquinas, una detrás de otra, forman un polígono sin cruzarse ni esquinas planas?
    minimo: lo que tiene que medir como poco cada lado (en píxeles)."""
    n = len(puntos)
    if any(distancia(puntos[i], puntos[(i + 1) % n]) < minimo for i in range(n)):
        return False
    giros = []
    for i in range(n):
        (x1, y1), (x2, y2), (x3, y3) = puntos[i], puntos[(i + 1) % n], puntos[(i + 2) % n]
        largo = distancia((x1, y1), (x2, y2)) * distancia((x2, y2), (x3, y3))
        giros.append(((x2 - x1) * (y3 - y2) - (y2 - y1) * (x3 - x2)) / largo)  # seno del giro
    return all(g > 0.02 for g in giros) or all(g < -0.02 for g in giros)


# ---------- Homografía ----------
def _normalizador(puntos):
    """La matriz que lleva los puntos a que estén alrededor de 0 y a distancia √2 (así las
    cuentas de la homografía no pierden precisión: Hartley)."""
    cx = sum(p[0] for p in puntos) / len(puntos)
    cy = sum(p[1] for p in puntos) / len(puntos)
    d = sum(math.hypot(p[0] - cx, p[1] - cy) for p in puntos) / len(puntos)
    if d <= PEQUENO:
        raise SinSolucion("todos los puntos son el mismo")
    s = math.sqrt(2) / d
    return ((s, 0.0, -s * cx), (0.0, s, -s * cy), (0.0, 0.0, 1.0))


def homografia(origen, destino):
    """La matriz H que lleva los 4 puntos de origen a los 4 de destino."""
    to, td = _normalizador(origen), _normalizador(destino)
    filas, valores = [], []
    for p, q in zip(origen, destino):
        x, y = transformar(to, p)
        u, v = transformar(td, q)
        filas += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        valores += [u, v]
    h = resolver(filas, valores)
    hn = ((h[0], h[1], h[2]), (h[3], h[4], h[5]), (h[6], h[7], 1.0))
    return _a_escala(multiplicar(inversa(td), multiplicar(hn, to)))


# ---------- La cámara ----------
def focal_de_exif(focal_35mm, ancho, alto):
    """La distancia focal en píxeles, de la equivalente en 35 mm que guardan muchas fotos
    (vale si la foto no se ha recortado). None si no hay."""
    try:
        focal_35mm = float(focal_35mm)
    except (TypeError, ValueError):
        return None
    if not 4 <= focal_35mm <= 2000:
        return None
    return focal_35mm / math.hypot(36.0, 24.0) * math.hypot(ancho, alto)


class Camara:
    """Una cámara de distancia focal f (en píxeles), con el centro óptico en centro."""

    def __init__(self, focal, centro):
        self.focal, self.centro = float(focal), (float(centro[0]), float(centro[1]))
        f, (cx, cy) = self.focal, self.centro
        self.k = ((f, 0.0, cx), (0.0, f, cy), (0.0, 0.0, 1.0))
        self.ki = inversa(self.k)

    def fuga_de_la_normal(self, horizonte):
        """El punto de fuga de las verticales de un plano de ese horizonte: v = K·Kᵀ·l."""
        f, (cx, cy) = self.focal, self.centro
        kkt = ((f * f + cx * cx, cx * cy, cx), (cx * cy, f * f + cy * cy, cy), (cx, cy, 1.0))
        return aplicar(kkt, horizonte)


def focal_del_rectangulo(h, centro, con_medidas):
    """La distancia focal en píxeles que hace que el rectángulo de la homografía h (del
    suelo, en metros, a la foto) tenga los ángulos rectos y, si con_medidas, las medidas
    que se le han dado (Zhang, con el centro óptico conocido). None si no se puede saber:
    visto de frente, o con las esquinas mal marcadas."""
    cx, cy = centro
    diagonal = 2 * math.hypot(cx, cy) or 1.0
    hc = multiplicar(((1.0, 0.0, -cx), (0.0, 1.0, -cy), (0.0, 0.0, 1.0)), h)
    h1, h2 = columna(hc, 0), columna(hc, 1)
    fuga = max(abs(h1[2]), abs(h2[2]))
    plano = max(math.hypot(h1[0], h1[1]), math.hypot(h2[0], h2[1]))
    if fuga * diagonal < 0.02 * plano:
        return None  # casi de frente: los puntos de fuga, lejísimos
    h1, h2 = por_numero(h1, 1 / fuga), por_numero(h2, 1 / fuga)
    d2 = diagonal * diagonal
    # Cada ecuación: a·u + b = 0, con u = diagonal² / f²
    ecuaciones = [((h1[0] * h2[0] + h1[1] * h2[1]) / d2, h1[2] * h2[2])]  # ángulo recto
    if con_medidas:  # y los dos lados, de lo que miden
        ecuaciones.append(((h1[0] ** 2 + h1[1] ** 2 - h2[0] ** 2 - h2[1] ** 2) / d2,
                           h1[2] ** 2 - h2[2] ** 2))
    arriba = sum(a * b for a, b in ecuaciones)
    abajo = sum(a * a for a, _b in ecuaciones)
    if abajo < 1e-12:
        return None
    u = -arriba / abajo
    if u <= 0:
        return None
    focal = diagonal / math.sqrt(u)
    return focal if 0.2 * diagonal < focal < 20 * diagonal else None


# ---------- El suelo: un rectángulo de medidas conocidas ----------
class Plano:
    """Un rectángulo de la realidad, marcado en la foto con sus 4 esquinas una detrás de
    otra. lados: lo que miden de verdad el lado 1→2 y el 2→3, en metros (None si no se
    sabe: entonces solo vale para el horizonte). centro: el de la foto. focal: la de la
    cámara en píxeles, si se sabe (de los datos EXIF); si no, se calcula si se puede."""

    def __init__(self, esquinas, lados=None, centro=(0.0, 0.0), focal=None):
        esquinas = [(float(x), float(y)) for x, y in esquinas]
        if len(esquinas) != 4 or not convexo(esquinas):
            raise SinSolucion("las esquinas no forman un rectángulo")
        self.esquinas, self.lados = esquinas, tuple(lados) if lados else None
        a, b = self.lados or (1.0, 1.0)
        # Del mismo lado que en la foto (las dos lo ven desde arriba): si no, el suelo visto
        # desde arriba saldría al revés, como en un espejo
        signo = 1.0 if area(esquinas) > 0 else -1.0
        self.reales = [(0.0, 0.0), (a, 0.0), (a, signo * b), (0.0, signo * b)]
        self.h = homografia(self.reales, esquinas)   # del suelo a la foto
        self.hi = inversa(self.h)                     # de la foto al suelo
        self.centro_foto = transformar(self.h, (a / 2, signo * b / 2))
        # El lado bueno: el de los puntos del suelo que están delante de la cámara
        self.lado = 1.0 if aplicar(self.hi, homogeneo(self.centro_foto))[2] > 0 else -1.0
        horizonte = cruz(columna(self.h, 0), columna(self.h, 1))
        self.horizonte = horizonte if math.hypot(horizonte[0], horizonte[1]) > PEQUENO * max(
            1.0, abs(horizonte[2])) else None  # de frente: el horizonte, en el infinito
        focal = focal or focal_del_rectangulo(self.h, centro, self.lados is not None)
        self.camara = Camara(focal, centro) if focal else None
        self.calibrado = self._calibrar() if self.camara and self.lados else None

    def en_el_suelo(self, p):
        """Dónde está en el suelo (en metros) el punto p de la foto."""
        v = aplicar(self.hi, homogeneo(p))
        if v[2] * self.lado <= PEQUENO * max(1.0, abs(v[0]), abs(v[1])):
            raise SinSolucion("ese punto está por encima del horizonte")
        return (v[0] / v[2], v[1] / v[2])

    def _calibrar(self):
        """Con la cámara y las medidas: dónde está la cámara (giro y posición), y de ahí la
        proyección entera. Devuelve lo que hace falta para medir alturas sin comparar."""
        k, ki = self.camara.k, self.camara.ki
        m1, m2, m3 = (aplicar(ki, columna(self.h, j)) for j in range(3))
        lam = 2 / (norma(m1) + norma(m2))
        if m3[2] < 0:
            lam = -lam  # el rectángulo, delante de la cámara
        r1, r2, t = por_numero(m1, lam), por_numero(m2, lam), por_numero(m3, lam)
        r3 = cruz(r1, r2)
        r3 = por_numero(r3, 1 / norma(r3))
        altura = -escalar(r3, t)  # la de la cámara sobre el suelo
        if altura < 0:  # que la vertical apunte hacia el lado de la cámara
            r3, altura = por_numero(r3, -1), -altura
        p1, p2, p3, p4 = (aplicar(k, v) for v in (r1, r2, r3, t))
        linea = cruz(p1, p2)
        return {"horizonte": linea, "vertical": p3, "c": escalar(linea, p4),
                "altura_camara": altura}


# ---------- Alturas ----------
class Escena:
    """Lo que hace falta para medir alturas de lo que está de pie en el suelo: el horizonte
    (la recta de fuga del suelo), el punto de fuga de las verticales y, si se sabe, la
    escala c (la de una cámara calibrada: entonces no hace falta comparar con nada)."""

    def __init__(self, horizonte, vertical, c=None, altura_camara=None):
        # De tamaño 1 (el horizonte, para que horizonte·punto sea la distancia en píxeles):
        # así las cuentas no dependen de cómo vengan escalados. c, escalada igual.
        nh, nv = math.hypot(horizonte[0], horizonte[1]), norma(vertical)
        if nh < PEQUENO or nv < PEQUENO:
            raise SinSolucion("falta el horizonte o la vertical")
        self.horizonte = por_numero(horizonte, 1 / nh)
        self.vertical = por_numero(vertical, 1 / nv)
        self.c = None if c is None else c / (nh * nv)
        self.altura_camara_calibrada = altura_camara

    @classmethod
    def del_plano(cls, plano):
        if plano.calibrado is not None:
            cal = plano.calibrado
            return cls(cal["horizonte"], cal["vertical"], cal["c"], cal["altura_camara"])
        if plano.horizonte is None:
            raise SinSolucion("el suelo se ve de frente: no hay horizonte")
        return cls(plano.horizonte, _fuga_vertical(plano.horizonte, plano.camara))

    @classmethod
    def del_horizonte(cls, p, q, camara=None):
        """Con el horizonte dibujado a mano (sin cámara: se supone que está recta)."""
        horizonte = recta(p, q)
        return cls(horizonte, _fuga_vertical(horizonte, camara))

    def en_vertical(self, base, punto):
        """punto, llevado a la vertical que pasa por base (la recta de base a la fuga)."""
        return proyectar(punto, cruz(homogeneo(base), self.vertical))

    def ordenar(self, a, b):
        """(base, cima) de lo que va de a a b: b, llevado a la vertical de a; la base, la de
        más abajo en la foto (lo que está de pie toca el suelo por abajo)."""
        b = self.en_vertical(a, b)
        return (a, b) if a[1] >= b[1] else (b, a)

    def _razon(self, base, cima):
        """Proporcional a la altura de base a cima (misma constante para toda la foto)."""
        b, t = homogeneo(base), homogeneo(cima)
        vt = cruz(self.vertical, t)
        al_horizonte, vt2 = escalar(self.horizonte, b), escalar(vt, vt)
        if abs(al_horizonte) < 1e-6 or vt2 < 1e-18:
            raise SinSolucion("la base está en el horizonte")
        return -escalar(cruz(b, t), vt) / (al_horizonte * vt2)

    def altura(self, base, cima, referencia=None):
        """Lo que mide (en metros) lo que va de base (en el suelo) a cima, en su vertical.
        referencia: (base, cima, metros) de otra cosa vertical de medida conocida."""
        razon = self._razon(base, cima)
        if referencia is not None:
            rb, rc, metros = referencia
            otra = self._razon(rb, rc)
            if otra == 0 or not math.isfinite(otra):
                raise SinSolucion("la referencia no tiene altura")
            return abs(metros * razon / otra)
        if self.c is None:
            raise SinSolucion("hace falta algo de altura conocida")
        return abs(self.c * razon)

    def altura_camara(self, referencia=None):
        """A qué altura del suelo se hizo la foto: lo de esa altura cae justo en el horizonte."""
        if referencia is None:
            if self.altura_camara_calibrada is None:
                raise SinSolucion("hace falta algo de altura conocida")
            return self.altura_camara_calibrada
        base = referencia[0]
        en_horizonte = cartesiano(cruz(cruz(homogeneo(base), self.vertical), self.horizonte))
        return self.altura(base, en_horizonte, referencia)


def _fuga_vertical(horizonte, camara=None):
    """El punto de fuga de las verticales: con la cámara, el que le corresponde al
    horizonte; sin ella, en el infinito y perpendicular al horizonte (cámara recta)."""
    if camara is not None:
        return camara.fuga_de_la_normal(horizonte)
    return (horizonte[0], horizonte[1], 0.0)


# ---------- El suelo visto desde arriba ----------
def _muestras(ancho, alto, borde=48, dentro=14):
    """Puntos del borde de la foto y de dentro, para ver qué parte del suelo se ve."""
    puntos = []
    for i in range(borde + 1):
        f = i / borde
        puntos += [(f * ancho, 0.0), (f * ancho, alto), (0.0, f * alto), (ancho, f * alto)]
    for i in range(1, dentro):
        for j in range(1, dentro):
            puntos.append((ancho * i / dentro, alto * j / dentro))
    return puntos


def _recortar_semiplano(poligono, a, b, c):
    """El trozo del polígono donde a·x + b·y + c > 0 (Sutherland-Hodgman, con un lado)."""
    salida = []
    n = len(poligono)
    for i in range(n):
        p, q = poligono[i], poligono[(i + 1) % n]
        fp, fq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
        if fp > 0:
            salida.append(p)
        if (fp > 0) != (fq > 0):
            t = fp / (fp - fq)
            salida.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return salida


class DesdeArriba:
    """El suelo del Plano visto desde arriba: una imagen nueva en la que cada píxel es un
    trozo del suelo del mismo tamaño (escala píxeles por metro). Lo que se aleja de la
    cámara queda arriba. Aquí solo las cuentas: la imagen la hace la ventana (con Pillow,
    con coeficientes())."""

    LEJOS = 8           # hasta dónde se enseña alrededor del rectángulo (en veces su lado)
    LADO_MAXIMO = 2400  # píxeles del lado más largo de la imagen

    def __init__(self, plano, ancho, alto):
        if plano.lados is None:
            raise SinSolucion("hacen falta las medidas del rectángulo")
        a, b = plano.lados
        # Girada para que lo que se aleja de la cámara (más arriba en la foto) vaya arriba
        c = plano.centro_foto
        p0 = plano.en_el_suelo(c)
        try:
            p1 = plano.en_el_suelo((c[0], c[1] - max(2.0, alto * 0.01)))
        except SinSolucion:
            p1 = (p0[0], p0[1] - 1)
        giro = -math.pi / 2 - math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        cos, sen = math.cos(giro), math.sin(giro)
        self.giro = ((cos, -sen, 0.0), (sen, cos, 0.0), (0.0, 0.0, 1.0))
        desgiro = ((cos, sen, 0.0), (-sen, cos, 0.0), (0.0, 0.0, 1.0))
        # Lo que se ve de la foto en el suelo, sin pasar de LEJOS veces el rectángulo
        rectangulo = [transformar(self.giro, p) for p in plano.reales]
        vistos = list(rectangulo)
        for p in _muestras(ancho, alto):
            try:
                vistos.append(transformar(self.giro, plano.en_el_suelo(p)))
            except SinSolucion:
                pass  # por encima del horizonte: ese trozo no es suelo
        lejos = max(a, b) * self.LEJOS
        x1 = max(min(p[0] for p in vistos), min(p[0] for p in rectangulo) - lejos)
        x2 = min(max(p[0] for p in vistos), max(p[0] for p in rectangulo) + lejos)
        y1 = max(min(p[1] for p in vistos), min(p[1] for p in rectangulo) - lejos)
        y2 = min(max(p[1] for p in vistos), max(p[1] for p in rectangulo) + lejos)
        # Tan detallado como el rectángulo en la foto, sin pasarse de LADO_MAXIMO
        densidad = math.sqrt(abs(area(plano.esquinas)) / (a * b))
        self.escala = min(densidad, self.LADO_MAXIMO / max(x2 - x1, y2 - y1, PEQUENO))
        self.tamano = (max(1, math.ceil((x2 - x1) * self.escala)),
                       max(1, math.ceil((y2 - y1) * self.escala)))
        s = self.escala
        if abs(aplicar(plano.h, aplicar(desgiro, (x1, y1, 1.0)))[2]) < 1e-9:
            x1 -= 1e-3 / s  # que la esquina de la imagen no caiga justo en el horizonte
        a_suelo = ((1 / s, 0.0, x1), (0.0, 1 / s, y1), (0.0, 0.0, 1.0))
        self.g = _a_escala(multiplicar(plano.h, multiplicar(desgiro, a_suelo)))  # imagen → foto
        self.gi = inversa(self.g)
        centro = cartesiano(aplicar(self.gi, homogeneo(plano.centro_foto)))
        self.lado = 1.0 if escalar(self.g[2], homogeneo(centro)) > 0 else -1.0

    def a_foto(self, p):
        """El punto de la foto que corresponde a p de la imagen desde arriba."""
        return transformar(self.g, p)

    def de_foto(self, p):
        """El punto de la imagen desde arriba que corresponde a p de la foto (None si p está
        por encima del horizonte: no es suelo)."""
        try:
            q = cartesiano(aplicar(self.gi, homogeneo(p)))
        except SinSolucion:
            return None
        return q if escalar(self.g[2], homogeneo(q)) * self.lado > 0 else None

    def coeficientes(self):
        """Los 8 números que le hacen falta a Pillow (Image.transform, PERSPECTIVE)."""
        g = self.g
        if abs(g[2][2]) < 1e-300:
            raise SinSolucion("la esquina de la imagen cae en el horizonte")
        return tuple(x / g[2][2] for x in (g[0][0], g[0][1], g[0][2], g[1][0], g[1][1], g[1][2],
                                           g[2][0], g[2][1]))

    def zona_valida(self):
        """El polígono de la imagen que es suelo de verdad (lo demás, más allá del
        horizonte, se deja vacío)."""
        ancho, alto = self.tamano
        caja = [(0.0, 0.0), (ancho, 0.0), (ancho, alto), (0.0, alto)]
        a, b, c = (x * self.lado for x in self.g[2])
        return _recortar_semiplano(caja, a, b, c)

    def aumento(self, p):
        """Cuántos píxeles de la foto hay por cada uno de la imagen desde arriba, alrededor
        de p (de la imagen desde arriba)."""
        try:
            o, dx, dy = self.a_foto(p), self.a_foto((p[0] + 1, p[1])), self.a_foto((p[0], p[1] + 1))
        except SinSolucion:
            return 1.0
        det = abs((dx[0] - o[0]) * (dy[1] - o[1]) - (dx[1] - o[1]) * (dy[0] - o[0]))
        return math.sqrt(det) if det > 0 else 1.0


# ---------- El margen de error ----------
def margen(calcular, puntos, sigmas, veces=200, semilla=1):
    """Cuánto puede cambiar calcular(puntos) por no haber marcado los puntos exactos: se
    repite moviendo cada punto un poco al azar (lo que se puede fallar al marcarlo: su
    sigma, en píxeles) y se mira lo que varía. Es la mitad del intervalo en el que cae el
    95 % de las veces. None si las cuentas fallan a menudo (está todo muy al límite)."""
    azar = random.Random(semilla)
    valores, fallos = [], 0
    for _ in range(veces):
        movidos = [(x + azar.gauss(0, s), y + azar.gauss(0, s)) for (x, y), s in zip(puntos, sigmas)]
        try:
            valor = calcular(movidos)
        except (SinSolucion, ZeroDivisionError, ValueError, OverflowError):
            fallos += 1
            continue
        if math.isfinite(valor):
            valores.append(valor)
        else:
            fallos += 1
    if fallos > veces * 0.2 or len(valores) < 10:
        return None
    valores.sort()
    ultimo = len(valores) - 1
    return (valores[round(0.975 * ultimo)] - valores[round(0.025 * ultimo)]) / 2
