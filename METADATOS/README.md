# METADATOS

Lo que esconde una foto: fecha en que se hizo, móvil o cámara, ubicación GPS y
todos los demás metadatos EXIF y XMP (lo que apuntan los programas de edición). Abre también los
HEIC del iPhone. Todo se lee del propio archivo, sin internet.

## Instalación

Python 3.10+ con tkinter.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python interfaz.py
```

## Uso

- Suelta fotos en la ventana o pulsa **＋ Abrir foto** (se pueden abrir varias).
- La fecha lleva su zona horaria (`UTC+02:00`) o, si la foto no la guarda, lo dice.
- **EDICIÓN (XMP)** sale si la foto nombra programas de edición o su historial.
- Arriba sale el resumen: fecha, dispositivo, ubicación GPS, tamaño y la
  **huella SHA-256** del archivo (sirve para demostrar que no se ha modificado).
- **Ver en el mapa** abre la ubicación en OpenStreetMap. Es lo único que usa internet.
- **Guardar informe…** guarda todos los datos en un `.txt`.
- Si una foto no tiene metadatos, lo avisa: redes sociales y WhatsApp suelen borrarlos.

Sin ventana: `python metadatos.py foto.jpg`

## Estructura

| Archivo | |
|---|---|
| `interfaz.py` | La ventana |
| `metadatos.py` | Leer los metadatos y montar el informe (no sabe nada de la ventana) |
| `estilo.py` | Colores y botones (copia del de DATOS) |
