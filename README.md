<p align="center">
  <img src="docs/icono.webp" alt="IBERUS" width="324">
</p>

![La primera pantalla](docs/primera-pantalla.gif)

![El inicio](docs/inicio.gif)

IBERUS es una suite de investigación con fuentes abiertas (OSINT) para Linux. Junta 15 herramientas
en una sola ventana: rastrear usuarios y correos, sacar los mutuals de una cuenta, leer los metadatos
de una foto, medir sobre ella, buscar en el mapa... Lo que encuentras se lleva al **Tablón**, donde lo
ordenas y lo unes con flechas.

Está en español, inglés, francés, alemán, ruso y árabe.

## Todo está explicado dentro

Pulsa **AYUDA**, abajo a la izquierda, y elige una herramienta. Cada una tiene dos menús:

- **CÓMO FUNCIONA**: cómo se usa, paso a paso y con imágenes.
- **ELEMENTOS**: qué hace cada botón y cada parte de la pantalla.

![El tutorial](docs/tutorial.gif)

## Instalarlo

Necesitas Linux con escritorio, internet y unos 2 GB libres.

```sh
git clone https://github.com/squizzy232/IBERUS.git
cd IBERUS
bash instalar.sh
```

También puedes bajarlo sin `git`: **Code → Download ZIP**, lo descomprimes, abres una terminal en esa
carpeta y ejecutas `bash instalar.sh`.

Si te falta algo, el instalador te dice qué poner. Al acabar, IBERUS está en tu menú de aplicaciones.

Para quitarlo, `bash instalar.sh --quitar` y borra la carpeta. Dentro se guardan también tus tablones y
tus sesiones: **no la compartas después de usarla**.

## Licencia

[GPL 3](LICENSE). Lo que es de otros, en [LICENCIAS.md](LICENCIAS.md).
