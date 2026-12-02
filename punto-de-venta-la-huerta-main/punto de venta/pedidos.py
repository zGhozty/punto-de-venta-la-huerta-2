import tkinter as tk
from tkinter import ttk, messagebox
from contextlib import closing
import datetime
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

COLOR_FONDO = "#C6D9E3"


def leer_decimal(texto):
    """Convierte '2.5' o '2,5' en float (3 decimales). Devuelve None si no es válido."""
    try:
        valor = float(str(texto).strip().replace(",", "."))
    except ValueError:
        return None
    if valor != valor or valor in (float("inf"), float("-inf")):
        return None
    return round(valor, 3)


def formato_cantidad(valor):
    """Muestra 3.0 como '3' y 2.5 como '2.5'."""
    try:
        return ("%.3f" % float(valor)).rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        return str(valor)


class Pedidos(tk.Frame):
    """Módulo de pedidos a domicilio (plataforma RAPPI)."""

    ESTADOS = ("Todos", "Pendiente", "Entregado", "Cancelado")

    def __init__(self, padre):
        super().__init__(padre)
        self.id_seleccionado = None
        self.productos = []
        self.crear_tabla()
        self.widgets()
        self.cargar_productos()
        self.cargar_pedidos()

    # ------------------------------------------------------------------
    # BACKEND (SQLite)
    # ------------------------------------------------------------------
    def consultar(self, sql, params=(), silencioso=False):
        try:
            with closing(sqlite3.connect(DB_PATH)) as conn:
                return conn.execute(sql, params).fetchall()
        except sqlite3.Error as e:
            if not silencioso:
                messagebox.showerror("Error", f"Error de base de datos: {e}")
            return []

    def ejecutar(self, sql, params=()):
        try:
            with closing(sqlite3.connect(DB_PATH)) as conn:
                with conn:  # commit automático
                    conn.execute(sql, params)
            return True
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Error de base de datos: {e}")
            return False

    def crear_tabla(self):
        self.ejecutar("""
            CREATE TABLE IF NOT EXISTS pedidos_rappi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente TEXT NOT NULL,
                direccion TEXT NOT NULL,
                producto TEXT NOT NULL,
                cantidad REAL NOT NULL,
                monto REAL NOT NULL,
                estado TEXT NOT NULL DEFAULT 'Pendiente',
                fecha TEXT,
                hora TEXT,
                fecha_entrega TEXT
            )
        """)

    def obtener_pedido(self, id_pedido):
        filas = self.consultar(
            "SELECT id, cliente, direccion, producto, cantidad, monto, estado "
            "FROM pedidos_rappi WHERE id = ?", (id_pedido,))
        return filas[0] if filas else None

    # ------------------------------------------------------------------
    # FRONTEND
    # ------------------------------------------------------------------
    def widgets(self):
        # Encabezado RAPPI
        lbl_rappi = tk.Label(self, text="RAPPI", font="sans 32 bold", fg="black", bg=COLOR_FONDO)
        lbl_rappi.place(relx=0.5, y=5, anchor="n")

        lbl_filtro = tk.Label(self, text="Mostrar:", font="sans 14 bold", bg=COLOR_FONDO)
        lbl_filtro.place(x=770, y=24)
        self.filtro_estado = ttk.Combobox(self, values=self.ESTADOS, state="readonly", font="sans 14 bold")
        self.filtro_estado.set("Todos")
        self.filtro_estado.place(x=870, y=20, width=200, height=36)
        self.filtro_estado.bind("<<ComboboxSelected>>", lambda e: self.cargar_pedidos())

        # Formulario
        self.labelframe = tk.LabelFrame(self, text="Datos del pedido", font="sans 16 bold", bg=COLOR_FONDO)
        self.labelframe.place(x=20, y=70, width=330, height=520)

        self._etiqueta("Nombre del cliente:", 10, 5)
        self.entry_cliente = ttk.Entry(self.labelframe, font="sans 14 bold")
        self.entry_cliente.place(x=10, y=32, width=300, height=35)

        self._etiqueta("Dirección:", 10, 75)
        self.entry_direccion = ttk.Entry(self.labelframe, font="sans 14 bold")
        self.entry_direccion.place(x=10, y=102, width=300, height=35)

        self._etiqueta("Producto:", 10, 145)
        self.entry_producto = ttk.Combobox(self.labelframe, font="sans 14 bold",
                                           postcommand=self.cargar_productos)
        self.entry_producto.place(x=10, y=172, width=300, height=35)
        self.entry_producto.bind("<<ComboboxSelected>>", self.calcular_monto)
        self.entry_producto.bind("<KeyRelease>", self.filtrar_productos)

        self._etiqueta("Cantidad:", 10, 215)
        self.entry_cantidad = ttk.Entry(self.labelframe, font="sans 14 bold")
        self.entry_cantidad.place(x=10, y=242, width=130, height=35)
        self.entry_cantidad.bind("<KeyRelease>", self.calcular_monto)

        self._etiqueta("Monto a pagar:", 160, 215)
        self.entry_monto = ttk.Entry(self.labelframe, font="sans 14 bold")
        self.entry_monto.place(x=160, y=242, width=150, height=35)

        tk.Button(self.labelframe, text="Agregar pedido", font="sans 14 bold",
                  command=self.agregar_pedido).place(x=10, y=300, width=300, height=40)
        tk.Button(self.labelframe, text="Modificar pedido", font="sans 14 bold",
                  command=self.modificar_pedido).place(x=10, y=350, width=300, height=40)
        tk.Button(self.labelframe, text="Limpiar formulario", font="sans 14 bold",
                  command=self.limpiar_formulario).place(x=10, y=400, width=300, height=40)

        tk.Label(self.labelframe, text="El monto se calcula con el precio del inventario; "
                 "puedes ajustarlo (p. ej. si agregas envío).",
                 font="sans 10", bg=COLOR_FONDO, wraplength=300, justify="left"
                 ).place(x=10, y=450)

        # Tabla
        treFrame = tk.Frame(self, bg="white")
        treFrame.place(x=370, y=70, width=710, height=430)

        scrol_y = ttk.Scrollbar(treFrame)
        scrol_y.pack(side=tk.RIGHT, fill=tk.Y)
        scrol_x = ttk.Scrollbar(treFrame, orient=tk.HORIZONTAL)
        scrol_x.pack(side=tk.BOTTOM, fill=tk.X)

        columnas = ("ID", "Cliente", "Dirección", "Producto", "Cantidad", "Monto", "Estado", "Fecha")
        self.tre = ttk.Treeview(treFrame, yscrollcommand=scrol_y.set, xscrollcommand=scrol_x.set,
                                columns=columnas, show="headings", selectmode="browse")
        self.tre.pack(expand=True, fill=tk.BOTH)
        scrol_y.config(command=self.tre.yview)
        scrol_x.config(command=self.tre.xview)

        anchos = {"ID": 45, "Cliente": 120, "Dirección": 170, "Producto": 120,
                  "Cantidad": 70, "Monto": 90, "Estado": 90, "Fecha": 90}
        for col in columnas:
            self.tre.heading(col, text=col)
            self.tre.column(col, width=anchos[col], anchor="center")

        self.tre.tag_configure("Cancelado", foreground="#9E9E9E")
        self.tre.tag_configure("Entregado", foreground="#2E7D32")
        self.tre.bind("<<TreeviewSelect>>", self.al_seleccionar)

        # Acciones sobre el pedido seleccionado
        tk.Button(self, text="Marcar entregado", font="sans 14 bold",
                  command=self.marcar_entregado).place(x=370, y=515, width=220, height=40)
        tk.Button(self, text="Cancelar pedido", font="sans 14 bold",
                  command=self.cancelar_pedido).place(x=610, y=515, width=220, height=40)
        tk.Button(self, text="Borrar pedido", font="sans 14 bold",
                  command=self.borrar_pedido).place(x=850, y=515, width=220, height=40)

        self.label_resumen = tk.Label(self, text="", font="sans 14 bold", bg=COLOR_FONDO)
        self.label_resumen.place(x=370, y=565)

    def _etiqueta(self, texto, x, y):
        tk.Label(self.labelframe, text=texto, font="sans 14 bold", bg=COLOR_FONDO).place(x=x, y=y)

    # ------------------------------------------------------------------
    # Lógica
    # ------------------------------------------------------------------
    def cargar_productos(self):
        filas = self.consultar(
            "SELECT articulo FROM articulos WHERE LOWER(TRIM(estado)) = 'activo' ORDER BY articulo",
            silencioso=True)
        self.productos = [f[0] for f in filas]
        self.entry_producto["values"] = self.productos

    def filtrar_productos(self, event=None):
        texto = self.entry_producto.get().strip().lower()
        self.entry_producto["values"] = [p for p in self.productos if texto in p.lower()] if texto else self.productos
        self.calcular_monto()

    def calcular_monto(self, event=None):
        producto = self.entry_producto.get().strip()
        cantidad = leer_decimal(self.entry_cantidad.get())
        if not producto or cantidad is None or cantidad <= 0:
            return
        filas = self.consultar("SELECT precio FROM articulos WHERE articulo = ?", (producto,), silencioso=True)
        if filas:
            self.entry_monto.delete(0, "end")
            self.entry_monto.insert(0, f"{filas[0][0] * cantidad:.2f}")

    def leer_formulario(self):
        cliente = self.entry_cliente.get().strip()
        direccion = self.entry_direccion.get().strip()
        producto = self.entry_producto.get().strip()
        cantidad = self.entry_cantidad.get().strip()
        monto = self.entry_monto.get().strip().replace("$", "")

        if not (cliente and direccion and producto and cantidad and monto):
            messagebox.showerror("Error", "Llene todos los campos del pedido.")
            return None
        cantidad = leer_decimal(cantidad)
        if cantidad is None or cantidad <= 0:
            messagebox.showerror("Error", "La cantidad debe ser un número mayor a 0 (se permiten decimales, ej. 1.5).")
            return None
        try:
            monto = float(monto)
            if monto <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "El monto debe ser un número mayor a 0.")
            return None
        return cliente, direccion, producto, cantidad, monto

    def limpiar_formulario(self):
        self.id_seleccionado = None
        for entry in (self.entry_cliente, self.entry_direccion, self.entry_producto,
                      self.entry_cantidad, self.entry_monto):
            entry.delete(0, "end")
        self.tre.selection_remove(self.tre.selection())

    def cargar_pedidos(self):
        for item in self.tre.get_children():
            self.tre.delete(item)

        estado = self.filtro_estado.get()
        sql = "SELECT id, cliente, direccion, producto, cantidad, monto, estado, fecha FROM pedidos_rappi"
        params = ()
        if estado != "Todos":
            sql += " WHERE estado = ?"
            params = (estado,)
        sql += " ORDER BY id DESC"

        for id_, cliente, direccion, producto, cantidad, monto, est, fecha in self.consultar(sql, params):
            self.tre.insert("", "end", iid=str(id_), tags=(est,),
                            values=(id_, cliente, direccion, producto, formato_cantidad(cantidad), f"${monto:,.2f}", est, fecha))

        pend = self.consultar("SELECT COUNT(*), COALESCE(SUM(monto), 0) FROM pedidos_rappi WHERE estado = 'Pendiente'")
        n, total = pend[0] if pend else (0, 0)
        self.label_resumen.config(text=f"Pendientes: {n}   |   Por cobrar: $ {total:,.2f}")

    def al_seleccionar(self, event=None):
        sel = self.tre.selection()
        if not sel:
            return
        fila = self.obtener_pedido(int(sel[0]))
        if not fila:
            return
        self.id_seleccionado = fila[0]
        for entry, valor in ((self.entry_cliente, fila[1]), (self.entry_direccion, fila[2]),
                             (self.entry_producto, fila[3]), (self.entry_cantidad, formato_cantidad(fila[4])),
                             (self.entry_monto, f"{fila[5]:.2f}")):
            entry.delete(0, "end")
            entry.insert(0, valor)

    def pedido_actual(self):
        if self.id_seleccionado is None:
            messagebox.showerror("Error", "Seleccione un pedido de la tabla.")
            return None
        fila = self.obtener_pedido(self.id_seleccionado)
        if not fila:
            messagebox.showerror("Error", "El pedido ya no existe.")
        return fila

    def agregar_pedido(self):
        datos = self.leer_formulario()
        if not datos:
            return
        ahora = datetime.datetime.now()
        ok = self.ejecutar(
            "INSERT INTO pedidos_rappi (cliente, direccion, producto, cantidad, monto, estado, fecha, hora) "
            "VALUES (?, ?, ?, ?, ?, 'Pendiente', ?, ?)",
            datos + (ahora.strftime("%Y-%m-%d"), ahora.strftime("%H:%M:%S")))
        if ok:
            self.limpiar_formulario()
            self.cargar_pedidos()
            messagebox.showinfo("Pedidos", "Pedido registrado correctamente.")

    def modificar_pedido(self):
        fila = self.pedido_actual()
        if not fila:
            return
        if fila[6] != "Pendiente":
            messagebox.showinfo("Pedidos", "Solo se pueden modificar pedidos pendientes.")
            return
        datos = self.leer_formulario()
        if not datos:
            return
        if self.ejecutar("UPDATE pedidos_rappi SET cliente=?, direccion=?, producto=?, cantidad=?, monto=? "
                         "WHERE id=?", datos + (fila[0],)):
            self.limpiar_formulario()
            self.cargar_pedidos()
            messagebox.showinfo("Pedidos", "Pedido modificado correctamente.")

    def marcar_entregado(self):
        fila = self.pedido_actual()
        if not fila:
            return
        id_, cliente, _dir, producto, cantidad, monto, estado = fila
        if estado != "Pendiente":
            messagebox.showinfo("Pedidos", f"El pedido ya está {estado.lower()}.")
            return
        if not messagebox.askyesno("Entrega", f"¿Confirmar entrega del pedido de {cliente} por ${monto:,.2f}?"):
            return
        descontado = False
        try:
            with closing(sqlite3.connect(DB_PATH)) as conn:
                with conn:
                    conn.execute("UPDATE pedidos_rappi SET estado='Entregado', fecha_entrega=? WHERE id=?",
                                 (datetime.date.today().isoformat(), id_))
                    try:
                        cur = conn.execute("UPDATE articulos SET stock = ROUND(stock - ?, 3) "
                                           "WHERE articulo = ? AND stock >= ?", (cantidad, producto, cantidad))
                        descontado = cur.rowcount > 0
                    except sqlite3.OperationalError:
                        pass
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"No se pudo actualizar el pedido: {e}")
            return
        self.limpiar_formulario()
        self.cargar_pedidos()
        if not descontado:
            messagebox.showinfo("Pedidos", "Pedido entregado. No se descontó inventario "
                                "(producto no encontrado o stock insuficiente).")

    def cancelar_pedido(self):
        fila = self.pedido_actual()
        if not fila:
            return
        if fila[6] != "Pendiente":
            messagebox.showinfo("Pedidos", "Solo se pueden cancelar pedidos pendientes.")
            return
        if messagebox.askyesno("Cancelar", f"¿Cancelar el pedido de {fila[1]}?\n"
                               "Quedará registrado como 'Cancelado'."):
            if self.ejecutar("UPDATE pedidos_rappi SET estado='Cancelado' WHERE id=?", (fila[0],)):
                self.limpiar_formulario()
                self.cargar_pedidos()

    def borrar_pedido(self):
        fila = self.pedido_actual()
        if not fila:
            return
        if messagebox.askyesno("Borrar", f"¿Borrar definitivamente el pedido de {fila[1]}?\n"
                               "Esta acción no se puede deshacer."):
            if self.ejecutar("DELETE FROM pedidos_rappi WHERE id=?", (fila[0],)):
                self.limpiar_formulario()
                self.cargar_pedidos()