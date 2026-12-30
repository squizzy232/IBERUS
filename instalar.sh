#!/usr/bin/env bash
# Prepara IBERUS y lo pone en el menú de aplicaciones.
#   bash instalar.sh            instalar (o reparar: se puede repetir sin perder nada)
#   bash instalar.sh --quitar   sacarlo del menú
# Todo se queda en esta carpeta, menos el acceso del menú. No usa sudo ni toca el sistema.
set -u
cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" || exit 1
RAIZ=$PWD
REGISTRO=$RAIZ/instalar.log
MENU=${XDG_DATA_HOME:-$HOME/.local/share}/applications/iberus.desktop

fallo() { printf '\n%s\n' "$*" >&2; exit 1; }

quitar() {
  rm -f "$MENU"
  echo "IBERUS ya no está en el menú."
  echo "Para borrarlo del todo, borra esta carpeta (dentro van también tus tablones y sesiones):"
  echo "  $RAIZ"
}

# ---------- Lo que tiene que haber en el sistema ----------
paquetes() {  # con qué se instala lo que falta, según el Linux
  if command -v pacman >/dev/null; then
    echo "  sudo pacman -S --needed python tk libx11 libxfixes fontconfig xcb-util-cursor"
  elif command -v apt-get >/dev/null; then
    echo "  sudo apt install python3 python3-tk python3-venv libx11-6 libxfixes3 libfontconfig1 libxcb-cursor0"
  elif command -v dnf >/dev/null; then
    echo "  sudo dnf install python3 python3-tkinter libX11 libXfixes fontconfig xcb-util-cursor"
  elif command -v zypper >/dev/null; then
    echo "  sudo zypper install python3 python3-tk libX11-6 libXfixes3 fontconfig libxcb-cursor0"
  else
    echo "  Python 3.10 o más nuevo con tkinter y venv, libX11, libXfixes, fontconfig y libxcb-cursor"
  fi
}

qt_del_sistema() {  # el Qt con vídeo que usa Redes sociales, si está
  "$PYTHON" -c 'from PySide6 import QtWebEngineWidgets' 2>/dev/null ||
    "$PYTHON" -c 'from PyQt6 import QtWebEngineWidgets' 2>/dev/null
}

paquetes_qt() {
  if command -v pacman >/dev/null; then echo "  sudo pacman -S --needed pyside6 qt6-webengine"
  elif command -v apt-get >/dev/null; then echo "  sudo apt install python3-pyqt6.qtwebengine"
  elif command -v dnf >/dev/null; then echo "  sudo dnf install python3-pyqt6-webengine"
  else echo "  PySide6 o PyQt6 con Qt WebEngine, de los paquetes de tu Linux"
  fi
}

comprobar() {
  [ "$(uname -s)" = Linux ] || fallo "IBERUS solo funciona en Linux."
  [ "$(id -u)" != 0 ] || fallo "No lo instales como root: usa tu usuario de siempre, sin sudo."
  PYTHON=$(command -v python3) || fallo "Falta Python. Instala esto y vuelve a lanzar el instalador:
$(paquetes)"
  local falta
  falta=$("$PYTHON" - <<'PY'
import ctypes
import sys
falta = []
if sys.version_info < (3, 10):
    falta.append(f"Python 3.10 o más nuevo (tienes {sys.version_info[0]}.{sys.version_info[1]})")
for modulo, nombre in (("tkinter", "tkinter"), ("ensurepip", "venv")):
    try:
        __import__(modulo)
    except ImportError:
        falta.append(nombre)
for libreria in ("libX11.so.6", "libXfixes.so.3", "libfontconfig.so.1", "libxcb-cursor.so.0"):
    try:
        ctypes.CDLL(libreria)
    except OSError:
        falta.append(libreria)
print(", ".join(falta))
PY
) || fallo "Tu Python no funciona bien."
  [ -z "$falta" ] || fallo "Falta: $falta

Instala esto y vuelve a lanzar el instalador:
$(paquetes)"
}

