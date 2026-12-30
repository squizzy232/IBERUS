# Navegador

Un **Chromium básico** dentro de la suite, para ir a cualquier web sin salir de ella.
En la suite se despliega al lado de la columna de la izquierda con el botón
**🧭 Navegador**, en PANEL LATERAL. Comparte el panel con la IA: se ve uno cada vez, y
el que dejas de ver sigue abierto por detrás, con su web.

Arriba tiene la barra de siempre:

- **←** y **→**: atrás y adelante.
- **↻**: recargar. Mientras carga, se convierte en **✕**, que sirve para parar.
- **⌂**: vuelve a Google.
- **La barra de direcciones**: escribe una web (`boe.es`, `https://...`) o lo que quieras
  buscar, y pulsa Intro. Lo que no es una web se busca en Google.

- **Google ▾ / Tor ▾** (a la derecha): por dónde va.
  - **Google**: lo de siempre, con tus sesiones guardadas en `perfil/`.
  - **Tor**: todo por la red Tor, también los nombres de las webs y WebRTC. Empieza en
    DuckDuckGo y busca ahí (Google, por Tor, no para de pedir captchas), abre webs `.onion`
    y no guarda nada: ni cookies, ni historial, ni sesiones. Usa el Tor del sistema si ya
    está en marcha (puerto 9050) y, si no, arranca el que viene con IBERUS en
    `tor-portable/` (no hace falta instalar nada; ver su `LEEME.txt`) mientras lo usas. No es el Tor Browser: oculta tu IP, pero
    una web puede reconocer el navegador.

Atajos dentro de la web:

| Atajo | Qué hace |
|---|---|
| **Ctrl+L** | Ir a la barra |
| **Alt+←** / **Alt+→** | Atrás / adelante |
| **F5** o **Ctrl+R** | Recargar |

Son **cuatro pestañas**, con los botones **1**, **2**, **3** y **4** junto al título. Cada una es
un navegador aparte: su web, su historial, sus sesiones y su Google o Tor. Se abren la primera
vez que las pulsas, y las que no ves siguen por detrás. La 1 guarda lo suyo en `perfil/` y las
demás en `perfil/pestana2`, `perfil/pestana3` y `perfil/pestana4`.

Lo que se abriría en otra pestaña o ventana se abre en la misma (y con ← vuelves).

Lo que descargas va a tu carpeta de **Descargas**. Debajo de la barra sale un aviso
mientras se descarga y cuando acaba.

Para subir archivos a una web, suéltalos encima, desde el **📦 Baúl** de la suite o desde
el explorador de archivos.

## Instalación

Python 3.10+ con tkinter.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python interfaz.py
```

`requirements.txt` instala Qt WebEngine, que trae su propio Chromium: ocupa unos 550 MB.

En Linux el navegador se mete en la ventana a través de X11. En Wayland funciona igual
gracias a XWayland, que es por donde va también Tk.

## Uso

- Se presenta a las webs como un Chrome normal de su misma versión, sin la marca de Qt,
  para que webs como Google no salgan peor.
- Las cookies y las sesiones se quedan en `perfil/`. Si inicias sesión en una web, se
  acuerda la próxima vez. **No compartas esa carpeta ni la subas a ningún sitio**: quien la
  tenga entra en tus cuentas. Para cerrar todas las sesiones, borra `perfil/`.
- Algunas webs (sobre todo las de iniciar sesión con Google) pueden negarse a funcionar en
  un navegador metido dentro de otra aplicación.
- Si falla, `perfil/navegador.log` dice por qué.

## Estructura

| Archivo | |
|---|---|
| `interfaz.py` | La ventana: la barra de arriba y el hueco donde va la web |
| `navegador.py` | El navegador (Qt WebEngine), en otro proceso. Va a lo que le pide la barra y le cuenta adónde ha ido |
| `menu_web.py` | El menú del clic derecho, con sus textos en cada idioma |
| `enlaces.py` | Adónde lleva de verdad un enlace de un buscador, y de qué red social es |
| `estilo.py` | Colores y botones (copia del de DATOS) |
