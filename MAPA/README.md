# MAPA

Google Maps de verdad dentro de la suite: buscar sitios, calles o coordenadas, ver el
satélite, Street View, rutas… Es la web de Google Maps en un navegador metido en la
ventana, así que **usa internet y Google ve lo que buscas**.

## Instalación

Python 3.10+ con tkinter.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python interfaz.py
```

`requirements.txt` instala pywebview con Qt WebEngine, que trae su propio Chromium:
ocupa unos 550 MB.

En Linux el navegador se mete en la ventana a través de X11. En Wayland funciona igual
gracias a XWayland, que es por donde va también Tk.

## Uso

- La primera vez, Google pide aceptar o rechazar sus cookies. Se acuerda.
- **Captura** (en la barra de arriba si se abre solo; dentro de la suite, el botón de su
  columna, que sirve para toda la ventana): el mapa se queda congelado y dibujas con el ratón el
  recuadro que quieres (Esc para cancelar, arrastrar otra vez para repetirlo). Luego:
  - **Guardar en el ordenador**: un `.png` donde elijas.
  - **Mandar al tablón**: eliges el escritorio (o uno nuevo) y entra como una imagen más,
    guardada en `DATOS/archivos/` y en `DATOS/tablones.db`. Si el tablón está abierto,
    aparece sola.
- Sale en el idioma de la suite. Si lo cambias, el mapa se vuelve a cargar en el nuevo
  sin moverse del sitio.
- Las cookies y la caché se guardan en `perfil/`, como en un navegador. No lo compartas:
  ahí queda lo que has buscado. Si el mapa falla, `perfil/navegador.log` dice por qué.

## Estructura

| Archivo | |
|---|---|
| `interfaz.py` | La ventana: la barra de herramientas y el hueco del mapa |
| `navegador.py` | El navegador con Google Maps, en otro proceso (no sabe nada de la ventana) |
| `recorte.py` | Elegir el recuadro de una captura con el ratón |
| `al_tablon.py` | Mandar una captura al tablón (usa el código de DATOS) |
| `estilo.py` | Colores y botones (copia del de DATOS) |
