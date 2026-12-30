"""Textos de MAPA en otros idiomas: "español": ("inglés", "francés", "alemán").

{} es un hueco (un nombre, una fecha...) y {n} un hueco que solo puede ser un número.
Lo usa idioma.py. Google Maps se traduce solo: se le pide en el idioma elegido.
"""
TEXTOS = {
    "No se pudo copiar": ("Could not copy", "Copie impossible", "Kopieren nicht möglich"),
    "Captura copiada": ("Screenshot copied", "Capture copiée", "Screenshot kopiert"),
    "📋  Copiar": ("📋  Copy", "📋  Copier", "📋  Kopieren"),
    # Ventana
    "Mapa": ("Map", "Carte", "Karte"),
    "MAPA": ("MAP", "CARTE", "KARTE"),
    "CARGANDO": ("LOADING", "CHARGEMENT", "WIRD GELADEN"),

    # Barra de herramientas: captura
    "Captura": ("Screenshot", "Capture", "Screenshot"),
    "Arrastra para elegir el recuadro  ·  Esc para cancelar": (
        "Drag to choose the area  ·  Esc to cancel",
        "Faites glisser pour choisir la zone  ·  Échap pour annuler",
        "Ziehen, um den Bereich zu wählen  ·  Esc zum Abbrechen"),
    "💾  Guardar en el ordenador": ("💾  Save to computer", "💾  Enregistrer sur l'ordinateur",
                                   "💾  Auf dem Computer speichern"),
    "🗂  Mandar al tablón": ("🗂  Send to board", "🗂  Envoyer au tableau", "🗂  An die Pinnwand"),
    "Cancelar": ("Cancel", "Annuler", "Abbrechen"),
    "Aceptar": ("OK", "OK", "OK"),
    "＋ Nuevo escritorio": ("＋ New desk", "＋ Nouveau bureau", "＋ Neuer Schreibtisch"),
    "Nombre del escritorio nuevo": ("Name of the new desk", "Nom du nouveau bureau",
                                    "Name des neuen Schreibtischs"),
    "Guardar captura": ("Save screenshot", "Enregistrer la capture", "Screenshot speichern"),
    "Imagen PNG": ("PNG image", "Image PNG", "PNG-Bild"),
    "Captura guardada en {}": ("Screenshot saved to {}", "Capture enregistrée dans {}",
                               "Screenshot gespeichert unter {}"),
    "Captura mandada al tablón: {}": ("Screenshot sent to the board: {}",
                                      "Capture envoyée au tableau : {}",
                                      "Screenshot an die Pinnwand geschickt: {}"),
    "No se pudo sacar la captura": ("Couldn't take the screenshot", "Impossible de faire la capture",
                                    "Screenshot fehlgeschlagen"),
    "No se pudo guardar": ("Couldn't save", "Impossible d'enregistrer", "Speichern fehlgeschlagen"),
    "No está el tablón": ("The board isn't there", "Le tableau est introuvable",
                          "Die Pinnwand fehlt"),
    "No se encuentra la carpeta DATOS al lado de MAPA.": (
        "The DATOS folder isn't next to MAPA.",
        "Le dossier DATOS n'est pas à côté de MAPA.",
        "Der Ordner DATOS liegt nicht neben MAPA."),
    "No se pudo abrir el tablón": ("Couldn't open the board", "Impossible d'ouvrir le tableau",
                                   "Pinnwand konnte nicht geöffnet werden"),
    "No se pudo mandar al tablón": ("Couldn't send it to the board",
                                    "Impossible de l'envoyer au tableau",
                                    "Konnte nicht an die Pinnwand geschickt werden"),

    # Si falla
    "Falta instalar el navegador del mapa": ("The map's browser isn't installed",
                                             "Le navigateur de la carte n'est pas installé",
                                             "Der Browser für die Karte ist nicht installiert"),
    "En la carpeta MAPA: pip install -r requirements.txt": (
        "In the MAPA folder: pip install -r requirements.txt",
        "Dans le dossier MAPA : pip install -r requirements.txt",
        "Im Ordner MAPA: pip install -r requirements.txt"),
    "Google Maps se ha cerrado": ("Google Maps has closed", "Google Maps s'est fermé",
                                  "Google Maps wurde geschlossen"),
    "Lo que pasó está en MAPA/perfil/navegador.log": (
        "What happened is in MAPA/perfil/navegador.log",
        "Ce qui s'est passé est dans MAPA/perfil/navegador.log",
        "Was passiert ist, steht in MAPA/perfil/navegador.log"),
    "Reintentar": ("Try again", "Réessayer", "Erneut versuchen"),
}


