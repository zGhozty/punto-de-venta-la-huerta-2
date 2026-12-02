import tkinter as tk
from tkinter import ttk, messagebox
from contextlib import closing
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

COLOR_FONDO = "#C6D9E3"


class Proveedor(tk.Frame):
    """Módulo de proveedores y su catálogo de artículos (costo / precio de venta)."""

    def __init__(self, padre):
        super().__init__(padre)
        self.id_seleccionado = None
        self.crear_tablas()
        self.widgets()
        self.cargar_proveedores()
        self.cargar_articulos()

    # ------------------------------------------------------------------
    # BACKEND (SQLite)
    # ------------------------------------------------------------------
    def consultar(self, sql, params=()):
        try:
            with closing(sqlite3.connect(DB_PATH)) as conn:
                return conn.execute(sql, params).fetchall()
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Error de base de datos: {e}")
            return []

    def ejecutar(self, sql, params=()):
        """Ejecuta INSERT/UPDATE/DELETE. Devuelve el id insertado (o True) / None si falla."""
        try:
            with closing(sqlite3.connect(DB_PATH)) as conn:
                conn.execute("PRAGMA foreign_keys = ON")
                with conn:
                    cur = conn.execute(sql, params)
                    return cur.lastrowid or True
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "Ese registro ya existe.")
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Error de base de datos: {e}")
        return None

    def crear_tablas(self):
        self.ejecutar("""
            CREATE TABLE IF NOT EXISTS proveedores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL UNIQUE COLLATE NOCASE
            )
        """)
        self.ejecutar("""
            CREATE TABLE IF NOT EXISTS proveedor_articulos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                proveedor_id INTEGER NOT NULL REFERENCES proveedores(id) ON DELETE CASCADE,
                articulo TEXT NOT NULL COLLATE NOCASE,
                costo REAL NOT NULL,
                precio_venta REAL NOT NULL,
                UNIQUE (proveedor_id, articulo)
            )
        """)

    def id_proveedor(self, nombre):
        filas = self.consultar("SELECT id FROM proveedores WHERE nombre = ?", (nombre,))
        return filas[0][0] if filas else None

    # ------------------------------------------------------------------
    # FRONTEND
    # ------------------------------------------------------------------
    def widgets(self):
        self.labelframe = tk.LabelFrame(self, text="Proveedor", font="sans 16 bold", bg=COLOR_FONDO)
        self.labelframe.place(x=20, y=20, width=330, height=570)

        self._etiqueta("Nombre del proveedor:", 10, 5)
        self.entry_proveedor = ttk.Combobox(self.labelframe, font="sans 14 bold")
        self.entry_proveedor.place(x=10, y=32, width=300, height=35)

        tk.Button(self.labelframe, text="Guardar", font="sans 12 bold",
                  command=self.guardar_proveedor).place(x=10, y=76, width=145, height=34)
        tk.Button(self.labelframe, text="Eliminar", font="sans 12 bold",
                  command=self.eliminar_proveedor).place(x=165, y=76, width=145, height=34)

        ttk.Separator(self.labelframe, orient="horizontal").place(x=10, y=122, width=300)

        self._etiqueta("Artículo:", 10, 132)
        self.entry_articulo = ttk.Entry(self.labelframe, font="sans 14 bold")
        self.entry_articulo.place(x=10, y=159, width=300, height=35)

        self._etiqueta("Costo:", 10, 204)
        self.entry_costo = ttk.Entry(self.labelframe, font="sans 14 bold")
        self.entry_costo.place(x=10, y=231, width=300, height=35)

        self._etiqueta("Precio de venta:", 10, 276)
        self.entry_precio = ttk.Entry(self.labelframe, font="sans 14 bold")
        self.entry_precio.place(x=10, y=303, width=300, height=35)

        tk.Button(self.labelframe, text="Agregar artículo", font="sans 14 bold",
                  command=self.agregar_articulo).place(x=10, y=358, width=300, height=40)
        tk.Button(self.labelframe, text="Modificar artículo", font="sans 14 bold",
                  command=self.modificar_articulo).place(x=10, y=408, width=300, height=40)
        tk.Button(self.labelframe, text="Borrar artículo", font="sans 14 bold",
                  command=self.borrar_articulo).place(x=10, y=458, width=300, height=40)

        # Filtro + tabla
        tk.Label(self, text="Ver proveedor:", font="sans 14 bold", bg=COLOR_FONDO).place(x=370, y=24)
        self.filtro = ttk.Combobox(self, state="readonly", font="sans 14 bold")
        self.filtro.place(x=520, y=20, width=300, height=36)
        self.filtro.bind("<<ComboboxSelected>>", lambda e: self.cargar_articulos())

        treFrame = tk.Frame(self, bg="white")
        treFrame.place(x=370, y=70, width=710, height=475)

        scrol_y = ttk.Scrollbar(treFrame)
        scrol_y.pack(side=tk.RIGHT, fill=tk.Y)
        scrol_x = ttk.Scrollbar(treFrame, orient=tk.HORIZONTAL)
        scrol_x.pack(side=tk.BOTTOM, fill=tk.X)

        columnas = ("ID", "Proveedor", "Artículo", "Costo", "Precio venta", "Margen")
        self.tre = ttk.Treeview(treFrame, yscrollcommand=scrol_y.set, xscrollcommand=scrol_x.set,
                                columns=columnas, show="headings", selectmode="browse")
        self.tre.pack(expand=True, fill=tk.BOTH)
        scrol_y.config(command=self.tre.yview)
        scrol_x.config(command=self.tre.xview)

        anchos = {"ID": 50, "Proveedor": 170, "Artículo": 200, "Costo": 90, "Precio venta": 100, "Margen": 80}
        for col in columnas:
            self.tre.heading(col, text=col)
            self.tre.column(col, width=anchos[col], anchor="center")
        self.tre.bind("<<TreeviewSelect>>", self.al_seleccionar)

        self.label_resumen = tk.Label(self, text="", font="sans 14 bold", bg=COLOR_FONDO)
        self.label_resumen.place(x=370, y=555)

    def _etiqueta(self, texto, x, y):
        tk.Label(self.labelframe, text=texto, font="sans 14 bold", bg=COLOR_FONDO).place(x=x, y=y)

    # ------------------------------------------------------------------
    # Lógica de proveedores
    # ------------------------------------------------------------------
    def cargar_proveedores(self):
        nombres = [f[0] for f in self.consultar("SELECT nombre FROM proveedores ORDER BY nombre")]
        self.entry_proveedor["values"] = nombres
        self.filtro["values"] = ["Todos"] + nombres
        if not self.filtro.get() or self.filtro.get() not in self.filtro["values"]:
            self.filtro.set("Todos")

    def guardar_proveedor(self):
        nombre = self.entry_proveedor.get().strip()
        if not nombre:
            messagebox.showerror("Error", "Escriba el nombre del proveedor.")
            return
        if self.id_proveedor(nombre):
            messagebox.showinfo("Proveedor", "Ese proveedor ya está registrado.")
            return
        if self.ejecutar("INSERT INTO proveedores (nombre) VALUES (?)", (nombre,)):
            self.cargar_proveedores()
            messagebox.showinfo("Proveedor", f"Proveedor '{nombre}' guardado.")

    def eliminar_proveedor(self):
        nombre = self.entry_proveedor.get().strip()
        id_prov = self.id_proveedor(nombre) if nombre else None
        if not id_prov:
            messagebox.showerror("Error", "Seleccione un proveedor existente.")
            return
        n = self.consultar("SELECT COUNT(*) FROM proveedor_articulos WHERE proveedor_id = ?", (id_prov,))[0][0]
        if messagebox.askyesno("Eliminar", f"¿Eliminar al proveedor '{nombre}' y sus {n} artículo(s)?\n"
                               "Esta acción no se puede deshacer."):
            if self.ejecutar("DELETE FROM proveedores WHERE id = ?", (id_prov,)):
                self.limpiar_formulario()
                self.cargar_proveedores()
                self.cargar_articulos()

    # ------------------------------------------------------------------
    # Lógica de artículos
    # ------------------------------------------------------------------
    def leer_formulario(self):
        proveedor = self.entry_proveedor.get().strip()
        articulo = self.entry_articulo.get().strip()
        costo = self.entry_costo.get().strip().replace("$", "")
        precio = self.entry_precio.get().strip().replace("$", "")

        if not (proveedor and articulo and costo and precio):
            messagebox.showerror("Error", "Llene proveedor, artículo, costo y precio de venta.")
            return None
        try:
            costo, precio = float(costo), float(precio)
            if costo < 0 or precio < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Costo y precio de venta deben ser números mayores o iguales a 0.")
            return None
        if precio < costo and not messagebox.askyesno(
                "Aviso", "El precio de venta es menor al costo (pérdida por pieza).\n¿Continuar?"):
            return None
        return proveedor, articulo, costo, precio

    def obtener_o_crear_proveedor(self, nombre):
        id_prov = self.id_proveedor(nombre)
        if id_prov:
            return id_prov
        nuevo = self.ejecutar("INSERT INTO proveedores (nombre) VALUES (?)", (nombre,))
        if nuevo:
            self.cargar_proveedores()
        return nuevo if nuevo else None

    def agregar_articulo(self):
        datos = self.leer_formulario()
        if not datos:
            return
        proveedor, articulo, costo, precio = datos
        id_prov = self.obtener_o_crear_proveedor(proveedor)
        if not id_prov:
            return
        if self.ejecutar("INSERT INTO proveedor_articulos (proveedor_id, articulo, costo, precio_venta) "
                         "VALUES (?, ?, ?, ?)", (id_prov, articulo, costo, precio)):
            self.limpiar_formulario(conservar_proveedor=True)
            self.cargar_articulos()

    def modificar_articulo(self):
        if self.id_seleccionado is None:
            messagebox.showerror("Error", "Seleccione un artículo de la tabla.")
            return
        datos = self.leer_formulario()
        if not datos:
            return
        proveedor, articulo, costo, precio = datos
        id_prov = self.obtener_o_crear_proveedor(proveedor)
        if not id_prov:
            return
        if self.ejecutar("UPDATE proveedor_articulos SET proveedor_id=?, articulo=?, costo=?, precio_venta=? "
                         "WHERE id=?", (id_prov, articulo, costo, precio, self.id_seleccionado)):
            self.limpiar_formulario(conservar_proveedor=True)
            self.cargar_articulos()
            messagebox.showinfo("Proveedor", "Artículo modificado correctamente.")

    def borrar_articulo(self):
        if self.id_seleccionado is None:
            messagebox.showerror("Error", "Seleccione un artículo de la tabla.")
            return
        if messagebox.askyesno("Borrar", "¿Borrar el artículo seleccionado?"):
            if self.ejecutar("DELETE FROM proveedor_articulos WHERE id = ?", (self.id_seleccionado,)):
                self.limpiar_formulario(conservar_proveedor=True)
                self.cargar_articulos()

    def limpiar_formulario(self, conservar_proveedor=False):
        self.id_seleccionado = None
        widgets = [self.entry_articulo, self.entry_costo, self.entry_precio]
        if not conservar_proveedor:
            widgets.append(self.entry_proveedor)
        for w in widgets:
            w.delete(0, "end")
        self.tre.selection_remove(self.tre.selection())

    def cargar_articulos(self):
        for item in self.tre.get_children():
            self.tre.delete(item)

        sql = ("SELECT a.id, p.nombre, a.articulo, a.costo, a.precio_venta "
               "FROM proveedor_articulos a JOIN proveedores p ON p.id = a.proveedor_id")
        params = ()
        filtro = self.filtro.get()
        if filtro and filtro != "Todos":
            sql += " WHERE p.nombre = ?"
            params = (filtro,)
        sql += " ORDER BY p.nombre, a.articulo"

        filas = self.consultar(sql, params)
        for id_, prov, art, costo, precio in filas:
            margen = f"{(precio - costo) / costo * 100:.1f}%" if costo > 0 else "—"
            self.tre.insert("", "end", iid=str(id_),
                            values=(id_, prov, art, f"${costo:,.2f}", f"${precio:,.2f}", margen))

        n_prov = self.consultar("SELECT COUNT(*) FROM proveedores")[0][0]
        self.label_resumen.config(text=f"Artículos mostrados: {len(filas)}   |   Proveedores: {n_prov}")

    def al_seleccionar(self, event=None):
        sel = self.tre.selection()
        if not sel:
            return
        filas = self.consultar(
            "SELECT p.nombre, a.articulo, a.costo, a.precio_venta FROM proveedor_articulos a "
            "JOIN proveedores p ON p.id = a.proveedor_id WHERE a.id = ?", (int(sel[0]),))
        if not filas:
            return
        self.id_seleccionado = int(sel[0])
        prov, art, costo, precio = filas[0]
        for entry, valor in ((self.entry_proveedor, prov), (self.entry_articulo, art),
                             (self.entry_costo, f"{costo:.2f}"), (self.entry_precio, f"{precio:.2f}")):
            entry.delete(0, "end")
            entry.insert(0, valor)