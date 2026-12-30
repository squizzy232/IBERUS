"""CORREOS: escribir un correo al que le faltan letras, con asteriscos en su sitio.

El botón "Asteriscos" pregunta cuántos y los pone donde está el cursor (o en lugar de lo marcado).
"Sustituir" (o Intro) lo pone debajo, en su caja, y ahí solo se puede escribir en los asteriscos (ver
Censurado). Puede haber varias cajas a la vez. "Añadir" (o Intro otra vez) lo pasa a la lista (ver
Tarjetas y lista.py). Con el clic derecho en uno de la lista se edita, en otra caja, o se elimina; si hay
varios marcados (con un clic), todos. También se llevan al Tablón (ver DialogoTablon y al_tablon.py).

Uso: python interfaz.py
"""
import re
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter import font as tkfont

import idioma  # antes de crear ninguna ventana: así todo sale traducido
import al_tablon
import lista
from estilo import (ACENTO, ACENTO_HOVER, BORDE, FONDO, FUENTE, FUENTE_TITULO, GRIS, SUPERFICIE, SUPERFICIE2, TEXTO, Boton,
                    campo, menu, mezclar, mostrar_menu, pedir_texto)
from idioma import t

MAXIMO = 64  # asteriscos de una vez
LETRA = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]")  # lo que puede ir en un correo, sin la arroba


class Censurado(tk.Text):
    """Un correo en el que solo se puede escribir en los asteriscos, que van en morado (y lo que se
    pone en ellos también). El sitio donde toca escribir se ve marcado."""

    def __init__(self, padre, al_aceptar, al_cancelar, al_pasar):
        """al_aceptar: con Intro. al_cancelar: con Escape. al_pasar(-1 o 1): con las flechas de arriba y abajo."""
        # Apagado: así nada lo cambia por su cuenta; lo que se teclea lo pone _tecla
        super().__init__(padre, bg=SUPERFICIE, fg=TEXTO, font=(FUENTE, 19), height=1, width=1, wrap="char",
                         relief="flat", bd=0, highlightthickness=0, padx=0, pady=0, cursor="xterm",
                         state="disabled", takefocus=True)
        self.tag_configure("hueco", foreground=ACENTO)
        self.tag_configure("aqui", background=BORDE, underline=True)
        self.tag_raise("sel")
        self.original = ""
        self.letras, self.huecos = [], []  # lo que pone, y en qué letras había un asterisco
        self.aqui = 0                      # en cuál de los huecos se escribe (tras el último: en ninguno)
        self.bind("<Key>", self._tecla)
        for tecla in ("<Return>", "<KP_Enter>"):
            self.bind(tecla, lambda _e: al_aceptar() or "break")
        self.bind("<Escape>", lambda _e: al_cancelar() or "break")
        self.bind("<Up>", lambda _e: al_pasar(-1) or "break")
        self.bind("<Down>", lambda _e: al_pasar(1) or "break")
        self.bind("<<Paste>>", self._pegar)
        self.bind("<ButtonRelease-1>", self._clic)
        self.bind("<FocusIn>", lambda _e: self._pintar())
        self.bind("<FocusOut>", lambda _e: self.tag_remove("aqui", "1.0", "end"))
        self.bind("<Configure>", lambda _e: self._ajustar_alto())

    def poner(self, correo):
        """Si es el mismo que ya hay, se queda con lo que se haya escrito."""
        if correo != self.original:
            self.original, self.letras = correo, list(correo)
            self.huecos = [i for i, letra in enumerate(correo) if letra == "*"]
            self.aqui = 0
        self._pintar()

    def abrir(self, correo, huecos):
        """Uno de la lista: con lo escrito en sus huecos, y en el primero que quede vacío."""
        self.letras, self.huecos = list(correo), list(huecos)
        self.original = "".join("*" if i in huecos else letra for i, letra in enumerate(correo))
        self.aqui = next((n for n, i in enumerate(huecos) if correo[i] == "*"), len(huecos))
        self._pintar()

    def correo(self):
        return "".join(self.letras)

    def _pintar(self):
        self.copiable = self.correo()  # con el clic derecho (ver SUITE/seleccion.py)
        self.configure(state="normal")
        self.delete("1.0", "end")
        self.insert("1.0", self.copiable)
        self.configure(state="disabled")
        for i in self.huecos:
            self.tag_add("hueco", f"1.{i}")
        if self.aqui < len(self.huecos) and self.focus_get() is self:
            self.tag_add("aqui", f"1.{self.huecos[self.aqui]}")
        self._ajustar_alto()

    def _ajustar_alto(self):
        """Uno largo sigue en la línea de abajo."""
        lineas = max(1, int(self.tk.call(self._w, "count", "-update", "-displaylines", "1.0", "end")))
        if lineas != self.cget("height"):
            self.configure(height=lineas)

    def _escribir(self, texto):
        for letra in texto:
            if self.aqui < len(self.huecos) and LETRA.fullmatch(letra):
                self.letras[self.huecos[self.aqui]] = letra
                self.aqui += 1
        self._pintar()

    def _vaciar(self, hueco):
        if 0 <= hueco < len(self.huecos):
            self.letras[self.huecos[hueco]] = "*"
            self.aqui = hueco
            self._pintar()

    def _tecla(self, ev):
        if ev.keysym in ("Tab", "ISO_Left_Tab") or ev.state & 0x4 and ev.keysym.lower() == "c":
            return None  # pasar a otra cosa y copiar lo marcado, como siempre
        ir = {"Left": self.aqui - 1, "Right": self.aqui + 1, "Home": 0, "End": len(self.huecos)}
        if ev.keysym in ir:
            self.aqui = min(max(ir[ev.keysym], 0), len(self.huecos))
            self._pintar()
        elif ev.keysym == "BackSpace":
            self._vaciar(self.aqui - 1)
        elif ev.keysym == "Delete":
            self._vaciar(self.aqui)
        elif ev.char and not ev.state & 0xC:  # ni Ctrl ni Alt
            self._escribir(ev.char)
        return "break"

    def _pegar(self, _ev=None):
        try:
            self._escribir(self.clipboard_get())
        except tk.TclError:
            pass  # no hay texto copiado
        return "break"

    def _clic(self, ev):
        """Al hueco más cercano. Si se ha marcado texto para copiarlo, se deja como está."""
        if self.tag_ranges("sel"):
            self.focus_set()
            return
        letra = int(self.index(f"@{ev.x},{ev.y}").split(".")[1])
        if self.huecos:
            self.aqui = min(range(len(self.huecos)), key=lambda n: abs(self.huecos[n] - letra))
        self.focus_set()
        self._pintar()


