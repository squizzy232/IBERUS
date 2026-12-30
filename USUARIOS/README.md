# USUARIOS

Busca en qué webs existe un nombre de usuario o está registrado un correo. Cada web queda en
**SÍ**, **NO** o **NO SE SABE** (no ha contestado, ha cortado el paso o no lo deja claro).

- `interfaz.py`: la ventana.
- `busqueda.py`: la búsqueda, en un hilo aparte. Es el único archivo que usa user-scanner.
- `al_tablon.py`: lleva lo encontrado al Tablón como una identidad (si son muchas webs, van en
  una nota unida a ella).
- `guardadas.py`: las búsquedas guardadas, en `guardadas.db` (solo en tu ordenador). Cada una se
  llama como el usuario o el correo; al guardar otra vez el mismo, pregunta si sobrescribe.

Las que fallan se repiten una vez al acabar, menos a la vez y con más paciencia (con un correo, no
las que han cerrado el paso). Cada web se consulta sin las cookies de las demás.

Instalar: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`

## Las webs

Son de [user-scanner](https://github.com/kaifcodec/user-scanner) 1.5.2.7, de Kaif, con licencia
MIT (`LICENCIA_user-scanner.txt`), que la suite pone al día sola (`SUITE/actualizar.py`). Las webs
nuevas que traiga no se consultan con un correo hasta mirar qué hacen con él y apuntarlas en
`webs_correo_revisadas.txt`; con un nombre de usuario, sí.

Con un correo no se consultan las que avisan a su dueño (la lista `LOUD_MODULES` de
user-scanner) ni las de `EXCLUIDAS` en `busqueda.py`, que podrían crear una cuenta o mandar un
correo. Algunas de las demás prueban a entrar con una contraseña inventada.
