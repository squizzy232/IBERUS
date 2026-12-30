# DATOS

Tablón de investigación: como el corcho de un detective, pero en una aplicación.
Sueltas imágenes y archivos, los mueves, los unes con flechas y dibujas encima.
Puedes tener varios escritorios, uno por investigación.

## Instalación

Python 3.10+ con tkinter.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python interfaz.py
```

Para pegar **imágenes** con Ctrl+V (capturas de pantalla) en Linux hace falta
`wl-clipboard` (Wayland) o `xclip` (X11). Sin eso, Ctrl+V pega texto como nota.

## Uso

| Herramienta | Tecla | Qué hace |
|---|---|---|
| Mover | V | Arrastrar elementos; arrastrar el fondo para moverte; esquina morada para cambiar el tamaño |
| Nota | N | Clic para poner una nota y escribir |
| → Flecha / — Línea | C | Con uno marcado, clic en un elemento y luego en otro los une (otra vez el botón: vuelve a Mover) |
| Dibujar | D | Garabatos a mano alzada |
| Goma | E | Borra dibujos |

- **Soltar archivos**: imágenes se ven tal cual, los textos (`.txt`, `.md`…) como tarjeta
  con su contenido, lo demás como icono. Las URLs que sueltes se convierten en notas.
- **Info de una foto**: clic derecho en una imagen (soltada, pegada o mandada desde el Mapa)
  → *Añadir info debajo*. Sale en una franja bajo la foto, que crece lo justo para que se lea;
  doble clic en ella para cambiarla y, si la dejas vacía, desaparece.
- **Bases de datos**: un `.csv`, `.json`, `.db`/`.sqlite` o volcado `.sql` (MySQL, PostgreSQL,
  SQL Server) se importa solo y sale como tarjeta con sus filas. Doble clic: se abre en una
  tabla donde puedes buscar cualquier trozo de texto en todas las columnas. Elige filas y
  pulsa **Al tablón**: cada una se convierte en una persona unida a su base con una flecha.
  Con clic derecho → *Abrir en el panel lateral*, el buscador se abre en una columna a la
  derecha del tablón. En los dos se puede elegir en qué columna buscar (o en todas).
- **Bases de una identidad**: suelta encima de ella uno o varios de esos archivos (también desde el
  Baúl) y quedan a su lado, unidos con una flecha.
- **Doble clic**: en una nota, escribir; en un archivo, abrirlo; en una conexión, ponerle texto
  ("usa el email"); en el fondo, nota nueva.
- **Colores**: elige uno para lo próximo que dibujes o conectes. Si hay una nota, conexión o
  dibujo seleccionado, le cambia el color.
- **Rueda**: zoom. **Rueda pulsada**: moverte con cualquier herramienta.
- **Clic derecho**: menú con más opciones.
- **Baúl** (en la suite): todo lo que pones aquí entra también en el Baúl, y lo que borras
  de aquí se queda allí (antes de borrar, se le pasa). Si algo se borra desde el Baúl, se
  va también de aquí; entonces deshacer (Ctrl+Z) empieza de cero, para no traerlo de vuelta.
- **Ctrl+Z / Ctrl+Y**: deshacer / rehacer. **Supr**: borrar lo seleccionado.
  **Ctrl+0**: encuadrar todo. **Esc**: cancelar.

Todo se guarda solo. Los archivos que sueltas se **copian** a la carpeta `archivos/`, así que
puedes borrar el original.

## Estructura

| Archivo | |
|---|---|
| `interfaz.py` | Ventana: escritorios y barra de herramientas |
| `lienzo.py` | El tablón: dibujar, ratón, zoom, deshacer |
| `basedatos.py` | SQLite (`tablones.db`) |
| `archivos.py` | Copiar, reconocer y abrir los archivos soltados |
| `bases_de_datos.py` | Importar y buscar en bases de datos. Va aparte, con su propio `bases.db`, y funciona sin ventana (`python bases_de_datos.py`) |
| `visor_bases.py` | Ventana para ver una base de datos (también sola: `python visor_bases.py archivo.csv`) |
| `estilo.py` | Colores y botones |

`tablones.db`, `bases.db` y `archivos/` están en el `.gitignore`: pueden tener datos personales.
