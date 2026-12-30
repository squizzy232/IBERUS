"""El menú del clic derecho del navegador: lo que toque según dónde se pulse (un enlace, una imagen,
texto marcado, un campo de escribir o nada de eso).

El de las demás herramientas con web es copiar.py; este usa su aspecto y su idioma.
"""
import copiar

# español -> (inglés, francés, alemán, ruso, árabe)
TEXTOS = {
    "Abrir en red social ({})": ("Open in social network ({})", "Ouvrir dans le réseau social ({})",
                                 "Im sozialen Netz öffnen ({})", "Открыть в соцсети ({})",
                                 "فتح في شبكة التواصل ({})"),
    "Abrir": ("Open", "Ouvrir", "Öffnen", "Открыть", "فتح"),
    "Abrir en la pestaña": ("Open in tab", "Ouvrir dans l'onglet", "In Tab öffnen", "Открыть во вкладке",
                            "فتح في علامة التبويب"),
    "Copiar enlace": ("Copy link", "Copier le lien", "Link kopieren", "Копировать ссылку", "نسخ الرابط"),
    "Guardar enlace": ("Save link", "Enregistrer le lien", "Link speichern", "Сохранить ссылку", "حفظ الرابط"),
    "Copiar imagen": ("Copy image", "Copier l'image", "Bild kopieren", "Копировать картинку", "نسخ الصورة"),
    "Guardar imagen": ("Save image", "Enregistrer l'image", "Bild speichern", "Сохранить картинку", "حفظ الصورة"),
    "Cortar": ("Cut", "Couper", "Ausschneiden", "Вырезать", "قص"),
    "Copiar": ("Copy", "Copier", "Kopieren", "Копировать", "نسخ"),
    "Pegar": ("Paste", "Coller", "Einfügen", "Вставить", "لصق"),
    "Seleccionar todo": ("Select all", "Tout sélectionner", "Alles auswählen", "Выделить всё", "تحديد الكل"),
    "Atrás": ("Back", "Précédent", "Zurück", "Назад", "رجوع"),
    "Adelante": ("Forward", "Suivant", "Vorwärts", "Вперёд", "تقدم"),
    "Recargar": ("Reload", "Actualiser", "Neu laden", "Обновить", "إعادة التحميل"),
}
IDIOMAS = ("en", "fr", "de", "ru", "ar")
ESTILO = copiar.ESTILO + """
QMenu::item:disabled { color: #5d5573; background: transparent; }
QMenu::separator { height: 1px; background: #322a47; margin: 4px 8px; }"""


def texto(cual, idioma):
    return TEXTOS[cual][IDIOMAS.index(idioma)] if idioma in IDIOMAS else cual


def crear(padre, idioma, hacer, enlace=False, red=None, pestanas=(), imagen=False, marcado=False, campo=False,
          atras=False, adelante=False):
    """El QMenu. hacer(qué, *datos): lo que se llama al elegir algo. enlace, imagen, marcado y campo:
    lo que hay donde se ha pulsado. red: el nombre de la red social del enlace o, si no se
    ha pulsado en uno, de la página. pestanas: los números
    de las otras."""
    from qtpy.QtWidgets import QMenu

    menu = QMenu(padre)
    menu.setStyleSheet(ESTILO)

    def poner(cual, que, *datos, encendido=True):
        accion = menu.addAction(texto(cual, idioma))
        accion.setData(que)
        accion.setEnabled(encendido)
        accion.triggered.connect(lambda *_: hacer(que, *datos))
        return accion

    if red:
        accion = poner("Abrir en red social ({})", "red")
        # En árabe, con las marcas de que se lee de derecha a izquierda: si no, la red sale en el otro lado
        rotulo = accion.text().format(red)
        accion.setText(f"\u202b{rotulo}\u202c" if idioma == "ar" else rotulo)
        if not enlace:
            menu.addSeparator()
    if enlace:
        poner("Abrir", "abrir")
        if pestanas:
            otras = menu.addMenu(texto("Abrir en la pestaña", idioma))
            otras.setStyleSheet(ESTILO)
            otras.menuAction().setData("pestana")
            for n in pestanas:
                otras.addAction(str(n)).triggered.connect(lambda *_, n=n: hacer("pestana", n))
        poner("Copiar enlace", "copiar_enlace")
        poner("Guardar enlace", "guardar_enlace")
    if imagen:
        menu.addSeparator()
        poner("Copiar imagen", "copiar_imagen")
        poner("Guardar imagen", "guardar_imagen")
    if marcado or campo:
        menu.addSeparator()
        if campo:
            poner("Cortar", "cortar", encendido=marcado)
        poner("Copiar", "copiar", encendido=marcado)
        if campo:
            poner("Pegar", "pegar")
            poner("Seleccionar todo", "todo")
    if not (enlace or imagen or marcado or campo):
        poner("Atrás", "atras", encendido=atras)
        poner("Adelante", "adelante", encendido=adelante)
        poner("Recargar", "recargar")
    return menu
