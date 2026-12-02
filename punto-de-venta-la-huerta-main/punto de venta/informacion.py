import tkinter as tk
from tkinter import ttk
from contextlib import closing
import datetime
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

COLOR_FONDO = "#C6D9E3"
COLOR_BARRA = "#4F7CAC"
MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


class Informacion(tk.Frame):
    """Dashboard general: ventas diarias, semanales, mensuales y anuales.

    Suma las ventas de mostrador (tabla `ventas`) y los pedidos Rappi
    entregados (tabla `pedidos_rappi`).
    """

    REFRESCO_MS = 15000  # actualización automática cada 15 s

    def __init__(self, padre):
        super().__init__(padre)
        self.modo_grafica = tk.StringVar(value="diario")
        self.widgets()
        self.actualizar()
        self.after(self.REFRESCO_MS, self._auto_actualizar)

    # ------------------------------------------------------------------
    # FRONTEND
    # ------------------------------------------------------------------
    def widgets(self):
        tk.Label(self, text="Dashboard del negocio", font="sans 22 bold", bg=COLOR_FONDO).place(x=20, y=8)
        self.label_actualizado = tk.Label(self, text="", font="sans 11", bg=COLOR_FONDO)
        self.label_actualizado.place(x=640, y=20)
        tk.Button(self, text="Actualizar", font="sans 14 bold", command=self.actualizar
                  ).place(x=940, y=10, width=140, height=38)

        # Tarjetas
        self.tarjetas = {}
        for i, (clave, titulo) in enumerate((("hoy", "Ventas de hoy"), ("semana", "Ventas de la semana"),
                                             ("mes", "Ventas del mes"), ("anio", "Ventas del año"))):
            card = tk.Frame(self, bg="white", highlightbackground="gray", highlightthickness=1)
            card.place(x=20 + i * 270, y=60, width=250, height=110)
            tk.Label(card, text=titulo, font="sans 12 bold", bg="white").place(x=10, y=8)
            monto = tk.Label(card, text="$ 0.00", font="sans 22 bold", bg="white")
            monto.place(x=10, y=36)
            detalle = tk.Label(card, text="", font="sans 9", bg="white", fg="#555555")
            detalle.place(x=10, y=82)
            self.tarjetas[clave] = (monto, detalle)

        # Resumen por periodo
        lf_resumen = tk.LabelFrame(self, text="Resumen general", font="sans 14 bold", bg=COLOR_FONDO)
        lf_resumen.place(x=20, y=185, width=490, height=215)
        cols = ("Periodo", "Mostrador", "Rappi", "Total", "Operaciones")
        self.tre_resumen = ttk.Treeview(lf_resumen, columns=cols, show="headings", height=4)
        self.tre_resumen.place(x=5, y=5, width=470, height=150)
        for col, ancho in zip(cols, (100, 100, 90, 100, 80)):
            self.tre_resumen.heading(col, text=col)
            self.tre_resumen.column(col, width=ancho, anchor="center")

        # Más vendidos
        lf_top = tk.LabelFrame(self, text="Más vendidos del mes (mostrador)", font="sans 14 bold", bg=COLOR_FONDO)
        lf_top.place(x=20, y=405, width=490, height=195)
        cols = ("Producto", "Cantidad", "Total")
        self.tre_top = ttk.Treeview(lf_top, columns=cols, show="headings", height=5)
        self.tre_top.place(x=5, y=5, width=470, height=145)
        for col, ancho in zip(cols, (250, 100, 120)):
            self.tre_top.heading(col, text=col)
            self.tre_top.column(col, width=ancho, anchor="center")

        # Gráfica
        lf_graf = tk.LabelFrame(self, text="Ventas por periodo", font="sans 14 bold", bg=COLOR_FONDO)
        lf_graf.place(x=525, y=185, width=555, height=415)
        for i, (valor, texto) in enumerate((("diario", "Diario"), ("semanal", "Semanal"),
                                            ("mensual", "Mensual"), ("anual", "Anual"))):
            tk.Radiobutton(lf_graf, text=texto, value=valor, variable=self.modo_grafica,
                           font="sans 12 bold", bg=COLOR_FONDO, activebackground=COLOR_FONDO,
                           command=self.actualizar).place(x=5 + i * 132, y=3)
        self.canvas = tk.Canvas(lf_graf, width=535, height=325, bg="white",
                                highlightbackground="gray", highlightthickness=1)
        self.canvas.place(x=5, y=40)

    # ------------------------------------------------------------------
    # BACKEND (SQLite)
    # ------------------------------------------------------------------
    def total_rango(self, conn, desde, hasta):
        """Devuelve (mostrador, rappi, tickets, pedidos_rappi) entre dos fechas (inclusive)."""
        d, h = desde.isoformat(), hasta.isoformat()
        mostrador, tickets, rappi, pedidos = 0.0, 0, 0.0, 0
        try:
            mostrador, tickets = conn.execute(
                "SELECT COALESCE(SUM(total), 0), COUNT(DISTINCT factura) FROM ventas "
                "WHERE fecha BETWEEN ? AND ?", (d, h)).fetchone()
        except sqlite3.OperationalError:
            pass  # la tabla aún no existe
        try:
            rappi, pedidos = conn.execute(
                "SELECT COALESCE(SUM(monto), 0), COUNT(*) FROM pedidos_rappi "
                "WHERE estado = 'Entregado' AND fecha_entrega BETWEEN ? AND ?", (d, h)).fetchone()
        except sqlite3.OperationalError:
            pass
        return mostrador, rappi, tickets, pedidos

    def total_general(self, conn, desde, hasta):
        mostrador, rappi, _, _ = self.total_rango(conn, desde, hasta)
        return mostrador + rappi

    def serie_grafica(self, conn, modo):
        hoy = datetime.date.today()
        datos = []
        if modo == "diario":
            titulo = "Últimos 7 días"
            for i in range(6, -1, -1):
                dia = hoy - datetime.timedelta(days=i)
                datos.append((dia.strftime("%d/%m"), self.total_general(conn, dia, dia)))
        elif modo == "semanal":
            titulo = "Últimas 8 semanas (inicio lunes)"
            lunes = hoy - datetime.timedelta(days=hoy.weekday())
            for i in range(7, -1, -1):
                ini = lunes - datetime.timedelta(weeks=i)
                fin = min(ini + datetime.timedelta(days=6), hoy)
                datos.append((ini.strftime("%d/%m"), self.total_general(conn, ini, fin)))
        elif modo == "mensual":
            titulo = f"Ventas por mes - {hoy.year}"
            for m in range(1, 13):
                ini = datetime.date(hoy.year, m, 1)
                if ini > hoy:
                    datos.append((MESES[m - 1], 0.0))
                    continue
                sig = datetime.date(hoy.year + (m == 12), (m % 12) + 1, 1)
                datos.append((MESES[m - 1], self.total_general(conn, ini, sig - datetime.timedelta(days=1))))
        else:
            titulo = "Últimos 5 años"
            for y in range(hoy.year - 4, hoy.year + 1):
                datos.append((str(y), self.total_general(conn, datetime.date(y, 1, 1), datetime.date(y, 12, 31))))
        return titulo, datos

    def actualizar(self):
        hoy = datetime.date.today()
        rangos = {
            "hoy": (hoy, hoy),
            "semana": (hoy - datetime.timedelta(days=hoy.weekday()), hoy),
            "mes": (hoy.replace(day=1), hoy),
            "anio": (datetime.date(hoy.year, 1, 1), hoy),
        }
        nombres = {"hoy": "Hoy", "semana": "Esta semana", "mes": "Este mes", "anio": "Este año"}

        try:
            with closing(sqlite3.connect(DB_PATH)) as conn:
                resultados = {k: self.total_rango(conn, *r) for k, r in rangos.items()}
                titulo, serie = self.serie_grafica(conn, self.modo_grafica.get())
                try:
                    top = conn.execute(
                        "SELECT articulo, SUM(cantidad), SUM(total) FROM ventas WHERE fecha BETWEEN ? AND ? "
                        "GROUP BY articulo ORDER BY SUM(total) DESC LIMIT 5",
                        (rangos["mes"][0].isoformat(), hoy.isoformat())).fetchall()
                except sqlite3.OperationalError:
                    top = []
        except sqlite3.Error:
            return  # se reintenta en el siguiente refresco

        for item in self.tre_resumen.get_children():
            self.tre_resumen.delete(item)
        for clave, (mostrador, rappi, tickets, pedidos) in resultados.items():
            total = mostrador + rappi
            monto_lbl, detalle_lbl = self.tarjetas[clave]
            monto_lbl.config(text=f"$ {total:,.2f}")
            detalle_lbl.config(text=f"{tickets} ventas · {pedidos} pedidos Rappi")
            self.tre_resumen.insert("", "end", values=(nombres[clave], f"${mostrador:,.2f}",
                                                       f"${rappi:,.2f}", f"${total:,.2f}", tickets + pedidos))

        for item in self.tre_top.get_children():
            self.tre_top.delete(item)
        for articulo, cantidad, total in top:
            self.tre_top.insert("", "end", values=(articulo, cantidad, f"${total:,.2f}"))

        self.dibujar_grafica(titulo, serie)
        self.label_actualizado.config(text="Actualizado: " + datetime.datetime.now().strftime("%H:%M:%S"))

    def _auto_actualizar(self):
        self.actualizar()
        self.after(self.REFRESCO_MS, self._auto_actualizar)

    def dibujar_grafica(self, titulo, datos):
        c = self.canvas
        c.delete("all")
        w, h = int(c["width"]), int(c["height"])
        izq, der, arriba, abajo = 60, 15, 32, 35
        c.create_text(w / 2, 15, text=titulo, font="sans 11 bold")

        maximo = max([v for _, v in datos] + [0])
        if maximo <= 0:
            c.create_text(w / 2, h / 2, text="Sin ventas registradas en este periodo", font="sans 12")
            return

        alto = h - arriba - abajo
        for i in range(5):
            y = arriba + alto - alto * i / 4
            c.create_line(izq, y, w - der, y, fill="#E0E0E0")
            c.create_text(izq - 6, y, text=f"{maximo * i / 4:,.0f}", anchor="e", font="sans 8")

        slot = (w - izq - der) / len(datos)
        barra = slot * 0.6
        for i, (etiqueta, valor) in enumerate(datos):
            x0 = izq + i * slot + (slot - barra) / 2
            y0 = arriba + alto - alto * valor / maximo
            c.create_rectangle(x0, y0, x0 + barra, arriba + alto, fill=COLOR_BARRA, outline="")
            if valor > 0:
                c.create_text(x0 + barra / 2, y0 - 8, text=f"{valor:,.0f}", font="sans 8")
            c.create_text(x0 + barra / 2, arriba + alto + 14, text=etiqueta, font="sans 9")