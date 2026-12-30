# REDES

Las webs oficiales de **Instagram**, **Twitter** (X), **YouTube** y **LinkedIn** dentro de la
suite y con **tu cuenta**. Se abre en el panel lateral, con el botón **REDES SOCIALES**.

Arriba hay una pestaña por red. A la derecha, ← y → van a la página de antes y a la de después. La que dejas sigue abierta por detrás. Cada una solo enseña
su web, sin barra de direcciones: cualquier otro enlace se abre en tu navegador de siempre.
Para ir a cualquier sitio está NAVEGADOR.

## Instalación

Usa el **Qt del sistema**, porque el que se instala con pip no trae H.264 ni AAC y sin ellos
no se ven los vídeos de Instagram, Twitter y LinkedIn. En Arch o CachyOS:

```bash
sudo pacman -S pyside6 qt6-webengine
python -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
```

## Uso

- La primera vez cada red te pide iniciar sesión; lo más seguro es con usuario y contraseña.
  Google, Apple, Microsoft o Facebook pueden negarse en un navegador metido en otra aplicación.
  En YouTube no hay otra forma que la cuenta de Google: si no te deja, se puede ver sin cuenta.
- Las sesiones se quedan en `perfil/<red>/`. **No las compartas ni las subas a ningún sitio**:
  quien las tenga entra en tus cuentas. Para cerrar sesión, hazlo desde la propia web.
- Para subir una foto o un vídeo, suéltalo encima desde el Baúl o el explorador.
- Si falla, `perfil/<red>.log` dice por qué.

## Obtener mutuals (Instagram)

En la suite, con Instagram en el panel y un perfil abierto, el botón **Obtener mutuals**
(junto al título del panel) saca sus listas de seguidores y seguidos como lo harías tú:
pulsa en la lista, la baja con la rueda hasta el final (a golpes irregulares) y la cierra,
con 5 segundos o más entre cada cosa (`mutuals_ig.py`: `PAUSA`, `DESCANSO`...). Abajo sale
cómo va y un botón **Parar**. Al acabar, las guarda como `.har` en `perfil/mutuals/` y abre
MUTUALS con la ventana de perfil nuevo ya rellena.

La página no se toca: los nombres se leen desde un mundo aparte y el ratón, la rueda y el
teclado son eventos como los tuyos. Aun así, **Instagram puede limitar o bloquear cuentas
que automatizan cosas**: mejor no hacerlo muy seguido ni con listas enormes. Con listas
grandes tarda: unos minutos por cada pocos cientos de nombres.