# Ruso: "español": "ruso" (lo que falte aquí sale en inglés)
TEXTOS_RU = {
    "No se pudo copiar": "Не удалось скопировать",
    "Captura copiada": "Снимок скопирован",
    "📋  Copiar": "📋  Копировать",
    "Mapa": "Карта", "MAPA": "КАРТА", "CARGANDO": "ЗАГРУЗКА", "Captura": "Снимок",
    "Arrastra para elegir el recuadro  ·  Esc para cancelar": "Выделите область мышью  ·  Esc — отмена",
    "💾  Guardar en el ordenador": "💾  Сохранить на компьютер", "🗂  Mandar al tablón": "🗂  Отправить на доску",
    "Cancelar": "Отмена", "Aceptar": "ОК", "＋ Nuevo escritorio": "＋ Новый стол",
    "Nombre del escritorio nuevo": "Название нового стола", "Guardar captura": "Сохранить снимок",
    "Imagen PNG": "Изображение PNG", "Captura guardada en {}": "Снимок сохранён в {}",
    "Captura mandada al tablón: {}": "Снимок отправлен на доску: {}", "No se pudo sacar la captura": "Не удалось сделать снимок",
    "No se pudo guardar": "Не удалось сохранить", "No está el tablón": "Доски нет",
    "No se encuentra la carpeta DATOS al lado de MAPA.": "Рядом с MAPA нет папки DATOS.",
    "No se pudo abrir el tablón": "Не удалось открыть доску", "No se pudo mandar al tablón": "Не удалось отправить на доску",
    "Falta instalar el navegador del mapa": "Браузер для карты не установлен",
    "En la carpeta MAPA: pip install -r requirements.txt": "В папке MAPA: pip install -r requirements.txt",
    "Google Maps se ha cerrado": "Google Maps закрылся",
    "Lo que pasó está en MAPA/perfil/navegador.log": "Что произошло — в MAPA/perfil/navegador.log", "Reintentar": "Повторить",
}

# Árabe estándar: "español": "árabe" (idioma.py le da la forma para Tk; ver arabe.py)
TEXTOS_AR = {
    "No se pudo copiar": "تعذّر النسخ",
    "Captura copiada": "تم نسخ اللقطة",
    "📋  Copiar": "📋  نسخ",
    "Mapa": "الخريطة",
    "MAPA": "الخريطة",
    "CARGANDO": "جارٍ التحميل",
    "Captura": "لقطة شاشة",
    "Arrastra para elegir el recuadro  ·  Esc para cancelar": "اسحب لاختيار المربع  ·  Esc للإلغاء",
    "💾  Guardar en el ordenador": "💾  حفظ على الحاسوب",
    "🗂  Mandar al tablón": "🗂  إرسال إلى اللوحة",
    "Cancelar": "إلغاء",
    "Aceptar": "موافق",
    "＋ Nuevo escritorio": "＋ مكتب جديد",
    "Nombre del escritorio nuevo": "اسم المكتب الجديد",
    "Guardar captura": "حفظ اللقطة",
    "Imagen PNG": "صورة PNG",
    "Captura guardada en {}": "حُفظت اللقطة في {}",
    "Captura mandada al tablón: {}": "أُرسلت اللقطة إلى اللوحة: {}",
    "No se pudo sacar la captura": "تعذّر التقاط الصورة",
    "No se pudo guardar": "تعذّر الحفظ",
    "No está el tablón": "اللوحة غير موجودة",
    "No se encuentra la carpeta DATOS al lado de MAPA.": "المجلد DATOS غير موجود بجانب MAPA.",
    "No se pudo abrir el tablón": "تعذّر فتح اللوحة",
    "No se pudo mandar al tablón": "تعذّر الإرسال إلى اللوحة",
    "Falta instalar el navegador del mapa": "متصفح الخريطة غير مثبّت",
    "En la carpeta MAPA: pip install -r requirements.txt": "في المجلد MAPA: pip install -r requirements.txt",
    "Google Maps se ha cerrado": "أُغلقت خرائط Google",
    "Lo que pasó está en MAPA/perfil/navegador.log": "تجد ما حدث في MAPA/perfil/navegador.log",
    "Reintentar": "إعادة المحاولة",
}
