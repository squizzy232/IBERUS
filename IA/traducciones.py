"""Textos de IA en otros idiomas: "español": ("inglés", "francés", "alemán").

{} es un hueco (un nombre, una fecha...) y {n} un hueco que solo puede ser un número.
Lo usa idioma.py. La web de cada IA sale en el idioma que tengas puesto en tu cuenta.
"""
TEXTOS = {
    "IA": ("AI", "IA", "KI"),
    "Escoge un agente": ("Choose an agent", "Choisissez un agent", "Wähle einen Agenten"),
    "CARGANDO": ("LOADING", "CHARGEMENT", "WIRD GELADEN"),
    "Falta instalar el navegador de IA": ("The AI browser isn't installed",
                                          "Le navigateur de l'IA n'est pas installé",
                                          "Der Browser für die KI ist nicht installiert"),
    "En la carpeta IA: pip install -r requirements.txt": (
        "In the IA folder: pip install -r requirements.txt",
        "Dans le dossier IA : pip install -r requirements.txt",
        "Im Ordner IA: pip install -r requirements.txt"),
    "{} se ha cerrado": ("{} has closed", "{} s'est fermé", "{} wurde geschlossen"),
    "Lo que pasó está en IA/perfil/{}.log": (
        "What happened is in IA/perfil/{}.log",
        "Ce qui s'est passé est dans IA/perfil/{}.log",
        "Was passiert ist, steht in IA/perfil/{}.log"),
    "Reintentar": ("Try again", "Réessayer", "Erneut versuchen"),
}


# Ruso: "español": "ruso" (lo que falte aquí sale en inglés)
TEXTOS_RU = {
    "IA": "ИИ", "Escoge un agente": "Выберите агента", "CARGANDO": "ЗАГРУЗКА",
    "Falta instalar el navegador de IA": "Браузер для ИИ не установлен",
    "En la carpeta IA: pip install -r requirements.txt": "В папке IA: pip install -r requirements.txt",
    "{} se ha cerrado": "{} закрылся", "Lo que pasó está en IA/perfil/{}.log": "Что произошло — в IA/perfil/{}.log",
    "Reintentar": "Повторить",
}

# Árabe estándar: "español": "árabe" (idioma.py le da la forma para Tk; ver arabe.py)
TEXTOS_AR = {
    "IA": "الذكاء الاصطناعي",
    "Escoge un agente": "اختر مساعدًا",
    "CARGANDO": "جارٍ التحميل",
    "Falta instalar el navegador de IA": "متصفح الذكاء الاصطناعي غير مثبّت",
    "En la carpeta IA: pip install -r requirements.txt": "في المجلد IA: pip install -r requirements.txt",
    "{} se ha cerrado": "أُغلق {}",
    "Lo que pasó está en IA/perfil/{}.log": "تجد ما حدث في IA/perfil/{}.log",
    "Reintentar": "إعادة المحاولة",
}
