# IA

La web oficial de **Claude** (claude.ai), **ChatGPT** (chatgpt.com) o **Gemini**
(gemini.google.com) dentro de la suite y con **tu cuenta**: tienes tus conversaciones, proyectos y memoria, como en el
navegador. En la suite se despliega al lado de la columna de la izquierda con el botón
**💬 IA** de abajo.

Al abrirse te pide que escojas una con las pestañas de arriba, que se quedan ahí para
cambiar cuando quieras: la que dejas sigue abierta por detrás, con su conversación.

Cada una solo deja estar en su web: la página no puede irse de ella (ni de las de
iniciar sesión con Google, Apple o, en ChatGPT, Microsoft). Gemini tampoco deja ir al
resto de Google (el buscador, YouTube...). Cualquier otro enlace se
abre en tu navegador de siempre.

Para pasarle archivos, suéltalos encima del chat: desde el **📦 Baúl** de la suite
(lo que hay en tus tablones) o desde el explorador de archivos.

Todo lo que escribas o pegues va a Anthropic, a OpenAI o a Google con tu cuenta: no es local.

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

- La primera vez cada una te pide iniciar sesión. Lo más seguro es **con correo**:
  en Claude te llega un código; en ChatGPT, correo y contraseña (o código). Google,
  Apple o Microsoft pueden negarse a iniciar sesión en un navegador metido dentro de
  otra aplicación. En Gemini no hay otra forma que la cuenta de Google: si Google no
  te deja ("este navegador no es seguro"), Gemini solo se podrá usar sin cuenta.
- Las sesiones se quedan en `perfil/claude/`, `perfil/chatgpt/` y `perfil/gemini/`. **No las compartas ni
  las subas a ningún sitio**: quien las tenga entra en tus cuentas. Para cerrar sesión,
  hazlo desde la propia web o borra su carpeta.
- Si falla, `perfil/<ia>.log` (por ejemplo `perfil/gemini.log`) dice por qué.

## Estructura

| Archivo | |
|---|---|
| `interfaz.py` | La ventana: te deja escoger IA, le hace hueco a cada navegador y les avisa si cambia el tamaño |
| `navegador.py` | El navegador de una IA (`python navegador.py gemini`), en otro proceso, que solo deja estar en su web |
| `estilo.py` | Colores y botones (copia del de DATOS) |
