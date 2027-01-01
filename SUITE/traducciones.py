"""Textos de la suite en otros idiomas: "español": ("inglés", "francés", "alemán").

{} es un hueco (un nombre, una fecha...) y {n} un hueco que solo puede ser un número.
Lo usa idioma.py.
"""
TEXTOS = {
    "No se pudo leer la base de datos: {}": ("Could not read the database: {}", "Impossible de lire la base de données : {}", "Datenbank konnte nicht gelesen werden: {}"),
    "Base de datos lista: {}": ("Database ready: {}", "Base de données prête : {}", "Datenbank fertig: {}"),
    "No se pudo descargar {}": ("Could not download {}", "Impossible de télécharger {}", "{} konnte nicht heruntergeladen werden"),
    "Descarga terminada: {}": ("Download finished: {}", "Téléchargement terminé : {}", "Download fertig: {}"),
    "No se han podido sacar los mutuals": ("Could not get the mutuals", "Impossible d'obtenir les mutuals", "Mutuals konnten nicht ermittelt werden"),
    "Mutuals de @{} listos": ("Mutuals of @{} ready", "Mutuals de @{} prêts", "Mutuals von @{} fertig"),
    "Búsqueda de {} terminada ({n})": ("Search for {} finished ({})", "Recherche de {} terminée ({})", "Suche nach {} fertig ({})"),
    "No se pudo copiar": ("Could not copy", "Copie impossible", "Kopieren nicht möglich"),
    "Captura copiada": ("Screenshot copied", "Capture copiée", "Screenshot kopiert"),
    "Copiar": ("Copy", "Copier", "Kopieren"),
    "Mandar al Baúl": ("Send to chest", "Envoyer au coffre", "In die Truhe"),
    "No se pudo mandar al Baúl": ("Couldn't send it to the chest", "Impossible de l'envoyer au coffre",
                                  "Konnte nicht in die Truhe geschickt werden"),
    "Captura guardada en el Baúl": ("Screenshot saved in the chest", "Capture enregistrée dans le coffre",
                                    "Screenshot in der Truhe gespeichert"),
    "FOTOGRAMETRÍA": ("PHOTOGRAMMETRY", "PHOTOGRAMMÉTRIE", "PHOTOGRAMMETRIE"),
    "Fotogrametría": ("Photogrammetry", "Photogrammétrie", "Photogrammetrie"),
    # Los botones de la columna de la izquierda, en mayúsculas
    "INICIO": ("HOME", "ACCUEIL", "START"),
    "TABLÓN": ("BOARD", "TABLEAU", "PINNWAND"),
    "METADATOS": ("METADATA", "MÉTADONNÉES", "METADATEN"),
    "MEDIR": ("MEASURE", "MESURER", "MESSEN"),
    "Medir": ("Measure", "Mesurer", "Messen"),
    "MAPA": ("MAP", "CARTE", "KARTE"),
    "BAÚL": ("CHEST", "COFFRE", "TRUHE"),
    "REDES SOCIALES": ("SOCIAL MEDIA", "RÉSEAUX SOCIAUX", "SOZIALE NETZE"),
    "KERMINAL": ("KERMINAL", "KERMINAL", "KERMINAL"),
    "NAVEGADOR": ("BROWSER", "NAVIGATEUR", "BROWSER"),
    "HERRAMIENTAS": ("TOOLS", "OUTILS", "WERKZEUGE"),
    "CARGANDO": ("LOADING", "CHARGEMENT", "WIRD GELADEN"),
    "AYUDA": ("HELP", "AIDE", "HILFE"),
    "SALIR": ("EXIT", "QUITTER", "BEENDEN"),
    "CORREOS": ("EMAILS", "E-MAILS", "E-MAILS"),
    "RASTREAR": ("TRACK", "PISTER", "AUFSPÜREN"),
    "CAPTURA": ("SCREENSHOT", "CAPTURE", "SCREENSHOT"),
    "Obtener mutuals": ("Get mutuals", "Obtenir les mutuals", "Mutuals ermitteln"),
    "IDIOMA": ("LANGUAGE", "LANGUE", "SPRACHE"),
    "PANEL LATERAL": ("SIDE PANEL", "PANNEAU LATÉRAL", "SEITENLEISTE"),
    "IA": ("AI", "IA", "KI"),
    "Navegador": ("Browser", "Navigateur", "Browser"),
    "ARCHIVOS": ("FILES", "FICHIERS", "DATEIEN"),
    "Herramientas": ("Tools", "Outils", "Werkzeuge"),
    "PRÓXIMAMENTE": ("COMING SOON", "BIENTÔT", "DEMNÄCHST"),
    "Abrir": ("Open", "Ouvrir", "Öffnen"),
    "En camino": ("On the way", "En route", "In Arbeit"),

    # Herramientas
    "Tablón": ("Board", "Tableau", "Pinnwand"),
    "Metadatos": ("Metadata", "Métadonnées", "Metadaten"),
    "Mapa": ("Map", "Carte", "Karte"),
    "Informe PDF": ("PDF report", "Rapport PDF", "PDF-Bericht"),
    "Correos": ("Emails", "E-mails", "E-Mails"),
    "Rastrear": ("Track", "Pister", "Aufspüren"),
    "Busca en qué publicaciones de Instagram sale un usuario.": (
        "Finds the Instagram posts where a username appears.",
        "Trouve les publications Instagram où apparaît un utilisateur.",
        "Findet die Instagram-Beiträge, in denen ein Benutzername vorkommt."),
    "Une imágenes, notas y archivos con flechas, como el corcho de un detective.": (
        "Link images, notes and files with arrows, like a detective's corkboard.",
        "Reliez images, notes et fichiers avec des flèches, comme le tableau de liège d'un détective.",
        "Verbinde Bilder, Notizen und Dateien mit Pfeilen, wie die Pinnwand eines Detektivs."),
    "Saca los seguidores en común de un perfil a partir de capturas HAR.": (
        "Get a profile's mutual followers from HAR captures.",
        "Trouve les abonnés en commun d'un profil à partir de captures HAR.",
        "Ermittelt die gemeinsamen Follower eines Profils aus HAR-Mitschnitten."),
    "Mide distancias, alturas y ángulos en una foto a partir de algo de medida conocida.": (
        "Measures distances, heights and angles in a photo from something of known size.",
        "Mesure des distances, des hauteurs et des angles sur une photo à partir d'un objet "
        "de taille connue.",
        "Misst Abstände, Höhen und Winkel in einem Foto anhand von etwas bekannter Größe."),
    ("Mide distancias, alturas y ángulos en una foto a partir de algo de medida conocida, "
     "corrige la perspectiva del suelo para medirlo como si se viera desde arriba y da el "
     "margen de error de cada medida."): (
        "Measures distances, heights and angles in a photo from something of known size, "
        "corrects the perspective of the ground to measure it as if seen from above, and "
        "gives the margin of error of each measurement.",
        "Mesure des distances, des hauteurs et des angles sur une photo à partir d'un objet "
        "de taille connue, corrige la perspective du sol pour le mesurer comme s'il était "
        "vu de dessus et donne la marge d'erreur de chaque mesure.",
        "Misst Abstände, Höhen und Winkel in einem Foto anhand von etwas bekannter Größe, "
        "entzerrt die Perspektive des Bodens, um ihn wie von oben gesehen zu messen, und "
        "gibt die Fehlermarge jeder Messung an."),
    "Lee la fecha, el móvil y la ubicación GPS escondidos en una foto.": (
        "Reads the date, phone and GPS location hidden in a photo.",
        "Lit la date, le téléphone et la position GPS cachés dans une photo.",
        "Liest Datum, Handy und GPS-Standort, die in einem Foto versteckt sind."),
    "Google Maps aquí dentro: busca sitios y míralos en satélite o con Street View.": (
        "Google Maps right here: search places and see them from satellite or in Street View.",
        "Google Maps ici même : cherchez des lieux et voyez-les en satellite ou dans Street View.",
        "Google Maps direkt hier: Orte suchen und im Satellitenbild oder in Street View ansehen."),
    "Convierte un tablón en un informe presentable para un cliente o un juzgado.": (
        "Turns a board into a report fit for a client or a court.",
        "Transforme un tableau en rapport présentable pour un client ou un tribunal.",
        "Macht aus einer Pinnwand einen Bericht für einen Kunden oder ein Gericht."),
    "Busca en qué webs existe un nombre de usuario.": (
        "Finds which websites a username exists on.",
        "Cherche sur quels sites existe un nom d'utilisateur.",
        "Sucht, auf welchen Websites ein Benutzername existiert."),
    # La captura (captura.py y recorte.py)
    "Guardar en el ordenador": ("Save to computer", "Enregistrer sur l'ordinateur",
                                "Auf dem Computer speichern"),
    "Mandar al Tablón": ("Send to board", "Envoyer au tableau", "An die Pinnwand"),
    "Capturas": ("Screenshots", "Captures", "Screenshots"),
    "Arrastra para elegir el recuadro  ·  Esc para cancelar": (
        "Drag to choose the area  ·  Esc to cancel",
        "Faites glisser pour choisir la zone  ·  Échap pour annuler",
        "Ziehen, um den Bereich zu wählen  ·  Esc zum Abbrechen"),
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
    "No se pudo abrir el tablón": ("Couldn't open the board", "Impossible d'ouvrir le tableau",
                                   "Pinnwand konnte nicht geöffnet werden"),
    "No se pudo mandar al tablón": ("Couldn't send it to the board",
                                    "Impossible de l'envoyer au tableau",
                                    "Konnte nicht an die Pinnwand geschickt werden"),
    # La guía (guia.py)
    "SIEMPRE A MANO": ("ALWAYS AT HAND", "TOUJOURS À PORTÉE DE MAIN", "IMMER ZUR HAND"),
    "Qué hace cada herramienta": ("What each tool does", "Ce que fait chaque outil",
                                  "Was jedes Werkzeug macht"),
    ("Tablón para organizar una investigación, donde se juntan imágenes, notas, archivos "
     "y bases de datos y se conectan entre sí con flechas para ver cómo se relacionan."): (
        "Board for organising an investigation, where images, notes, files and databases "
        "come together and are connected with arrows to show how they relate.",
        "Tableau pour organiser une enquête, où images, notes, fichiers et bases de données "
        "sont réunis et reliés par des flèches pour montrer leurs relations.",
        "Pinnwand zum Ordnen einer Recherche, auf der Bilder, Notizen, Dateien und "
        "Datenbanken zusammenkommen und mit Pfeilen verbunden werden, um ihre Beziehungen zu "
        "zeigen."),
    ("Compara la lista de seguidores de un perfil con la de seguidos para obtener las "
     "cuentas que aparecen en las dos, y guarda el resultado de cada perfil con sus "
     "versiones anteriores."): (
        "Compares a profile's followers list with its following list to find the accounts "
        "that appear in both, and saves each profile's result along with its previous "
        "versions.",
        "Compare la liste des abonnés d'un profil avec celle de ses abonnements pour obtenir "
        "les comptes présents dans les deux, et garde le résultat de chaque profil avec ses "
        "versions précédentes.",
        "Vergleicht die Follower-Liste eines Profils mit der Liste der Gefolgten, um die "
        "Konten zu finden, die in beiden stehen, und speichert das Ergebnis jedes Profils "
        "samt früheren Versionen."),
    ("Lee los datos que guarda una foto, como la fecha, el móvil o la cámara y la "
     "ubicación GPS, y calcula su huella SHA-256 para poder demostrar que el archivo no "
     "se ha modificado."): (
        "Reads the data stored in a photo, such as the date, the phone or camera and the GPS "
        "location, and calculates its SHA-256 hash to be able to prove that the file has not "
        "been modified.",
        "Lit les données enregistrées dans une photo, comme la date, le téléphone ou "
        "l'appareil et la position GPS, et calcule son empreinte SHA-256 pour pouvoir "
        "prouver que le fichier n'a pas été modifié.",
        "Liest die in einem Foto gespeicherten Daten wie Datum, Handy oder Kamera und "
        "GPS-Standort und berechnet seine SHA-256-Prüfsumme, um belegen zu können, dass die "
        "Datei nicht verändert wurde."),
    ("Google Maps integrado en la suite, con vista de satélite, Street View y rutas, y "
     "con capturas de cualquier zona que se pueden guardar o pasar al Tablón."): (
        "Google Maps built into the suite, with satellite view, Street View and routes, and "
        "with captures of any area that can be saved or sent to the Board.",
        "Google Maps intégré à la suite, avec vue satellite, Street View et itinéraires, et "
        "des captures de n'importe quelle zone à enregistrer ou à envoyer au Tableau.",
        "In die Suite integriertes Google Maps mit Satellitenansicht, Street View und Routen "
        "sowie Aufnahmen beliebiger Gebiete, die gespeichert oder an die Pinnwand geschickt "
        "werden können."),
    ("Guarda en un mismo sitio los archivos y las notas de todos los escritorios del "
     "Tablón, incluso los que ya se han borrado de él, para poder usarlos desde cualquier "
     "herramienta."): (
        "Keeps the files and notes from every Board desktop in one place, even those already "
        "deleted from it, so they can be used from any tool.",
        "Garde au même endroit les fichiers et les notes de tous les bureaux du Tableau, "
        "même ceux qui en ont déjà été supprimés, pour pouvoir les utiliser depuis n'importe "
        "quel outil.",
        "Bewahrt die Dateien und Notizen aller Schreibtische der Pinnwand an einem Ort auf, "
        "auch die dort bereits gelöschten, damit sie in jedem Werkzeug verfügbar sind."),
    ("Panel lateral con las webs oficiales de Claude, ChatGPT y Gemini, cada una con su "
     "propia cuenta y sus conversaciones, que se mantienen abiertas al cambiar de "
     "herramienta."): (
        "Side panel with the official Claude, ChatGPT and Gemini websites, each with its own "
        "account and conversations, which stay open when switching tools.",
        "Panneau latéral avec les sites officiels de Claude, ChatGPT et Gemini, chacun avec "
        "son propre compte et ses conversations, qui restent ouverts quand on change d'outil.",
        "Seitenleiste mit den offiziellen Websites von Claude, ChatGPT und Gemini, jede mit "
        "eigenem Konto und eigenen Gesprächen, die beim Wechsel des Werkzeugs geöffnet "
        "bleiben."),
    ("Navegador web en el panel lateral para consultar cualquier página sin salir de la "
     "suite, que sigue abierto mientras se trabaja con el resto de herramientas."): (
        "Web browser in the side panel for looking up any page without leaving the suite, "
        "which stays open while working with the other tools.",
        "Navigateur web dans le panneau latéral pour consulter n'importe quelle page sans "
        "quitter la suite, qui reste ouvert pendant l'utilisation des autres outils.",
        "Webbrowser in der Seitenleiste, um jede Seite anzusehen, ohne die Suite zu "
        "verlassen, der bei der Arbeit mit den anderen Werkzeugen geöffnet bleibt."),
    ("Panel lateral con las webs oficiales de Instagram, Twitter, YouTube y LinkedIn, cada "
     "una en su pestaña y con su propia sesión, que se mantienen abiertas al cambiar de "
     "herramienta."): (
        "Side panel with the official Instagram, Twitter, YouTube and LinkedIn websites, each in "
        "its own tab and with its own session, which stay open when switching tools.",
        "Panneau latéral avec les sites officiels d'Instagram, Twitter, YouTube et LinkedIn, "
        "chacun dans son onglet et avec sa propre session, qui restent ouverts quand on change "
        "d'outil.",
        "Seitenleiste mit den offiziellen Websites von Instagram, Twitter, YouTube und LinkedIn, "
        "jede in ihrem Tab und mit eigener Sitzung, die beim Wechsel des Werkzeugs geöffnet bleiben."),
    "Mutuals de @{} incompletos": ("Mutuals of @{} incomplete", "Mutuals de @{} incomplets", "Mutuals von @{} unvollständig"),
    "Mutuals de @{} sin comprobar": ("Mutuals of @{} unverified", "Mutuals de @{} non vérifiés", "Mutuals von @{} ungeprüft"),
    "Busca en qué webs existe un nombre de usuario o está registrado un correo, separa las que lo confirman de las que no, y guarda cada búsqueda o la lleva al Tablón como una identidad.": (
        "Finds which websites have a given username or a registered email, separates those that confirm it from those that don't, and saves each search or sends it to the Board as an identity.",
        "Cherche sur quels sites existe un nom d'utilisateur ou est enregistré un e-mail, sépare ceux qui le confirment des autres, et garde chaque recherche ou l'envoie au Tableau comme une identité.",
        "Sucht, auf welchen Websites ein Benutzername existiert oder eine E-Mail registriert ist, trennt bestätigte Treffer von den übrigen und speichert jede Suche oder schickt sie als Identität an die Pinnwand."),
    "Escribe un correo al que le faltan letras, con asteriscos en su sitio para probar cuáles son, y guarda los resultados en una lista que se puede copiar o llevar al Tablón.": (
        "Writes an email with missing letters, with asterisks in their place to try out which ones they are, and saves the results in a list that can be copied or sent to the Board.",
        "Écrit un e-mail auquel il manque des lettres, avec des astérisques à leur place pour essayer lesquelles conviennent, et garde les résultats dans une liste à copier ou à envoyer au Tableau.",
        "Schreibt eine E-Mail-Adresse, der Buchstaben fehlen, mit Sternchen an deren Stelle zum Ausprobieren, und speichert die Ergebnisse in einer Liste, die kopiert oder an die Pinnwand geschickt werden kann."),
    "Prepara búsquedas avanzadas en Google, Bing, DuckDuckGo o Yandex para encontrar las publicaciones y los reels de Instagram donde sale un usuario, y las abre en el Navegador.": (
        "Prepares advanced searches on Google, Bing, DuckDuckGo or Yandex to find the Instagram posts and reels where a user appears, and opens them in the Browser.",
        "Prépare des recherches avancées sur Google, Bing, DuckDuckGo ou Yandex pour trouver les publications et les reels d'Instagram où apparaît un utilisateur, et les ouvre dans le Navigateur.",
        "Bereitet erweiterte Suchen in Google, Bing, DuckDuckGo oder Yandex vor, um die Instagram-Beiträge und Reels zu finden, in denen ein Benutzer vorkommt, und öffnet sie im Browser."),
    "Congela lo que se ve en la ventana de la suite para recortar cualquier zona, y copiarla, guardarla en el ordenador o mandarla al Tablón o al Baúl.": (
        "Freezes what is shown in the suite's window to crop any area, and copy it, save it to the computer or send it to the Board or the Chest.",
        "Fige ce qu'on voit dans la fenêtre de la suite pour recadrer n'importe quelle zone, et la copier, l'enregistrer sur l'ordinateur ou l'envoyer au Tableau ou au Coffre.",
        "Friert das Fenster der Suite ein, um einen beliebigen Bereich auszuschneiden und ihn zu kopieren, auf dem Computer zu speichern oder an die Pinnwand oder in die Truhe zu schicken."),
    "Google Drive integrado en la suite, con la propia cuenta, y con capturas de cualquier zona que se pueden guardar o pasar al Tablón.": (
        "Google Drive built into the suite, with your own account, and with captures of any area that can be saved or sent to the Board.",
        "Google Drive intégré à la suite, avec son propre compte, et des captures de n'importe quelle zone à enregistrer ou à envoyer au Tableau.",
        "In die Suite integriertes Google Drive mit dem eigenen Konto sowie Aufnahmen beliebiger Bereiche, die gespeichert oder an die Pinnwand geschickt werden können."),
    "Terminal en el panel lateral con una lista de comandos al lado, que se guardan una vez y se ejecutan con un clic, y que sigue abierta mientras se trabaja con el resto de herramientas.": (
        "Terminal in the side panel with a list of commands next to it, saved once and run with one click, which stays open while working with the other tools.",
        "Terminal dans le panneau latéral avec une liste de commandes à côté, enregistrées une fois et lancées d'un clic, qui reste ouvert pendant l'utilisation des autres outils.",
        "Terminal in der Seitenleiste mit einer Befehlsliste daneben: einmal speichern, mit einem Klick ausführen. Es bleibt bei der Arbeit mit den anderen Werkzeugen geöffnet."),
}