# ---------- Las librerías de cada herramienta ----------
# preparar NOMBRE CARPETA PRUEBA [OTRA CARPETA...]: las otras usan lo mismo que la primera
preparar() {
  local nombre=$1 primera=$2 prueba=$3 c opciones=() pide=()
  shift 3
  printf 'Preparando %s... ' "$nombre"
  [ "$primera" = REDES ] && opciones=(--system-site-packages)
  local entorno="$RAIZ/$primera/.venv"
  for c in "$primera" "$@"; do
    [ -f "$RAIZ/$c/requirements.txt" ] && pide+=(-r "$RAIZ/$c/requirements.txt")
  done
  {
    printf '\n===== %s\n' "$nombre"
    [ -L "$entorno" ] && rm -f "$entorno"
    # Si es de otra versión de Python (el sistema se ha actualizado) o está a medias, de cero
    if [ -d "$entorno" ] && [ "$("$entorno/bin/python" -c 'import pip, sys; print(sys.version_info[:2])')" != \
                              "$("$PYTHON" -c 'import sys; print(sys.version_info[:2])')" ]; then
      rm -rf "$entorno"
    fi
    { [ -d "$entorno" ] || "$PYTHON" -m venv "${opciones[@]}" "$entorno"; } &&
      "$entorno/bin/python" -m pip install --disable-pip-version-check --no-input "${pide[@]}" &&
      (cd "$RAIZ/$primera" && QT_QPA_PLATFORM=offscreen "$entorno/bin/python" -B -c "$prueba")
  } >>"$REGISTRO" 2>&1 || {
    echo "ha fallado"
    printf '\n%s\n' "Lo último que ha dicho:" >&2
    tail -n 8 "$REGISTRO" >&2
    fallo "Mira que tengas internet y sitio en el disco (hacen falta unos 2 GB) y vuelve a lanzarlo: sigue por donde iba.
Está todo en $REGISTRO"
  }
  for c in "$@"; do compartir "$c" "$primera"; done
  echo "listo"
}

compartir() {  # compartir CARPETA PRIMERA: el entorno de una es el de la otra
  rm -rf "${RAIZ:?}/$1/.venv"
  ln -s "../$2/.venv" "$RAIZ/$1/.venv"
}

# ---------- El menú ----------
en_el_menu() {
  local ruta
  # Entre comillas, como pide el formato: con \ delante de " ` $ y \, y los % dobles
  ruta=$(printf '%s' "$RAIZ/SUITE" | sed -e 's/[\\"`$]/\\&/g' -e 's/\\/\\\\/g' -e 's/%/%%/g')
  mkdir -p "$(dirname "$MENU")" || return 1
  cat >"$MENU" <<FIN
[Desktop Entry]
Type=Application
Name=IBERUS
Comment=Suite de investigación con fuentes abiertas (OSINT)
Exec="$ruta/.venv/bin/python" "$ruta/suite.py"
Icon=$(printf '%s' "$RAIZ/SUITE/iconos/iberus-256.png" | sed 's/\\/\\\\/g')
Terminal=false
Categories=Utility;
FIN
  command -v update-desktop-database >/dev/null && update-desktop-database "$(dirname "$MENU")" 2>/dev/null
  return 0
}

case ${1:-} in
  --quitar) quitar; exit 0 ;;
  "") ;;
  *) fallo "Uso: bash instalar.sh [--quitar]" ;;
esac

printf 'Comprobando tu sistema... '
comprobar
echo "bien"
: >"$REGISTRO" || fallo "No se puede escribir en esta carpeta: $RAIZ"
echo "Ahora se descargan las librerías. Puede tardar un rato."

SIN_WEB="import tkinterdnd2, PIL.Image, PIL.ImageTk"
WEB="from PyQt6 import QtWebEngineWidgets; import webview.platforms.qt, qtpy.QtWebEngineWidgets, tkinterdnd2"
preparar "la suite y sus herramientas" SUITE "$SIN_WEB" BAUL DATOS FOTOGRAMETRIA METADATOS MUTUALS
preparar "Kerminal" "KERMINAL(version IBERUS)" "import wcwidth, pyte"
preparar "Rastrear" USUARIOS "import busqueda; busqueda.comprobar()"
preparar "el Navegador, el Mapa, Drive y la IA" NAVEGADOR "$WEB" MAPA DRIVE IA
con_video=si
if qt_del_sistema; then
  preparar "Redes sociales" REDES "import webview.platforms.qt, tkinterdnd2"
else  # con el Qt del Navegador: va, pero sin vídeos
  con_video=no
  compartir REDES NAVEGADOR
fi
# Al descomprimir un ZIP se puede perder el permiso para ejecutarlos
chmod +x NAVEGADOR/tor-portable/tor/tor NAVEGADOR/tor-portable/tor/pluggable_transports/{lyrebird,conjure-client} 2>/dev/null

en_el_menu || fallo "No se ha podido añadir al menú: $MENU"
echo
echo "IBERUS ya está en tu menú de aplicaciones."
echo "Si mueves esta carpeta de sitio, vuelve a lanzar el instalador."
if [ $con_video = no ]; then
  printf '\n%s\n' "En Redes sociales no se verán algunos vídeos. Para verlos, instala esto y vuelve a lanzar el instalador:"
  paquetes_qt
fi
if ! command -v wl-copy >/dev/null && ! command -v xclip >/dev/null; then
  printf '\n%s\n' "Para pegar imágenes en el Tablón, instala wl-clipboard (Wayland) o xclip (X11)."
fi
exit 0
