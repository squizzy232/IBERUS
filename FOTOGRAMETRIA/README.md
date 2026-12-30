# FOTOGRAMETRIA

Medir en una foto a partir de algo de medida conocida (fotogrametría de una sola foto,
o mensuración fotográfica). Todo se hace en el propio ordenador, sin internet.

## Instalación

Python 3.10+ con tkinter. Usa lo mismo que METADATOS (Pillow y tkinterdnd2); en la suite,
`.venv` es un enlace al de METADATOS.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python interfaz.py [foto]
```

## Uso

Primero, una **referencia** (algo cuya medida sabes):

- **Escala**: una línea sobre algo de medida conocida, y le escribes lo que mide. Con
  ella, **Distancia** mide lo que está en el mismo plano y a la misma distancia de la
  cámara (una fachada de frente, un documento...). Es una regla de tres: si lo que mides
  está más lejos o torcido respecto a la escala, sale mal.
- **Perspectiva**: las 4 esquinas de algo rectangular del suelo (una baldosa, una plaza de
  aparcamiento, un paso de cebra...), y lo que miden sus lados (A, de la 1 a la 2, y B). Con
  ella, **VER → Desde arriba** enseña el suelo como en un plano: ahí, Distancia y Ángulo
  miden de verdad cualquier cosa del suelo, aunque esté lejos o torcida.
  Si no sabes lo que mide, déjalo vacío: no servirá para el suelo, pero sí para las alturas.
- **Horizonte**: si no hay nada rectangular en el suelo pero se ve el horizonte (el mar,
  una llanura), una línea encima.

Luego, lo que quieras medir:

- **Distancia**: con la escala, o desde arriba con la perspectiva. Sin ninguna, en píxeles.
- **Altura** (con perspectiva u horizonte; si no, en gris): de algo que está de pie en el suelo, desde donde lo toca hasta arriba (la
  línea se pone sola en la vertical). Se compara con otra cosa vertical de altura conocida
  (la primera que mides, si no hay otra manera: te pregunta cuánto mide), usando el
  horizonte y el punto de fuga de las verticales. Si la perspectiva tiene medidas y la
  cámara se puede calibrar, no hace falta comparar con nada. Al lado del horizonte sale
  **a qué altura estaba la cámara**.
- **Ángulo**: tres puntos (el del medio es el vértice). En la foto es el ángulo que se ve;
  desde arriba, el de verdad en el suelo.

Cada medida lleva su **margen** (`1,75 m  ± 12 cm`): lo que puede cambiar por no haber
marcado los puntos exactos. Se calcula repitiendo la medida con los puntos movidos al
azar lo que se puede fallar al marcarlos (un píxel de la pantalla, según el zoom que
tuvieras): es el intervalo en el que cae el 95 % de las veces. Con más zoom al marcar, menos
margen. No cuenta los errores de la propia referencia (si lo que dices que mide 2 m mide
1,98) ni que algo no esté de verdad en el suelo o vertical.

- **Rueda**: zoom. **Arrastrar** con el botón derecho o el del medio (o con el izquierdo,
  sin herramienta): moverse. **Encuadrar**: toda la imagen.
- Con una herramienta elegida se marca; si se empieza cerca de un punto que ya hay, se
  engancha a él. Sin herramienta (**Esc**), los puntos se mueven arrastrándolos.
  Al marcar o mover un punto sale una **lupa**.
- **Clic derecho** en una medida: cambiar lo que mide la referencia, usar una altura como
  referencia, o borrarla. **Supr**: borrar la elegida. **Ctrl+Z** / **Ctrl+Y**.
- **Guardar imagen…**: la foto (o el suelo desde arriba) a su tamaño, con las medidas
  dibujadas. **Mandar al tablón**: lo mismo, a un escritorio del Tablón.

## Lo que se supone

Como casi todos los programas de esto: que el centro óptico está en el centro de la foto
(es decir, que la foto no está recortada) y que los píxeles son cuadrados. La distorsión
del objetivo (las rectas que salen curvas en un gran angular) no se corrige.

Para las alturas hace falta saber hacia dónde caen las verticales. Si la foto trae la
distancia focal (EXIF), se calcula con ella; si no, con el rectángulo de la perspectiva.
Con el horizonte dibujado a mano y sin focal, se supone que la cámara estaba recta (sin
mirar hacia arriba ni hacia abajo): si no lo estaba, la altura sale algo desviada.

## Cómo se calcula

- Perspectiva: homografía de las 4 esquinas (DLT normalizada de Hartley).
- Alturas: *Single View Metrology* (Criminisi, Reid y Zisserman, 2000), con la recta de
  fuga del suelo y el punto de fuga de las verticales.
- Focal y posición de la cámara: de la homografía (Zhang), con el centro óptico conocido.

## Estructura

| Archivo | |
|---|---|
| `interfaz.py` | La ventana |
| `geometria.py` | Las cuentas (no sabe nada de la ventana) |
| `unidades.py` | Las medidas en texto (1,78 m · 5.84 ft) y leer lo que se escribe |
| `al_tablon.py` | Mandar la imagen al Tablón (copia del de MAPA) |
| `estilo.py`, `idioma.py` | Colores y botones, y los idiomas (copias de los de DATOS) |