# Ruso: "español": "ruso" (lo que falte aquí sale en inglés)
TEXTOS_RU = {
    "No se pudo leer la base de datos: {}": "Не удалось прочитать базу данных: {}",
    "Base de datos lista: {}": "База данных готова: {}",
    "No se pudo descargar {}": "Не удалось скачать {}",
    "Descarga terminada: {}": "Загрузка завершена: {}",
    "No se han podido sacar los mutuals": "Не удалось получить взаимных",
    "Mutuals de @{} listos": "Взаимные @{} готовы",
    "Búsqueda de {} terminada ({n})": "Поиск {} завершён ({})",
    "No se pudo copiar": "Не удалось скопировать",
    "Captura copiada": "Снимок скопирован",
    "Copiar": "Копировать",
    "Mandar al Baúl": "Отправить в сундук", "No se pudo mandar al Baúl": "Не удалось отправить в сундук",
    "Captura guardada en el Baúl": "Снимок сохранён в сундуке",
    "FOTOGRAMETRÍA": "ФОТОГРАММЕТРИЯ",
    "Fotogrametría": "Фотограмметрия",
    "MEDIR": "ИЗМЕРИТЬ", "Medir": "Измерить",
    "Mide distancias, alturas y ángulos en una foto a partir de algo de medida conocida.": "Измеряет расстояния, высоты и углы на фото по предмету известного размера.",
    "Mide distancias, alturas y ángulos en una foto a partir de algo de medida conocida, corrige la perspectiva del suelo para medirlo como si se viera desde arriba y da el margen de error de cada medida.": "Измеряет расстояния, высоты и углы на фото по предмету известного размера, "
        "исправляет перспективу земли, чтобы мерить её как вид сверху, и показывает погрешность "
        "каждого измерения.",
    "INICIO": "НАЧАЛО", "TABLÓN": "ДОСКА", "METADATOS": "МЕТАДАННЫЕ", "MAPA": "КАРТА", "BAÚL": "СУНДУК",
    "REDES SOCIALES": "СОЦСЕТИ", "KERMINAL": "KERMINAL", "NAVEGADOR": "БРАУЗЕР", "HERRAMIENTAS": "ИНСТРУМЕНТЫ",
    "RASTREAR": "ВЫСЛЕДИТЬ", "CORREOS": "ПОЧТА", "Correos": "Почта",
    "CARGANDO": "ЗАГРУЗКА", "AYUDA": "ПОМОЩЬ", "SALIR": "ВЫХОД", "CAPTURA": "СНИМОК", "Obtener mutuals": "Получить взаимных",
    "IDIOMA": "ЯЗЫК", "PANEL LATERAL": "БОКОВАЯ ПАНЕЛЬ", "IA": "ИИ", "Navegador": "Браузер", "ARCHIVOS": "ФАЙЛЫ",
    "Herramientas": "Инструменты", "PRÓXIMAMENTE": "СКОРО", "Abrir": "Открыть", "En camino": "В разработке",
    "Tablón": "Доска", "Metadatos": "Метаданные", "Mapa": "Карта", "Informe PDF": "PDF-отчёт", "Rastrear": "Выследить",
    "Busca en qué publicaciones de Instagram sale un usuario.": "Ищет публикации Instagram, где встречается пользователь.",
    "Une imágenes, notas y archivos con flechas, como el corcho de un detective.": "Связывает изображения, заметки и файлы стрелками, как доска детектива.",
    "Saca los seguidores en común de un perfil a partir de capturas HAR.": "Находит общих подписчиков профиля по HAR-записям.",
    "Lee la fecha, el móvil y la ubicación GPS escondidos en una foto.": "Читает дату, телефон и GPS-координаты, скрытые в фото.",
    "Google Maps aquí dentro: busca sitios y míralos en satélite o con Street View.": "Google Maps прямо здесь: ищите места и смотрите их со спутника или в Street View.",
    "Convierte un tablón en un informe presentable para un cliente o un juzgado.": "Превращает доску в отчёт для клиента или суда.",
    "Busca en qué webs existe un nombre de usuario.": "Ищет, на каких сайтах есть имя пользователя.",
    "Guardar en el ordenador": "Сохранить на компьютер", "Mandar al Tablón": "Отправить на доску", "Capturas": "Снимки",
    "Arrastra para elegir el recuadro  ·  Esc para cancelar": "Выделите область мышью  ·  Esc — отмена",
    "Cancelar": "Отмена", "Aceptar": "ОК", "＋ Nuevo escritorio": "＋ Новый стол", "Nombre del escritorio nuevo": "Название нового стола",
    "Guardar captura": "Сохранить снимок", "Imagen PNG": "Изображение PNG", "Captura guardada en {}": "Снимок сохранён в {}",
    "Captura mandada al tablón: {}": "Снимок отправлен на доску: {}", "No se pudo sacar la captura": "Не удалось сделать снимок",
    "No se pudo guardar": "Не удалось сохранить", "No se pudo abrir el tablón": "Не удалось открыть доску",
    "No se pudo mandar al tablón": "Не удалось отправить на доску", "SIEMPRE A MANO": "ВСЕГДА ПОД РУКОЙ",
    "Qué hace cada herramienta": "Что делает каждый инструмент",
    "Tablón para organizar una investigación, donde se juntan imágenes, notas, archivos y bases de datos y se conectan entre sí con flechas para ver cómo se relacionan.": "Доска для организации расследования: изображения, заметки, файлы и базы данных собираются вместе и соединяются стрелками, чтобы видеть, как они связаны.",
    "Compara la lista de seguidores de un perfil con la de seguidos para obtener las cuentas que aparecen en las dos, y guarda el resultado de cada perfil con sus versiones anteriores.": "Сравнивает список подписчиков профиля со списком его подписок, находит аккаунты, которые есть в обоих, и сохраняет результат каждого профиля вместе с прошлыми версиями.",
    "Lee los datos que guarda una foto, como la fecha, el móvil o la cámara y la ubicación GPS, y calcula su huella SHA-256 para poder demostrar que el archivo no se ha modificado.": "Читает данные, сохранённые в фото: дату, телефон или камеру и GPS-координаты, и вычисляет хеш SHA-256, чтобы доказать, что файл не изменялся.",
    "Google Maps integrado en la suite, con vista de satélite, Street View y rutas, y con capturas de cualquier zona que se pueden guardar o pasar al Tablón.": "Google Maps внутри пакета: спутник, Street View и маршруты, а также снимки любой области, которые можно сохранить или отправить на Доску.",
    "Guarda en un mismo sitio los archivos y las notas de todos los escritorios del Tablón, incluso los que ya se han borrado de él, para poder usarlos desde cualquier herramienta.": "Хранит в одном месте файлы и заметки со всех столов Доски, даже уже удалённые с неё, чтобы ими можно было пользоваться из любого инструмента.",
    "Panel lateral con las webs oficiales de Claude, ChatGPT y Gemini, cada una con su propia cuenta y sus conversaciones, que se mantienen abiertas al cambiar de herramienta.": "Боковая панель с официальными сайтами Claude, ChatGPT и Gemini, у каждого свой аккаунт и свои диалоги, которые остаются открытыми при смене инструмента.",
    "Navegador web en el panel lateral para consultar cualquier página sin salir de la suite, que sigue abierto mientras se trabaja con el resto de herramientas.": "Веб-браузер в боковой панели, чтобы открыть любую страницу, не выходя из пакета; он остаётся открытым, пока вы работаете с другими инструментами.",
    "Panel lateral con las webs oficiales de Instagram, Twitter, YouTube y LinkedIn, cada una en su pestaña y con su propia sesión, que se mantienen abiertas al cambiar de herramienta.": "Боковая панель с официальными сайтами Instagram, Twitter, YouTube и LinkedIn, каждый на своей вкладке и со своим входом; они остаются открытыми при смене инструмента.",
    "Mutuals de @{} incompletos": "Взаимные @{}: список неполный",
    "Mutuals de @{} sin comprobar": "Взаимные @{}: не проверено",
    "Busca en qué webs existe un nombre de usuario o está registrado un correo, separa las que lo confirman de las que no, y guarda cada búsqueda o la lleva al Tablón como una identidad.": "Ищет, на каких сайтах есть имя пользователя или зарегистрирована почта, отделяет подтвердившие от остальных и сохраняет каждый поиск или отправляет его на Доску как личность.",
    "Escribe un correo al que le faltan letras, con asteriscos en su sitio para probar cuáles son, y guarda los resultados en una lista que se puede copiar o llevar al Tablón.": "Записывает адрес почты с неизвестными буквами, ставя на их место звёздочки для подбора, и хранит результаты в списке, который можно скопировать или отправить на Доску.",
    "Prepara búsquedas avanzadas en Google, Bing, DuckDuckGo o Yandex para encontrar las publicaciones y los reels de Instagram donde sale un usuario, y las abre en el Navegador.": "Готовит расширенные запросы в Google, Bing, DuckDuckGo или Yandex, чтобы найти публикации и reels в Instagram, где встречается пользователь, и открывает их в Браузере.",
    "Congela lo que se ve en la ventana de la suite para recortar cualquier zona, y copiarla, guardarla en el ordenador o mandarla al Tablón o al Baúl.": "Замораживает окно пакета, чтобы вырезать любую область и скопировать её, сохранить на компьютер или отправить на Доску или в Сундук.",
    "Google Drive integrado en la suite, con la propia cuenta, y con capturas de cualquier zona que se pueden guardar o pasar al Tablón.": "Google Drive внутри пакета, со своим аккаунтом, а также снимки любой области, которые можно сохранить или отправить на Доску.",
    "Terminal en el panel lateral con una lista de comandos al lado, que se guardan una vez y se ejecutan con un clic, y que sigue abierta mientras se trabaja con el resto de herramientas.": "Терминал в боковой панели со списком команд рядом: они сохраняются один раз и запускаются одним щелчком; он остаётся открытым, пока вы работаете с другими инструментами.",
}

