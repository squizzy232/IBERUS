"""Textos del navegador en otros idiomas: "español": ("inglés", "francés", "alemán").

{} es un hueco (un nombre, una fecha...) y {n} un hueco que solo puede ser un número.
Lo usa idioma.py. Las webs salen en el idioma que pidan ellas (normalmente, el del sistema).
"""
TEXTOS = {
    "En {} se abre sin Tor y con tu cuenta. ¿Abrirlo?": (
        "In {} it opens without Tor and with your account. Open it?",
        "Dans {}, il s'ouvre sans Tor et avec votre compte. L'ouvrir ?",
        "In {} wird er ohne Tor und mit deinem Konto geöffnet. Öffnen?"),
    "Esa pestaña no va por Tor. ¿Abrirlo ahí?": (
        "That tab doesn't use Tor. Open it there?",
        "Cet onglet ne passe pas par Tor. L'ouvrir là ?",
        "Dieser Tab nutzt kein Tor. Dort öffnen?"),
    "Navegador": ("Browser", "Navigateur", "Browser"),
    "CARGANDO": ("LOADING", "CHARGEMENT", "WIRD GELADEN"),
    "Falta instalar el navegador": ("The browser isn't installed",
                                    "Le navigateur n'est pas installé",
                                    "Der Browser ist nicht installiert"),
    "En la carpeta NAVEGADOR: pip install -r requirements.txt": (
        "In the NAVEGADOR folder: pip install -r requirements.txt",
        "Dans le dossier NAVEGADOR : pip install -r requirements.txt",
        "Im Ordner NAVEGADOR: pip install -r requirements.txt"),
    "El navegador se ha cerrado": ("The browser has closed", "Le navigateur s'est fermé",
                                   "Der Browser wurde geschlossen"),
    "Lo que pasó está en {}": (
        "What happened is in {}",
        "Ce qui s'est passé est dans {}",
        "Was passiert ist, steht in {}"),
    "Conectando a Tor…": ("Connecting to Tor…", "Connexion à Tor…", "Verbinde mit Tor…"),
    "Falta instalar Tor": ("Tor isn't installed", "Tor n'est pas installé", "Tor ist nicht installiert"),
    "En una terminal: sudo pacman -S tor\n(o el instalador de tu sistema)": (
        "In a terminal: sudo pacman -S tor\n(or your system's installer)",
        "Dans un terminal : sudo pacman -S tor\n(ou l'installateur de votre système)",
        "In einem Terminal: sudo pacman -S tor\n(oder der Installer deines Systems)"),
    "Tor se ha cerrado sin conectar": ("Tor closed without connecting",
                                       "Tor s'est fermé sans se connecter",
                                       "Tor wurde ohne Verbindung beendet"),
    "Comprueba que tienes internet y vuelve a intentarlo": (
        "Check your internet connection and try again",
        "Vérifiez votre connexion internet et réessayez",
        "Prüfe deine Internetverbindung und versuche es erneut"),
    "Reintentar": ("Try again", "Réessayer", "Erneut versuchen"),
    "⬇  Descargando {}…": ("⬇  Downloading {}…", "⬇  Téléchargement de {}…",
                           "⬇  {} wird heruntergeladen…"),
    "✓  {} está en tu carpeta de Descargas": (
        "✓  {} is in your Downloads folder",
        "✓  {} est dans votre dossier Téléchargements",
        "✓  {} ist in deinem Download-Ordner"),
    "✕  No se pudo descargar {}": ("✕  Couldn't download {}", "✕  Impossible de télécharger {}",
                                   "✕  {} konnte nicht heruntergeladen werden"),
}


# Ruso: "español": "ruso" (lo que falte aquí sale en inglés)
TEXTOS_RU = {
    "En {} se abre sin Tor y con tu cuenta. ¿Abrirlo?": "В {} ссылка откроется без Tor и с вашей учётной записью. Открыть?",
    "Esa pestaña no va por Tor. ¿Abrirlo ahí?": "Эта вкладка не использует Tor. Открыть там?",
    "Navegador": "Браузер", "CARGANDO": "ЗАГРУЗКА", "Falta instalar el navegador": "Браузер не установлен",
    "En la carpeta NAVEGADOR: pip install -r requirements.txt": "В папке NAVEGADOR: pip install -r requirements.txt",
    "El navegador se ha cerrado": "Браузер закрылся",
    "Lo que pasó está en {}": "Что произошло — в {}",
    "Conectando a Tor…": "Подключение к Tor…", "Falta instalar Tor": "Tor не установлен",
    "En una terminal: sudo pacman -S tor\n(o el instalador de tu sistema)": "В терминале: sudo pacman -S tor\n(или установщиком вашей системы)",
    "Tor se ha cerrado sin conectar": "Tor закрылся, не подключившись",
    "Comprueba que tienes internet y vuelve a intentarlo": "Проверьте интернет и попробуйте снова",
    "Reintentar": "Повторить", "⬇  Descargando {}…": "⬇  Загрузка {}…",
    "✓  {} está en tu carpeta de Descargas": "✓  {} в вашей папке «Загрузки»",
    "✕  No se pudo descargar {}": "✕  Не удалось загрузить {}",
}

# Árabe estándar: "español": "árabe" (idioma.py le da la forma para Tk; ver arabe.py)
TEXTOS_AR = {
    "En {} se abre sin Tor y con tu cuenta. ¿Abrirlo?": "في {} يُفتح دون Tor وبحسابك. هل تريد فتحه؟",
    "Esa pestaña no va por Tor. ¿Abrirlo ahí?": "علامة التبويب هذه لا تستخدم Tor. هل تريد فتحه فيها؟",
    "Navegador": "المتصفح",
    "CARGANDO": "جارٍ التحميل",
    "Falta instalar el navegador": "المتصفح غير مثبّت",
    "En la carpeta NAVEGADOR: pip install -r requirements.txt": "في المجلد NAVEGADOR: pip install -r requirements.txt",
    "El navegador se ha cerrado": "أُغلق المتصفح",
    "Lo que pasó está en {}": "تجد ما حدث في {}",
    "Conectando a Tor…": "جارٍ الاتصال بشبكة Tor…",
    "Falta instalar Tor": "برنامج Tor غير مثبّت",
    "En una terminal: sudo pacman -S tor\n(o el instalador de tu sistema)": "في الطرفية: sudo pacman -S tor\n(أو مثبّت البرامج في نظامك)",
    "Tor se ha cerrado sin conectar": "أُغلق Tor دون أن يتصل",
    "Comprueba que tienes internet y vuelve a intentarlo": "تأكد من اتصالك بالإنترنت وحاول مجددًا",
    "Reintentar": "إعادة المحاولة",
    "⬇  Descargando {}…": "⬇  جارٍ تنزيل {}…",
    "✓  {} está en tu carpeta de Descargas": "✓  {} في مجلد التنزيلات",
    "✕  No se pudo descargar {}": "✕  تعذّر تنزيل {}",
}