class Tarjetas(tk.Canvas):
    """La lista: una tarjeta por correo, en tantas columnas como quepan. Lo que se escribió en los
    asteriscos (y los que quedan) va en morado."""
    ANCHO, ALTO, HUECO = 380, 58, 10  # el ancho, el mínimo: se reparten todo el sitio
    PASOS = 24                        # lo que tarda en apagarse la que se enciende, de 20 ms

    def __init__(self, padre, al_menu, al_doble):
        super().__init__(padre, bg=FONDO, highlightthickness=0, bd=0, yscrollincrement=1)
        self.correos, self.encima = [], None
        self.editando, self.marcados = set(), set()  # los id
        self.brillo = {}  # id -> lo encendida que está (de 1 a 0): la que se acaba de añadir
        self._reloj = None
        self.letras = [tkfont.Font(self, family=FUENTE, size=n) for n in (13, 12, 11, 10, 9)]
        self.bind("<Configure>", lambda _e: self.pintar())
        self.bind("<Motion>", lambda e: self._encima(self.cual(e)))
        self.bind("<Leave>", lambda _e: self._encima(None))
        self.bind("<ButtonRelease-3>", lambda e: self.cual(e) and al_menu(self.cual(e), e))
        self.bind("<Button-1>", self._marcar)
        self.bind("<Double-Button-1>", lambda e: self.cual(e) and al_doble(self.cual(e)))
        for suceso, cuanto in (("<Button-4>", -1), ("<Button-5>", 1)):
            self.bind(suceso, lambda _e, cuanto=cuanto: self._rueda(cuanto))
        self.bind("<MouseWheel>", lambda e: self._rueda(-1 if e.delta > 0 else 1))

    def poner(self, correos):
        self.correos = correos
        self.encima = None
        self.marcados &= {c["id"] for c in correos}
        self.pintar()

    def _sitio(self, n):
        """(x, y, ancho) de la tarjeta n."""
        ancho = max(1, self.winfo_width())
        columnas = max(1, (ancho + self.HUECO) // (self.ANCHO + self.HUECO))
        suyo = (ancho - self.HUECO * (columnas - 1)) / columnas
        return n % columnas * (suyo + self.HUECO), n // columnas * (self.ALTO + self.HUECO), suyo

    def _total(self):
        return self._sitio(len(self.correos) - 1)[1] + self.ALTO if self.correos else 0

    def cual(self, ev):
        """El correo que hay debajo del ratón, o None."""
        px, py = self.canvasx(ev.x), self.canvasy(ev.y)
        for n, correo in enumerate(self.correos):
            x, y, ancho = self._sitio(n)
            if x <= px < x + ancho and y <= py < y + self.ALTO:
                return correo
        return None

    def _marcar(self, ev):
        """Un clic lo marca, o lo desmarca. Fuera de las tarjetas, los desmarca todos."""
        correo = self.cual(ev)
        self.marcados = self.marcados ^ {correo["id"]} if correo else set()
        self.pintar()

    def _encima(self, correo):
        cual = correo and correo["id"]
        if cual != self.encima:
            self.encima = cual
            self.configure(cursor="hand2" if cual else "")
            self.pintar()

    def _rueda(self, cuanto):
        if self._total() > self.winfo_height():
            self.yview_scroll(cuanto * 40, "units")

    def pintar(self):
        self.delete("all")
        self.configure(scrollregion=(0, 0, self.winfo_width(), max(self._total(), 1)))
        if not self.correos:  # vacía: una arroba grande, apagada
            self.create_text(self.winfo_width() / 2, self.winfo_height() / 2, text="@", fill=SUPERFICIE,
                             font=(FUENTE_TITULO, 150, "bold"))
        for n, correo in enumerate(self.correos):
            self._tarjeta(n, correo)

    def _tarjeta(self, n, correo):
        x, y, ancho = self._sitio(n)
        viva = correo["id"] == self.encima or correo["id"] in self.editando | self.marcados
        fondo = mezclar(SUPERFICIE2 if viva else SUPERFICIE, ACENTO, 0.28 * (correo["id"] in self.marcados))
        fondo = mezclar(fondo, ACENTO, 0.75 * self.brillo.get(correo["id"], 0))
        self.create_rectangle(x, y, x + ancho - 1, y + self.ALTO - 1, fill=fondo,
                              outline=ACENTO if viva else BORDE)
        self.create_rectangle(x, y, x + 3, y + self.ALTO, fill=ACENTO, width=0)
        medio = y + self.ALTO / 2
        self.create_text(x + 20, medio, text=f"{n + 1:02}", anchor="w", fill=ACENTO_HOVER if viva else GRIS,
                         font=(FUENTE_TITULO, 11, "bold"))
        desde, sitio = x + 58, ancho - 58 - 16
        texto = correo["correo"]
        letra = next((f for f in self.letras if f.measure(texto) <= sitio), self.letras[-1])
        corto = texto
        if letra.measure(texto) > sitio:
            while corto and letra.measure(corto + "…") > sitio:
                corto = corto[:-1]
        huecos = set(correo["huecos"])
        # Por trozos del mismo color, cada uno donde acaba lo de antes
        inicio = 0
        for fin in range(1, len(corto) + 1):
            if fin == len(corto) or (fin in huecos) != (inicio in huecos):
                self.create_text(desde + letra.measure(corto[:inicio]), medio, text=corto[inicio:fin], anchor="w",
                                 font=letra, fill=mezclar(ACENTO, TEXTO, 0.25) if inicio in huecos else TEXTO)
                inicio = fin
        if corto != texto:
            self.create_text(desde + letra.measure(corto), medio, text="…", anchor="w", font=letra, fill=GRIS)

    def encender(self, cual):
        """La enseña (bajando si hace falta) y la enciende en morado, que se va apagando."""
        n = next((n for n, c in enumerate(self.correos) if c["id"] == cual), None)
        if n is None:
            return
        self.brillo[cual] = 1
        self.pintar()
        y, total, alto = self._sitio(n)[1], self._total(), self.winfo_height()
        if total > alto and not self.canvasy(0) <= y <= self.canvasy(0) + alto - self.ALTO:
            self.yview_moveto(max(0, y + self.ALTO - alto) / total)
        if self._reloj is None:
            self._reloj = self.after(20, self._apagar)

    def _apagar(self):
        self.brillo = {i: b - 1 / self.PASOS for i, b in self.brillo.items() if b > 1 / self.PASOS}
        self._reloj = self.after(20, self._apagar) if self.brillo else None
        self.pintar()

    def destroy(self):
        if self._reloj is not None:
            self.after_cancel(self._reloj)
        super().destroy()


class Caja(tk.Frame):
    """Un correo abierto para escribir en sus asteriscos, con sus botones."""

    def __init__(self, padre, app, correo=None):
        """correo: el de la lista que se edita. Sin él, es uno nuevo."""
        super().__init__(padre, bg=SUPERFICIE, highlightthickness=1, highlightbackground=BORDE)
        self.cual = correo and correo["id"]
        self.raya = tk.Frame(self, bg=BORDE, width=3)
        self.raya.pack(side="left", fill="y")
        dentro = tk.Frame(self, bg=SUPERFICIE, padx=18, pady=11)
        dentro.pack(side="left", fill="x", expand=True)
        self.btn_anadir = Boton(dentro, "Guardar" if correo else "Añadir", lambda: app.anadir(self), principal=True, padx=26)
        self.btn_anadir.pack(side="right", padx=(6, 0))
        self.btn_cancelar = Boton(dentro, "Cancelar", lambda: app.cancelar(self))
        self.btn_cancelar.pack(side="right", padx=(16, 0))
        self.censurado = Censurado(dentro, lambda: app.anadir(self), lambda: app.cancelar(self),
                                   lambda hacia: app.pasar(self, hacia))
        self.censurado.pack(side="left", fill="x", expand=True)
        # En cuál se está escribiendo: la que tiene la raya encendida
        self.censurado.bind("<FocusIn>", lambda _e: (self.raya.configure(bg=ACENTO), app.enfocar(self)), add="+")
        self.censurado.bind("<FocusOut>", lambda _e: self.raya.configure(bg=BORDE), add="+")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Correos")
        self.geometry("1100x760")
        self.minsize(860, 600)
        self.configure(bg=FONDO)
        self.cajas = []  # las abiertas, de arriba abajo
        self._estilos()
        raiz = tk.Frame(self, bg=FONDO, padx=22, pady=16)
        raiz.pack(fill="both", expand=True)
        tk.Label(raiz, text="CORREOS", bg=FONDO, fg=TEXTO,
                 font=(FUENTE_TITULO, 24, "bold")).pack(anchor="w")
        linea = tk.Frame(raiz, bg=FONDO)
        linea.pack(fill="x", pady=(12, 0))
        self.btn_sustituir = Boton(linea, "Sustituir", self.sustituir, principal=True, padx=26, pady=9)
        self.btn_sustituir.pack(side="right", padx=(8, 0))
        self.btn_asteriscos = Boton(linea, "Asteriscos", self.pedir_asteriscos, pady=9)
        self.btn_asteriscos.pack(side="right", padx=(8, 0))
        self.texto = tk.StringVar()
        self.entrada = campo(linea, self.texto)
        self.entrada.configure(font=(FUENTE, 13))
        self.entrada.copiable = True  # con el clic derecho, sin marcarlo (ver SUITE/seleccion.py)
        self.entrada.pack(side="left", fill="x", expand=True, ipady=7)
        self.entrada.bind("<Return>", lambda _e: self.sustituir())
        self.entrada.bind("<KP_Enter>", lambda _e: self.sustituir())
        self.entrada.bind("<Down>", lambda _e: self.cajas and self.cajas[0].censurado.focus_set())
        self._construir_cajas(raiz)
        self._construir_lista(raiz)
        try:
            self.tarjetas.poner(lista.todos())
        except Exception as error:  # estropeada: que lo demás funcione
            self.after(300, lambda error=error: messagebox.showerror("No se pudo abrir la lista", str(error), parent=self))
        self._contar()
        self.entrada.focus_set()

    def _estilos(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Vertical.TScrollbar", background=BORDE, troughcolor=FONDO, borderwidth=0, arrowsize=9,
                    relief="flat", gripcount=0, bordercolor=FONDO, lightcolor=BORDE, darkcolor=BORDE)
        s.map("Vertical.TScrollbar", background=[("active", ACENTO)])
        s.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"children": [
            ("Vertical.Scrollbar.thumb", {"expand": 1, "sticky": "nswe"})], "sticky": "ns"})])
        s.configure("TCombobox", fieldbackground=SUPERFICIE2, background=SUPERFICIE2, foreground=TEXTO,
                    arrowcolor=GRIS, bordercolor=BORDE, lightcolor=SUPERFICIE2, darkcolor=SUPERFICIE2, padding=5)
        s.map("TCombobox", fieldbackground=[("readonly", SUPERFICIE2)], foreground=[("readonly", TEXTO)],
              selectbackground=[("readonly", SUPERFICIE2)], selectforeground=[("readonly", TEXTO)])
        self.option_add("*TCombobox*Listbox.background", SUPERFICIE2)
        self.option_add("*TCombobox*Listbox.foreground", TEXTO)
        self.option_add("*TCombobox*Listbox.selectBackground", ACENTO)
        self.option_add("*TCombobox*Listbox.font", (FUENTE, 10))

    def _construir_cajas(self, raiz):
        """Donde van las cajas. Si son muchas, ocupan media ventana como mucho y se baja con la rueda."""
        self.raiz = raiz
        self.sitio_cajas = tk.Canvas(raiz, bg=FONDO, highlightthickness=0, bd=0, height=1, yscrollincrement=1)
        self.sitio_cajas.pack(fill="x")
        self.dentro_cajas = tk.Frame(self.sitio_cajas, bg=FONDO)
        ventana = self.sitio_cajas.create_window(0, 0, window=self.dentro_cajas, anchor="nw")
        self.sitio_cajas.bind("<Configure>", lambda e: self.sitio_cajas.itemconfigure(ventana, width=e.width))
        self.dentro_cajas.bind("<Configure>", lambda _e: self._medir_cajas())
        raiz.bind("<Configure>", lambda _e: self._medir_cajas(), add="+")

    def _medir_cajas(self):
        alto = self.dentro_cajas.winfo_reqheight() if self.cajas else 1
        self.sitio_cajas.configure(scrollregion=(0, 0, 1, alto), height=min(alto, max(90, self.raiz.winfo_height() // 2)))

    def _rueda_cajas(self, cuanto):
        if self.dentro_cajas.winfo_reqheight() > self.sitio_cajas.winfo_height():
            self.sitio_cajas.yview_scroll(cuanto * 40, "units")

    def enfocar(self, caja):
        """Que se vea entera la caja en la que se escribe."""
        self.update_idletasks()
        if caja not in self.cajas:
            return
        arriba, alto = caja.winfo_y(), self.sitio_cajas.winfo_height()
        abajo, total = arriba + caja.winfo_height(), max(1, self.dentro_cajas.winfo_reqheight())
        visto = self.sitio_cajas.canvasy(0)
        if arriba < visto or abajo > visto + alto:
            self.sitio_cajas.yview_moveto((arriba if arriba < visto else abajo - alto) / total)

    def _construir_lista(self, raiz):
        cabecera = tk.Frame(raiz, bg=FONDO)
        cabecera.pack(fill="x", pady=(22, 10))
        tk.Label(cabecera, text="LISTA", bg=FONDO, fg=TEXTO, font=(FUENTE_TITULO, 13, "bold")).pack(side="left")
        self.cuenta = tk.Label(cabecera, bg=ACENTO, fg=TEXTO, font=(FUENTE, 9, "bold"), padx=8, pady=1)
        tk.Frame(cabecera, bg=BORDE, height=1).pack(side="right", fill="x", expand=True, padx=(12, 0))
        cuerpo = tk.Frame(raiz, bg=FONDO)
        cuerpo.pack(fill="both", expand=True)
        self.tarjetas = Tarjetas(cuerpo, self._menu, lambda correo: self.editar([correo]))
        self.tarjetas.pack(side="left", fill="both", expand=True)
        barra = ttk.Scrollbar(cuerpo, command=self.tarjetas.yview)

        def mover(desde, hasta):  # la barra, solo si no caben todas
            barra.set(desde, hasta)
            if float(desde) <= 0 and float(hasta) >= 1:
                barra.pack_forget()
            elif not barra.winfo_manager():
                barra.pack(side="right", fill="y", padx=(8, 0), before=self.tarjetas)
        self.tarjetas.configure(yscrollcommand=mover)

    def _contar(self):
        cuantos = len(self.tarjetas.correos)
        self.cuenta.configure(text=str(cuantos))
        if cuantos:
            self.cuenta.pack(side="left", padx=(10, 0))
        else:
            self.cuenta.pack_forget()

    # ---------- Las cajas ----------
    def _abrir_caja(self, correo=None):
        caja = Caja(self.dentro_cajas, self, correo)
        caja.pack(fill="x", pady=(14 if not self.cajas else 8, 0))
        self.cajas.append(caja)
        piezas = [caja]
        while piezas:
            pieza = piezas.pop()
            piezas += pieza.winfo_children()
            for suceso, cuanto in (("<Button-4>", -1), ("<Button-5>", 1)):
                pieza.bind(suceso, lambda _e, cuanto=cuanto: self._rueda_cajas(cuanto) or "break")
        self._cajas_cambian()
        return caja

    def _cerrar_caja(self, caja):
        """La quita, y se sigue en la siguiente (o en la última, o arriba si no queda ninguna)."""
        n = self.cajas.index(caja)
        self.cajas.remove(caja)
        caja.destroy()
        if self.cajas:
            self.cajas[0].pack_configure(pady=(14, 0))
            self.cajas[min(n, len(self.cajas) - 1)].censurado.focus_set()
        else:
            self.entrada.focus_set()
        self._cajas_cambian()

    def _cajas_cambian(self):
        self._medir_cajas()
        self.tarjetas.editando = {c.cual for c in self.cajas} - {None}
        self.tarjetas.pintar()

    def sustituir(self):
        """Pone el correo escrito debajo, en una caja, y deja el hueco libre para otro."""
        correo = "".join(self.texto.get().split())
        if not correo:
            return
        caja = next((c for c in self.cajas if c.cual is None and c.censurado.original == correo), None)
        if caja is None:
            caja = self._abrir_caja()
            caja.censurado.poner(correo)
        self.texto.set("")
        caja.censurado.focus_set()

    def pasar(self, caja, hacia):
        """A la caja de arriba o a la de abajo. De la primera, al hueco para escribir."""
        n = self.cajas.index(caja) + hacia
        if n < 0:
            self.entrada.focus_set()
        elif n < len(self.cajas):
            self.cajas[n].censurado.focus_set()

    def cancelar(self, caja):
        """La cierra sin guardar. Uno nuevo vuelve al hueco, marcado, por si se quería corregir."""
        original = caja.censurado.original
        self._cerrar_caja(caja)
        if caja.cual is None and not self.texto.get():
            self.texto.set(original)
            self.entrada.select_range(0, "end")
            self.entrada.icursor("end")
            self.entrada.focus_set()

    def anadir(self, caja):
        """Lo pasa a la lista y cierra la caja. Si es uno de ella, guarda el cambio."""
        correo, huecos = caja.censurado.correo(), caja.censurado.huecos
        repetido = next((c["id"] for c in self.tarjetas.correos
                         if c["correo"].lower() == correo.lower() and c["id"] != caja.cual), None)
        if repetido is not None:  # ya está: se enseña cuál es
            if caja.cual is None:
                self._cerrar_caja(caja)
            self.update_idletasks()
            self.tarjetas.encender(repetido)
            return
        try:
            cual = caja.cual
            if cual is None:
                cual = lista.anadir(correo, huecos)
            else:
                lista.cambiar(cual, correo, huecos)
            correos = lista.todos()
        except Exception as error:
            messagebox.showerror("No se pudo guardar", str(error), parent=self)
            return
        self._cerrar_caja(caja)
        self.tarjetas.poner(correos)
        self._contar()
        self.update_idletasks()  # con la caja ya fuera: que se sepa qué parte de la lista se ve
        self.tarjetas.encender(cual)

    # ---------- La lista ----------
    def _menu(self, correo, ev):
        """Para el que se pulsa o, si está marcado, para todos los marcados."""
        marcados = self.tarjetas.marcados
        cuales = [c for c in self.tarjetas.correos if c["id"] in marcados] if correo["id"] in marcados else [correo]
        cuantos = f" ({len(cuales)})" if len(cuales) > 1 else ""
        m = menu(self)
        m.add_command(label=f"Editar{cuantos}", command=lambda: self.editar(cuales))
        m.add_command(label=f"Copiar{cuantos}", command=lambda: self.copiar(cuales))
        m.add_command(label=f"Llevar al Tablón{cuantos}", command=lambda: DialogoTablon(self, cuales))
        m.add_command(label=f"Eliminar{cuantos}", command=lambda: self.eliminar(cuales))
        mostrar_menu(m, ev.x_root, ev.y_root)

    def copiar(self, correos):
        self.clipboard_clear()
        self.clipboard_append("\n".join(c["correo"] for c in correos))

    def editar(self, correos):
        """Abre cada uno en su caja (si ya lo está, se queda como esté)."""
        self.tarjetas.marcados = set()
        abiertas = {c.cual: c for c in self.cajas}
        primera = None
        for correo in correos:
            caja = abiertas.get(correo["id"])
            if caja is None:
                caja = self._abrir_caja(correo)
                caja.censurado.abrir(correo["correo"], correo["huecos"])
            primera = primera or caja
        self._cajas_cambian()
        primera.censurado.focus_set()

    def eliminar(self, correos):
        if not messagebox.askyesno("Eliminar", "¿Estás seguro?", parent=self):
            return
        ids = {c["id"] for c in correos}
        try:
            lista.eliminar(ids)
            quedan = lista.todos()
        except Exception as error:
            messagebox.showerror("Eliminar", str(error), parent=self)
            return
        for caja in [c for c in self.cajas if c.cual in ids]:
            self._cerrar_caja(caja)
        self.tarjetas.poner(quedan)
        self._contar()

    # ---------- Los asteriscos ----------
    def pedir_asteriscos(self):
        cuantos = pedir_texto(self, "¿Cuántos asteriscos?")
        while cuantos is not None:
            if cuantos.isdecimal() and 1 <= int(cuantos) <= MAXIMO:
                self.poner_asteriscos(int(cuantos))
                break
            messagebox.showwarning("Asteriscos", f"Escribe un número del 1 al {MAXIMO}", parent=self)
            cuantos = pedir_texto(self, "¿Cuántos asteriscos?")
        self.entrada.focus_set()

    def poner_asteriscos(self, cuantos):
        """Donde está el cursor, que se queda detrás de ellos. Si hay algo marcado, en su lugar."""
        e = self.entrada
        if e.selection_present():
            sitio = e.index("sel.first")
            e.delete("sel.first", "sel.last")
            e.icursor(sitio)
        e.insert("insert", "*" * cuantos)


class DialogoTablon(tk.Toplevel):
    """Elegir a qué escritorio del Tablón van esos correos."""

    def __init__(self, app, correos):
        super().__init__(app)
        self.withdraw()
        self.app, self.correos = app, [c["correo"] for c in correos]
        self.title("Llevar al Tablón")
        self.configure(bg=FONDO)
        self.resizable(False, False)
        self.transient(app)
        raiz = tk.Frame(self, bg=FONDO, padx=22, pady=18)
        raiz.pack(fill="both", expand=True)
        tk.Label(raiz, text="Llevar al Tablón", bg=FONDO, fg=TEXTO, font=(FUENTE, 15, "bold")).pack(anchor="w")
        uno = len(correos) == 1
        tk.Label(raiz, text=self.correos[0] if uno else f"{len(correos)} correos", bg=FONDO, fg=GRIS,
                 font=(FUENTE, 9), wraplength=420, justify="left").pack(anchor="w", pady=(2, 16))
        tk.Label(raiz, text="ESCRITORIO DEL TABLÓN", bg=FONDO, fg=GRIS, font=(FUENTE, 8, "bold")).pack(anchor="w")
        try:
            self.escritorios = al_tablon.escritorios()
        except Exception as error:
            self.escritorios = []
            messagebox.showerror("No se pudo abrir el tablón", str(error), parent=app)
        self.destino = ttk.Combobox(raiz, state="readonly", width=36, values=[
            n for _i, n in self.escritorios] + [idioma.pintar(t("＋ Nuevo escritorio"))])
        self.destino.current(0)
        self.destino.pack(fill="x", pady=(4, 0), ipady=4)
        self._nombre_de_escritorio(raiz)
        botones = tk.Frame(raiz, bg=FONDO)
        botones.pack(fill="x", pady=(20, 0))
        self.btn_anadir = Boton(botones, "Añadir", self.anadir, principal=True)
        self.btn_anadir.pack(side="right")
        Boton(botones, "Cancelar", self.destroy).pack(side="right", padx=6)
        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Return>", lambda _e: self.anadir())
        self.update_idletasks()
        x = app.winfo_rootx() + (app.winfo_width() - self.winfo_reqwidth()) // 2
        y = app.winfo_rooty() + (app.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.deiconify()
        self._espera = self.after(50, self._modal)

    def _nombre_de_escritorio(self, raiz):
        """Con "Nuevo escritorio" elegido, un campo con su nombre: el que le pondría el tablón."""
        usados, n = {nombre for _i, nombre in self.escritorios}, 1
        while t(f"Escritorio {n}") in usados:
            n += 1
        self.nombre_nuevo = tk.StringVar(value=t(f"Escritorio {n}"))
        caja = tk.Frame(raiz, bg=FONDO)
        tk.Label(caja, text="NOMBRE DEL ESCRITORIO", bg=FONDO, fg=GRIS, font=(FUENTE, 8, "bold")).pack(anchor="w")
        entrada = campo(caja, self.nombre_nuevo)
        entrada.pack(fill="x", pady=(4, 0), ipady=6)

        def ver(_ev=None):
            if self.destino.current() >= len(self.escritorios):
                caja.pack(fill="x", pady=(16, 0), after=self.destino)
                entrada.select_range(0, "end")
                entrada.focus_set()
            else:
                caja.pack_forget()
        self.destino.bind("<<ComboboxSelected>>", ver)
        ver()

    def destroy(self):
        self.after_cancel(self._espera)
        super().destroy()

    def _modal(self):
        try:
            self.grab_set()
            self.focus_force()  # que Intro y Escape le lleguen
        except tk.TclError:
            pass

    def anadir(self):
        elegido = self.destino.current()
        nuevo = elegido >= len(self.escritorios)
        escritorio = self.nombre_nuevo.get().strip() or t("Escritorio")
        try:
            al_tablon.anadir(self.correos, None if nuevo else self.escritorios[elegido][0], escritorio)
        except Exception as error:
            messagebox.showerror("No se pudo añadir", str(error), parent=self)
            return
        self.destroy()
        self.app.tarjetas.marcados = set()
        self.app.tarjetas.pintar()
        cuantos, donde = len(self.correos), escritorio if nuevo else self.escritorios[elegido][1]
        messagebox.showinfo("Añadido al tablón", f"Identidad añadida a «{donde}»" if cuantos == 1 else
                            f"{cuantos} identidades añadidas a «{donde}»", parent=self.app)


if __name__ == "__main__":
    App().mainloop()
