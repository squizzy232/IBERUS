# Mutuals

Saca los mutuals (seguidores ∩ seguidos) de un perfil de Instagram y de X a partir de
capturas HAR. Cada perfil es una persona, con una pestaña por red.

## Instalación

Python 3.10+ con tkinter.

```bash
git clone <url> mutuals && cd mutuals
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Uso

1. Abre el perfil en el navegador con DevTools → Red (filtro `friendships`).
2. Abre Seguidores y Seguidos y baja hasta el final de cada lista.
3. Guarda todo como HAR (uno con las dos listas o uno por lista).
   En X es igual: abre Seguidores y Siguiendo (filtro `graphql`).
4. Abre el programa, pulsa **＋ Añadir perfil**, ponle nombre y suelta los `.har` en la
   pestaña de su red (si te equivocas de pestaña, se van solos a la suya):

```bash
python interfaz.py
```

Los perfiles quedan guardados en la lista de la izquierda (SQLite en
`mutuals.db`, ignorado por git), con el total de mutuals de todas sus redes. Arriba,
las pestañas **Instagram** y **X** enseñan lo de cada red del perfil elegido. Su @usuario, debajo
del nombre, es un botón que abre su perfil en esa red.
Con doble clic en un perfil, clic derecho → **Editar perfil** o el botón de abajo a la
izquierda se abre su ventana: el nombre y, en cada pestaña, su usuario en esa red y
.har nuevos. Cada vez se guarda una versión nueva sin perder la anterior.

En la lista de mutuals, clic en el nombre abre su Instagram y clic en la
casilla ☐ lo marca (la de la cabecera marca todos los que se ven). Clic
derecho en un usuario: **Seleccionar todo** (los que se ven) o **Quitar la
selección**.
**Añadir al panel** manda los marcados al tablón de DATOS: como una nota con
la lista o como una persona por usuario, en el escritorio que elijas o en
uno nuevo. Sin nadie marcado no se puede (el botón sale apagado; marcado,
dice cuántos). Si el tablón está abierto, aparecen solos.

**Llevar al Tablón**, en la columna de los perfiles (o con clic derecho en uno), lleva el perfil
elegido como una identidad: el nombre que elijas y cada red con su @usuario. Allí se le pueden soltar
encima bases de datos (ver el README de DATOS).

CLI sin interfaz:

```bash
python Funciones.py seguidores.har seguidos.har
```

Si los `.har` tienen listas de varias cuentas no se mezclan: la ventana te deja elegir de cuál es el
perfil, y en la terminal se dice con `--cuenta usuario`.

Cada lista está **completa** (comprobada con el número que dice el perfil), **incompleta** o **sin
comprobar**. Eso solo lo sabe REDES, que lo guarda dentro de sus `.har`; los que guardas tú a mano
son siempre «sin comprobar». Si juntas varios de la misma lista, solo cuenta como completa si entre
todos cuadran con el total. Va por red: en la pestaña, ✔ completas, ⚠ alguna incompleta, ? alguna sin
comprobar y ! si falta una de las dos. Se guarda con el perfil, se ve siempre que lo abres y va con lo que
llevas al Tablón. Lo que tenías guardado de antes sale como «sin comprobar».

El resultado se guarda en el escritorio como `.txt`.

## Privacidad

- Los `.har` llevan tus cookies de sesión: no los compartas. Están en el `.gitignore`.
- Funciona sin conexión: solo lee los `.har`.

## Estructura

| Archivo | |
|---|---|
| `interfaz.py` | GUI (tkinter) |
| `Funciones.py` | Parseo de HAR + CLI |
| `basedatos.py` | Perfiles guardados (SQLite) |
| `al_tablon.py` | Mandar usuarios al tablón de DATOS |

Proyecto personal, sin relación con Meta. Úsalo bajo tu responsabilidad.
