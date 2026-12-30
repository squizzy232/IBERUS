"""El clic derecho en una web con texto marcado: un menú con "Copiar"; y en un campo de
escribir, con "Pegar".

Este archivo es igual en todas las herramientas que llevan un navegador (REDES, IA, DRIVE, MAPA y
NAVEGADOR). Las webs con su propio menú de clic derecho siguen enseñando el suyo.
"""
import sqlite3
from contextlib import closing
from pathlib import Path

AJUSTES = Path(__file__).resolve().parent.parent / "SUITE" / "ajustes.db"  # ver idioma.py
COPIAR = {"es": "Copiar", "en": "Copy", "fr": "Copier", "de": "Kopieren", "ru": "Копировать", "ar": "نسخ"}
PEGAR = {"es": "Pegar", "en": "Paste", "fr": "Coller", "de": "Einfügen", "ru": "Вставить", "ar": "لصق"}
ESTILO = """QMenu { background: #16121f; color: #f1edff; border: 1px solid #322a47; padding: 4px; }
QMenu::item { padding: 6px 22px; } QMenu::item:selected { background: #8b3dff; }"""


def _idioma():
    try:
        with closing(sqlite3.connect(AJUSTES.as_uri() + "?mode=ro", uri=True)) as bd:
            fila = bd.execute("SELECT valor FROM ajustes WHERE clave = 'idioma'").fetchone()
        return fila[0] if fila and fila[0] in COPIAR else "es"
    except sqlite3.Error:
        return "es"


def instalar(vista, sin_marcar=None):
    """vista: el QWebEngineView. sin_marcar(): qué hacer si no hay nada marcado ni es un campo."""
    from qtpy.QtCore import Qt
    from qtpy.QtGui import QCursor
    from qtpy.QtWidgets import QMenu

    def abrir(_punto):
        pagina = vista.page()
        pulsado = vista.lastContextMenuRequest()
        campo = pulsado is not None and pulsado.isContentEditable()
        if not pagina.hasSelection() and not campo:
            if sin_marcar is not None:
                sin_marcar()
            return
        menu = vista.menu_copiar = QMenu(vista)  # guardado: que no se borre
        menu.setStyleSheet(ESTILO)
        idioma = _idioma()
        if pagina.hasSelection():
            menu.addAction(COPIAR[idioma]).triggered.connect(
                lambda *_: pagina.triggerAction(pagina.WebAction.Copy))
        if campo:
            menu.addAction(PEGAR[idioma]).triggered.connect(
                lambda *_: pagina.triggerAction(pagina.WebAction.Paste))
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(QCursor.pos())  # la del ratón: metida en la suite, Qt no sabe bien dónde está

    vista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    vista.customContextMenuRequested.connect(abrir)