# Árabe estándar: "español": "árabe" (idioma.py le da la forma para Tk; ver arabe.py)
TEXTOS_AR = {
    "No se pudo leer la base de datos: {}": "تعذّرت قراءة قاعدة البيانات: {}",
    "Base de datos lista: {}": "قاعدة البيانات جاهزة: {}",
    "No se pudo descargar {}": "تعذّر تنزيل {}",
    "Descarga terminada: {}": "اكتمل التنزيل: {}",
    "No se han podido sacar los mutuals": "تعذّر استخراج المتابعات المتبادلة",
    "Mutuals de @{} listos": "المتابعات المتبادلة لـ @{} جاهزة",
    "Búsqueda de {} terminada ({n})": "انتهى البحث عن {} ({})",
    "No se pudo copiar": "تعذّر النسخ",
    "Captura copiada": "تم نسخ اللقطة",
    "Copiar": "نسخ",
    "Mandar al Baúl": "إرسال إلى الصندوق",
    "No se pudo mandar al Baúl": "تعذّر الإرسال إلى الصندوق",
    "Captura guardada en el Baúl": "حُفظت اللقطة في الصندوق",
    "FOTOGRAMETRÍA": "المسح التصويري",
    "Fotogrametría": "المسح التصويري",
    "INICIO": "الرئيسية",
    "TABLÓN": "اللوحة",
    "METADATOS": "البيانات الوصفية",
    "MEDIR": "قياس",
    "Medir": "قياس",
    "MAPA": "الخريطة",
    "BAÚL": "الصندوق",
    "REDES SOCIALES": "شبكات التواصل",
    "KERMINAL": "KERMINAL",
    "NAVEGADOR": "المتصفح",
    "HERRAMIENTAS": "الأدوات",
    "CARGANDO": "جارٍ التحميل",
    "AYUDA": "مساعدة",
    "SALIR": "خروج",
    "RASTREAR": "تعقّب",
    "CORREOS": "البريد",
    "CAPTURA": "لقطة شاشة",
    "Obtener mutuals": "استخراج المتبادلين",
    "IDIOMA": "اللغة",
    "PANEL LATERAL": "اللوحة الجانبية",
    "IA": "الذكاء الاصطناعي",
    "Navegador": "المتصفح",
    "ARCHIVOS": "الملفات",
    "Herramientas": "الأدوات",
    "PRÓXIMAMENTE": "قريبًا",
    "Abrir": "فتح",
    "En camino": "في الطريق",
    "Tablón": "اللوحة",
    "Metadatos": "البيانات الوصفية",
    "Mapa": "الخريطة",
    "Informe PDF": "تقرير PDF",
    "Rastrear": "تعقّب",
    "Correos": "البريد",
    "Busca en qué publicaciones de Instagram sale un usuario.": "يبحث عن منشورات إنستغرام التي يظهر فيها مستخدم.",
    "Une imágenes, notas y archivos con flechas, como el corcho de un detective.": "تربط الصور والملاحظات والملفات بأسهم، مثل لوحة المحقق.",
    "Saca los seguidores en común de un perfil a partir de capturas HAR.": "تستخرج المتابِعين المشتركين لملف شخصي من لقطات HAR.",
    "Mide distancias, alturas y ángulos en una foto a partir de algo de medida conocida.": "تقيس المسافات والارتفاعات والزوايا في صورة انطلاقًا من شيء معروف القياس.",
    "Mide distancias, alturas y ángulos en una foto a partir de algo de medida conocida, corrige la perspectiva del suelo para medirlo como si se viera desde arriba y da el margen de error de cada medida.": "تقيس المسافات والارتفاعات والزوايا في صورة انطلاقًا من شيء معروف القياس، وتصحّح منظور الأرض لقياسها كما لو كانت تُرى من الأعلى، وتعطي هامش الخطأ لكل قياس.",
    "Lee la fecha, el móvil y la ubicación GPS escondidos en una foto.": "تقرأ التاريخ والهاتف وموقع GPS المخفية في صورة.",
    "Google Maps aquí dentro: busca sitios y míralos en satélite o con Street View.": "خرائط Google هنا في الداخل: ابحث عن الأماكن وشاهدها بالقمر الصناعي أو عبر Street View.",
    "Convierte un tablón en un informe presentable para un cliente o un juzgado.": "تحوّل لوحة إلى تقرير لائق لعميل أو محكمة.",
    "Busca en qué webs existe un nombre de usuario.": "تبحث عن المواقع التي يوجد فيها اسم مستخدم.",
    "Guardar en el ordenador": "حفظ على الحاسوب",
    "Mandar al Tablón": "إرسال إلى اللوحة",
    "Capturas": "لقطات الشاشة",
    "Arrastra para elegir el recuadro  ·  Esc para cancelar": "اسحب لاختيار المربع  ·  Esc للإلغاء",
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
    "No se pudo abrir el tablón": "تعذّر فتح اللوحة",
    "No se pudo mandar al tablón": "تعذّر الإرسال إلى اللوحة",
    "SIEMPRE A MANO": "دائمًا في متناول اليد",
    "Qué hace cada herramienta": "ما الذي تفعله كل أداة",
    "Tablón para organizar una investigación, donde se juntan imágenes, notas, archivos y bases de datos y se conectan entre sí con flechas para ver cómo se relacionan.": "لوحة لتنظيم التحقيق، تجمع الصور والملاحظات والملفات وقواعد البيانات وتربطها بعضها ببعض بأسهم لمعرفة العلاقة بينها.",
    "Compara la lista de seguidores de un perfil con la de seguidos para obtener las cuentas que aparecen en las dos, y guarda el resultado de cada perfil con sus versiones anteriores.": "تقارن قائمة متابِعي ملف شخصي بقائمة من يتابعهم للحصول على الحسابات التي تظهر في القائمتين، وتحفظ نتيجة كل ملف شخصي مع نسخه السابقة.",
    "Lee los datos que guarda una foto, como la fecha, el móvil o la cámara y la ubicación GPS, y calcula su huella SHA-256 para poder demostrar que el archivo no se ha modificado.": "تقرأ البيانات التي تحتفظ بها الصورة، مثل التاريخ والهاتف أو الكاميرا وموقع GPS، وتحسب بصمتها SHA-256 لإثبات أن الملف لم يُعدَّل.",
    "Google Maps integrado en la suite, con vista de satélite, Street View y rutas, y con capturas de cualquier zona que se pueden guardar o pasar al Tablón.": "خرائط Google مدمجة في البرنامج، مع عرض القمر الصناعي وStreet View والمسارات، ومع لقطات لأي منطقة يمكن حفظها أو نقلها إلى اللوحة.",
    "Guarda en un mismo sitio los archivos y las notas de todos los escritorios del Tablón, incluso los que ya se han borrado de él, para poder usarlos desde cualquier herramienta.": "يحفظ في مكان واحد ملفات وملاحظات كل مكاتب اللوحة، حتى التي حُذفت منها، لاستخدامها من أي أداة.",
    "Panel lateral con las webs oficiales de Claude, ChatGPT y Gemini, cada una con su propia cuenta y sus conversaciones, que se mantienen abiertas al cambiar de herramienta.": "لوحة جانبية فيها المواقع الرسمية لـ Claude وChatGPT وGemini، لكل منها حسابه ومحادثاته، وتبقى مفتوحة عند تغيير الأداة.",
    "Navegador web en el panel lateral para consultar cualquier página sin salir de la suite, que sigue abierto mientras se trabaja con el resto de herramientas.": "متصفح ويب في اللوحة الجانبية لزيارة أي صفحة دون الخروج من البرنامج، ويبقى مفتوحًا أثناء العمل بباقي الأدوات.",
    "Panel lateral con las webs oficiales de Instagram, Twitter, YouTube y LinkedIn, cada una en su pestaña y con su propia sesión, que se mantienen abiertas al cambiar de herramienta.": "لوحة جانبية فيها المواقع الرسمية لـ Instagram وTwitter وYouTube وLinkedIn، لكل منها تبويبه وجلسته الخاصة، وتبقى مفتوحة عند تغيير الأداة.",
    "Mutuals de @{} incompletos": "المتابعات المتبادلة لـ @{} غير مكتملة",
    "Mutuals de @{} sin comprobar": "المتابعات المتبادلة لـ @{} لم يتم التحقق منها",
    "Busca en qué webs existe un nombre de usuario o está registrado un correo, separa las que lo confirman de las que no, y guarda cada búsqueda o la lleva al Tablón como una identidad.": "تبحث عن المواقع التي يوجد فيها اسم مستخدم أو سُجّل فيها بريد، وتفصل المواقع التي تؤكد ذلك عن غيرها، وتحفظ كل بحث أو تنقله إلى اللوحة كهوية.",
    "Escribe un correo al que le faltan letras, con asteriscos en su sitio para probar cuáles son, y guarda los resultados en una lista que se puede copiar o llevar al Tablón.": "تكتب بريدًا تنقصه حروف، مع وضع نجوم في مكانها لتجربة الحروف الممكنة، وتحفظ النتائج في قائمة يمكن نسخها أو نقلها إلى اللوحة.",
    "Prepara búsquedas avanzadas en Google, Bing, DuckDuckGo o Yandex para encontrar las publicaciones y los reels de Instagram donde sale un usuario, y las abre en el Navegador.": "تجهّز عمليات بحث متقدمة في Google أو Bing أو DuckDuckGo أو Yandex للعثور على منشورات Instagram ومقاطع reels التي يظهر فيها مستخدم، وتفتحها في المتصفح.",
    "Congela lo que se ve en la ventana de la suite para recortar cualquier zona, y copiarla, guardarla en el ordenador o mandarla al Tablón o al Baúl.": "تجمّد ما يظهر في نافذة البرنامج لقص أي منطقة، ثم نسخها أو حفظها على الحاسوب أو إرسالها إلى اللوحة أو الصندوق.",
    "Google Drive integrado en la suite, con la propia cuenta, y con capturas de cualquier zona que se pueden guardar o pasar al Tablón.": "Google Drive مدمج في البرنامج بحسابك الخاص، مع لقطات لأي منطقة يمكن حفظها أو نقلها إلى اللوحة.",
    "Terminal en el panel lateral con una lista de comandos al lado, que se guardan una vez y se ejecutan con un clic, y que sigue abierta mientras se trabaja con el resto de herramientas.": "طرفية في اللوحة الجانبية بجانبها قائمة أوامر تُحفظ مرة واحدة وتُنفَّذ بنقرة، وتبقى مفتوحة أثناء العمل بباقي الأدوات.",
}
