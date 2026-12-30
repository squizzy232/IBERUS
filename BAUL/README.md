# BAÚL

Todo lo de la suite en un sitio, y **el baúl manda**:

- Lo que pones en el **Tablón** (imágenes, bases de datos, PDF, textos, notas, fichas
  de persona…) **entra solo en el baúl**.
- Si lo **borras del Tablón**, en el baúl **se queda**.
- Si lo **borras del baúl** (clic derecho → *Borrar*), **se borra de todo**: también del
  Tablón, con sus flechas.
- Lo que **sueltas dentro** del baúl (desde el explorador) se guarda en él.
- Algo idéntico a lo que ya hay (mismo contenido; en las notas, mismo texto) no se
  repite: deshacer en el Tablón o poner otra vez la misma imagen no lo clona aquí.

En la suite es un **cajón abajo**: se abre y se cierra con **ARCHIVOS → 📦 Baúl** y se
queda abierto aunque cambies de herramienta. Aunque esté cerrado, el baúl va por
detrás desde que abres la suite, recogiendo lo que pase en el Tablón. Y el Tablón, antes
de borrar algo, se lo pasa al baúl: así no se pierde nada aunque el baúl no esté abierto.
Si algo falla dentro del baúl, queda apuntado en `baul.log` y el baúl sigue.

- **Debajo de cada cosa** pone en qué escritorio del Tablón está, o *En el baúl* si ya
  solo está aquí.
- **Notas**: un pósit que se lee en la propia tarjeta (con poco texto, letra grande;
  cuanto más texto, más pequeña). Mientras sigan en el Tablón, si las cambias allí se
  cambian aquí. Doble clic: se abren en grande (con **Copiar texto**).
- **Arrastrar**: abre el panel de la IA (PANEL LATERAL → 💬 IA), agarra algo del baúl y
  suéltalo encima del chat. Los archivos llegan con su nombre; las notas, como `.txt`.
  También se puede soltar en el Tablón.
- **Doble clic**: abre el archivo con el programa que tengas para ese tipo.
- **Filtros y búsqueda**: por tipo, y por nombre, texto o escritorio. A la izquierda del
  buscador, **🗂 Todos ▾** elige en qué escritorio del Tablón buscar (o en todos): salen
  solo las cosas que están ahora en él. Lo que borras de un escritorio sigue en el baúl,
  pero sale solo en *Todos* (debajo pone *En el baúl*). Los números de los filtros
  cuentan solo lo de ese escritorio.

Dónde se guarda: `guardados/` (los archivos, con su nombre; los del Tablón son un enlace
al suyo y no ocupan el doble) y `baul.db` (las notas y qué cosa es cada elemento del
Tablón). Borrar a mano un archivo de `guardados/` lo quita del baúl.

## Instalación

Python 3.10+ con tkinter.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python interfaz.py
```

## Cómo llega al chat

Dentro de la suite, el arrastre lo hace el baúl mismo y al soltar le dice a la suite
dónde (por su canal de avisos, ver `SUITE/suite.py`). La suite se lo pasa al panel de
la IA, y su navegador lo suelta en la página como si lo hubieras soltado tú encima.
El arrastrar y soltar normal entre programas no llega: la suite se queda con todo lo
que se suelta en su ventana.

Abierto suelto, fuera de la suite, usa ese arrastre normal: se puede soltar en
cualquier programa que acepte archivos.

## Estructura

| Archivo | |
|---|---|
| `interfaz.py` | La ventana: filtros, tarjetas y arrastrar |
| `baul.py` | Lo que hay en el baúl: se pone al día con el Tablón, mete y borra |
| `estilo.py` | Colores y botones (copia del de DATOS) |
