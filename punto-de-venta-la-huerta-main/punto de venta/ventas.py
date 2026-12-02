from tkinter import *
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.pdfgen import canvas
import datetime
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")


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


class Ventas(tk.Frame):
    def __init__(self, padre):
        super().__init__(padre)
        self.numero_factura = 1
        self.widgets()
        self.cargar_productos()
        self.cargar_clientes()
        self.obtener_numero_factura()

    def widgets(self):
        labelframe = tk.LabelFrame(self, font="sans 12 bold", bg="#C6D9E3")
        labelframe.place(x=25, y=30, width=1045, height=180)

        label_cliente = tk.Label(labelframe, text="Cliente: ", font="sans 14 bold", bg="#C6D9E3")
        label_cliente.place(x=10, y=11)
        self.entry_cliente = ttk.Combobox(labelframe, font="sans 14 bold")
        self.entry_cliente.place(x=120, y=8, width=260, height=40)

        label_producto = tk.Label(labelframe, text="Producto: ", font="sans 14 bold", bg="#C6D9E3")
        label_producto.place(x=10, y=70)
        self.entry_producto = ttk.Combobox(labelframe, font="sans 14 bold")
        self.entry_producto.place(x=120, y=60, width=260, height=40)
        self.entry_producto.bind("<<ComboboxSelected>>", self.actualizar_stock)
        self.entry_producto.bind("<KeyRelease>", self.filtrar_productos)

        label_cantidad = tk.Label(labelframe, text="Cantidad: ", font="sans 14 bold", bg="#C6D9E3")
        label_cantidad.place(x=500, y=11)
        self.entry_cantidad = ttk.Entry(labelframe, font="sans 14 bold")
        self.entry_cantidad.place(x=610, y=8, width=100, height=40)

        self.label_stock = tk.Label(labelframe, text="Stock: ", font="sans 14 bold", bg="#C6D9E3")
        self.label_stock.place(x=500, y=70)

        self.label_factura = tk.Label(labelframe, text="Número de factura: ", font="sans 14 bold", bg="#C6D9E3")
        self.label_factura.place(x=750, y=11)

        boton_agregar = tk.Button(labelframe, text="Agregar Artículo", font="sans 14 bold", command=self.agregar_articulo)
        boton_agregar.place(x=90, y=120, width=200, height=40)

        boton_eliminar = tk.Button(labelframe, text="Eliminar Artículo", font="sans 14 bold", command=self.eliminar_articulo)
        boton_eliminar.place(x=310, y=120, width=200, height=40)

        boton_editar = tk.Button(labelframe, text="Editar Artículo", font="sans 14 bold", command=self.editar_articulo)
        boton_editar.place(x=530, y=120, width=200, height=40)

        boton_limpiar = tk.Button(labelframe, text="Limpiar Lista", font="sans 14 bold", command=self.limpiar_lista)
        boton_limpiar.place(x=750, y=120, width=200, height=40)

        treFrame = tk.Frame(self, bg="white")
        treFrame.place(x=70, y=220, width=980, height=300)

        scrol_y = tk.Scrollbar(treFrame)
        scrol_y.pack(side=RIGHT, fill=Y)

        scrol_x = tk.Scrollbar(treFrame, orient=HORIZONTAL)
        scrol_x.pack(side=BOTTOM, fill=X)

        self.tre = ttk.Treeview(treFrame, yscrollcommand=scrol_y.set, xscrollcommand=scrol_x.set, height=40, columns=("Factura", "Cliente", "Producto", "Precio", "Cantidad", "Total"), show="headings")
        self.tre.pack(expand=True, fill=BOTH)

        scrol_y.config(command=self.tre.yview)
        scrol_x.config(command=self.tre.xview)

        self.tre.heading("Factura", text="Factura")
        self.tre.heading("Cliente", text="Cliente")
        self.tre.heading("Producto", text="Producto")
        self.tre.heading("Precio", text="Precio")
        self.tre.heading("Cantidad", text="Cantidad")
        self.tre.heading("Total", text="Total")

        self.tre.column("Factura", width=70, anchor="center")
        self.tre.column("Cliente", width=250, anchor="center")
        self.tre.column("Producto", width=250, anchor="center")
        self.tre.column("Precio", width=120, anchor="center")
        self.tre.column("Cantidad", width=120, anchor="center")
        self.tre.column("Total", width=150, anchor="center")

        self.label_precio_total = tk.Label(self, text="Precio a pagar: $ 0", font="sans 18 bold", bg="#C6D9E3")
        self.label_precio_total.place(x=680, y=550)

        boton_pagar = tk.Button(self, text="Pagar", font="sans 14 bold", command=self.realizar_pago)
        boton_pagar.place(x=70, y=550, width=180, height=40)

        boton_ver_ventas = tk.Button(self, text="Ver Ventas Realizadas", font="sans 14 bold", command=self.ver_ventas_realizadas)
        boton_ver_ventas.place(x=290, y=550, width=280, height=40)

    def cargar_productos(self):
        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT articulo FROM articulos WHERE LOWER(TRIM(estado)) = 'activo'")
                self.productos = [row[0] for row in cursor.fetchall()]
                self.entry_producto["values"] = self.productos
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Error al cargar productos: {e}")

    def filtrar_productos(self, event=None):
        texto = self.entry_producto.get().strip().lower()
        if not texto:
            self.entry_producto["values"] = self.productos
        else:
            self.entry_producto["values"] = [p for p in self.productos if texto in p.lower()]

    def cargar_clientes(self):
        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT nombre FROM clientes")
                self.entry_cliente["values"] = [row[0] for row in cursor.fetchall()]
        except sqlite3.Error:
            self.entry_cliente["values"] = []

    def actualizar_stock(self, event=None):
        producto = self.entry_producto.get().strip()
        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT stock FROM articulos WHERE articulo = ?", (producto,))
                resultado = cursor.fetchone()
                if resultado:
                    self.label_stock.config(text=f"Stock: {formato_cantidad(resultado[0])}")
                else:
                    self.label_stock.config(text="Stock: 0")
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Error al consultar stock: {e}")

    def obtener_numero_factura(self):
        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS ventas (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        factura INTEGER,
                        cliente TEXT,
                        articulo TEXT,
                        precio REAL,
                        cantidad REAL,
                        total REAL,
                        fecha TEXT,
                        hora TEXT
                    )
                """)
                conn.commit()
                cursor.execute("SELECT MAX(factura) FROM ventas")
                max_factura = cursor.fetchone()
                self.numero_factura = 1 if (not max_factura or max_factura[0] is None) else max_factura[0] + 1
                self.label_factura.config(text=f"Número de factura: {self.numero_factura}")
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Error al obtener factura: {e}")

    def agregar_articulo(self):
        cliente = self.entry_cliente.get().strip() or "Consumidor Final"
        producto = self.entry_producto.get().strip()
        cantidad_str = self.entry_cantidad.get().strip()

        if not producto or not cantidad_str:
            messagebox.showerror("Error", "Seleccione un producto e ingrese la cantidad.")
            return

        cantidad = leer_decimal(cantidad_str)
        if cantidad is None or cantidad <= 0:
            messagebox.showerror("Error", "La cantidad debe ser un número mayor a 0 (se permiten decimales, ej. 1.5).")
            return

        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT precio, stock FROM articulos WHERE articulo = ? AND LOWER(TRIM(estado)) = 'activo'",
                    (producto,)
                )
                fila = cursor.fetchone()
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Error al consultar el producto: {e}")
            return

        if not fila:
            messagebox.showerror("Error", "El producto no existe o está inactivo.")
            return

        precio = float(fila[0])
        stock_disponible = float(fila[1])

        cantidad_en_lista = 0
        for item in self.tre.get_children():
            valores = self.tre.item(item, "values")
            if valores[2] == producto:
                cantidad_en_lista += float(valores[4])

        if round(cantidad + cantidad_en_lista, 3) > round(stock_disponible, 3):
            messagebox.showerror("Stock insuficiente", f"Solo hay {formato_cantidad(stock_disponible)} unidades disponibles.")
            return

        total = precio * cantidad
        self.tre.insert(
            "",
            "end",
            values=(self.numero_factura, cliente, producto, f"{precio:.2f}", formato_cantidad(cantidad), f"{total:.2f}")
        )

        self.entry_producto.set("")
        self.entry_cantidad.delete(0, "end")
        self.label_stock.config(text="Stock: ")
        self.actualizar_precio_total()

    def actualizar_precio_total(self):
        total_general = 0.0
        for item in self.tre.get_children():
            valores = self.tre.item(item, "values")
            total_general += float(valores[5])
        self.label_precio_total.config(text=f"Precio a pagar: $ {total_general:.2f}")

    def eliminar_articulo(self):
        seleccion = self.tre.selection()
        if not seleccion:
            messagebox.showwarning("Atención", "Seleccione un artículo de la lista para eliminar.")
            return

        for item in seleccion:
            self.tre.delete(item)
        self.actualizar_precio_total()

    def editar_articulo(self):
        seleccion = self.tre.selection()
        if not seleccion:
            messagebox.showwarning("Atención", "Seleccione un artículo de la lista para editar.")
            return

        item = seleccion[0]
        factura, cliente, producto, precio_str, cantidad_str, total_str = self.tre.item(item, "values")
        precio = float(precio_str)

        texto_cantidad = simpledialog.askstring(
            "Editar Cantidad",
            f"Ingrese la nueva cantidad para '{producto}' (puede llevar decimales):"
        )
        if texto_cantidad is None:
            return
        nueva_cantidad = leer_decimal(texto_cantidad)
        if nueva_cantidad is None or nueva_cantidad <= 0:
            messagebox.showerror("Error", "La cantidad debe ser un número mayor a 0 (se permiten decimales, ej. 1.5).")
            return

        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT stock FROM articulos WHERE articulo = ?", (producto,))
                fila = cursor.fetchone()
                if fila:
                    stock_disponible = float(fila[0])
                    if nueva_cantidad > round(stock_disponible, 3):
                        messagebox.showerror("Stock insuficiente", f"Solo hay {formato_cantidad(stock_disponible)} unidades disponibles.")
                        return
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"Error al validar stock: {e}")
            return

        nuevo_total = precio * nueva_cantidad
        self.tre.item(item, values=(factura, cliente, producto, f"{precio:.2f}", formato_cantidad(nueva_cantidad), f"{nuevo_total:.2f}"))
        self.actualizar_precio_total()

    def limpiar_lista(self):
        for item in self.tre.get_children():
            self.tre.delete(item)
        self.actualizar_precio_total()

    def realizar_pago(self):
        items = self.tre.get_children()
        if not items:
            messagebox.showwarning("Atención", "No hay artículos en la lista para cobrar.")
            return

        total_pagar = 0.0
        for item in items:
            factura, cliente, producto, precio, cantidad, total = self.tre.item(item, "values")
            total_pagar += float(total)

        pago_cliente = simpledialog.askfloat(
            "Realizar Pago",
            f"Total a pagar: $ {total_pagar:.2f}\n\nIngrese el monto con el que paga el cliente:",
            minvalue=0.01
        )
        if pago_cliente is None:
            return

        if pago_cliente < total_pagar:
            messagebox.showerror("Pago insuficiente", f"El monto ingresado ($ {pago_cliente:.2f}) es menor al total a pagar ($ {total_pagar:.2f}).")
            return

        cambio = pago_cliente - total_pagar
        fecha_actual = datetime.datetime.now().strftime("%Y-%m-%d")
        hora_actual = datetime.datetime.now().strftime("%H:%M:%S")

        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()
                for item in items:
                    factura, cliente, producto, precio, cantidad, total = self.tre.item(item, "values")

                    cursor.execute("""
                        INSERT INTO ventas (factura, cliente, articulo, precio, cantidad, total, fecha, hora)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (int(factura), cliente, producto, float(precio), float(cantidad), float(total), fecha_actual, hora_actual))

                    cursor.execute("""
                        UPDATE articulos SET stock = ROUND(stock - ?, 3) WHERE articulo = ?
                    """, (float(cantidad), producto))

                conn.commit()

            lista_para_pdf = [self.tre.item(item, "values") for item in items]
            cliente_actual = self.entry_cliente.get().strip() or "Consumidor Final"
            self.generar_factura_pdf(lista_para_pdf, total_pagar, cliente_actual)

            messagebox.showinfo(
                "Venta Exitosa",
                f"Venta registrada correctamente.\n\nTotal: $ {total_pagar:.2f}\nPagó con: $ {pago_cliente:.2f}\nCambio: $ {cambio:.2f}"
            )

            self.limpiar_lista()
            self.entry_cliente.set("")
            self.obtener_numero_factura()
            self.cargar_productos()

        except Exception as e:
            messagebox.showerror("Error en base de datos", f"No se pudo registrar la venta: {e}")

    def ver_ventas_realizadas(self):
        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT factura, cliente, articulo, precio, cantidad, total, fecha, hora
                    FROM ventas
                    ORDER BY id DESC
                """)
                ventas = cursor.fetchall()
        except sqlite3.Error as e:
            messagebox.showerror("Error", f"No se pudieron cargar las ventas: {e}")
            return

        top = tk.Toplevel(self)
        top.title("Ventas Realizadas")
        top.geometry("1100x650+120+20")
        top.config(bg="#C6D9E3")
        top.resizable(False, False)

        top.transient(self.master)
        top.grab_set()
        top.focus_set()

        def filtrar_ventas():
            factura_a_buscar = entry_factura.get().strip()
            cliente_a_buscar = entry_cliente.get().strip().lower()

            for item in tre_ventas.get_children():
                tre_ventas.delete(item)

            ventas_filtradas = [
                venta for venta in ventas
                if (str(venta[0]) == factura_a_buscar or not factura_a_buscar)
                and (cliente_a_buscar in str(venta[1]).lower() or not cliente_a_buscar)
            ]

            for venta in ventas_filtradas:
                factura, cliente, articulo, precio, cantidad, total, fecha, hora = venta
                tre_ventas.insert(
                    "",
                    "end",
                    values=(factura, cliente, articulo, f"{precio:.2f}", formato_cantidad(cantidad), f"{total:.2f}", fecha, hora)
                )

        lbl_titulo = tk.Label(top, text="Ventas Realizadas", font="sans 26 bold", bg="#C6D9E3")
        lbl_titulo.place(x=380, y=20)

        filtro_frame = tk.Frame(top, bg="#C6D9E3")
        filtro_frame.place(x=20, y=70, width=1060, height=60)

        lbl_factura = tk.Label(filtro_frame, text="Número de factura:", font="sans 14 bold", bg="#C6D9E3")
        lbl_factura.place(x=10, y=15)
        entry_factura = ttk.Entry(filtro_frame, font="sans 14 bold")
        entry_factura.place(x=200, y=10, width=180, height=40)

        lbl_cliente = tk.Label(filtro_frame, text="Cliente:", font="sans 14 bold", bg="#C6D9E3")
        lbl_cliente.place(x=410, y=15)
        entry_cliente = ttk.Entry(filtro_frame, font="sans 14 bold")
        entry_cliente.place(x=500, y=10, width=250, height=40)

        btn_filtrar = tk.Button(filtro_frame, text="Filtrar", font="sans 14 bold", command=filtrar_ventas)
        btn_filtrar.place(x=800, y=10, width=200, height=40)

        frame = tk.Frame(top, bg="white")
        frame.place(x=20, y=140, width=1060, height=480)

        scrol_y = ttk.Scrollbar(frame)
        scrol_y.pack(side=RIGHT, fill=Y)

        scrol_x = ttk.Scrollbar(frame, orient=HORIZONTAL)
        scrol_x.pack(side=BOTTOM, fill=X)

        tre_ventas = ttk.Treeview(
            frame,
            yscrollcommand=scrol_y.set,
            xscrollcommand=scrol_x.set,
            columns=("Factura", "Cliente", "Producto", "Precio", "Cantidad", "Total", "Fecha", "Hora"),
            show="headings"
        )
        tre_ventas.pack(expand=True, fill=BOTH)

        scrol_y.config(command=tre_ventas.yview)
        scrol_x.config(command=tre_ventas.xview)

        columnas = [
            ("Factura", 80),
            ("Cliente", 200),
            ("Producto", 200),
            ("Precio", 100),
            ("Cantidad", 90),
            ("Total", 110),
            ("Fecha", 110),
            ("Hora", 100)
        ]
        for col, ancho in columnas:
            tre_ventas.heading(col, text=col)
            tre_ventas.column(col, width=ancho, anchor="center")

        for row in ventas:
            factura, cliente, articulo, precio, cantidad, total, fecha, hora = row
            tre_ventas.insert(
                "",
                "end",
                values=(factura, cliente, articulo, f"{precio:.2f}", formato_cantidad(cantidad), f"{total:.2f}", fecha, hora)
            )

    def generar_factura_pdf(self, items_vendidos, total_venta, cliente):
        try:
            carpeta_facturas = os.path.join(BASE_DIR, "facturas")
            os.makedirs(carpeta_facturas, exist_ok=True)
            factura_path = os.path.join(carpeta_facturas, f"Factura_{self.numero_factura}.pdf")

            c = canvas.Canvas(factura_path, pagesize=letter)

            empresa_nombre = "Mini Market La Huerta V1.0"
            empresa_direccion = "Dirección del local"
            empresa_telefono = "+52 81 0000 0000"
            empresa_email = "info@lahuerta.com"
            empresa_website = "://lahuerta.com"

            c.setFont("Helvetica-Bold", 18)
            c.setFillColor(colors.darkblue)
            c.drawCentredString(300, 750, "FACTURA DE VENTA")

            c.setFillColor(colors.black)
            c.setFont("Helvetica-Bold", 12)
            c.drawString(50, 710, empresa_nombre)

            c.setFont("Helvetica", 12)
            c.drawString(50, 690, f"Dirección: {empresa_direccion}")
            c.drawString(50, 670, f"Teléfono: {empresa_telefono}")
            c.drawString(50, 650, f"Email: {empresa_email}")
            c.drawString(50, 630, f"Website: {empresa_website}")

            c.setLineWidth(0.5)
            c.setStrokeColor(colors.grey)
            c.line(50, 620, 550, 620)

            c.setFont("Helvetica", 12)
            c.drawString(50, 600, f"Número de factura: {self.numero_factura}")
            fecha_hora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            c.drawString(50, 580, f"Fecha: {fecha_hora}")

            c.line(50, 560, 550, 560)

            c.drawString(50, 540, f"Cliente: {cliente}")
            c.drawString(50, 520, "Descripción de productos:")

            y_offset = 500
            c.setFont("Helvetica-Bold", 12)
            c.drawString(70, y_offset, "Producto")
            c.drawString(270, y_offset, "Cantidad")
            c.drawString(370, y_offset, "Precio")
            c.drawString(470, y_offset, "Total")

            c.line(50, y_offset - 10, 550, y_offset - 10)
            y_offset -= 30

            c.setFont("Helvetica", 12)
            for item in items_vendidos:
                factura, cli, producto, precio, cantidad, total = item
                c.drawString(70, y_offset, str(producto))
                c.drawString(270, y_offset, str(cantidad))
                c.drawString(370, y_offset, f"${float(precio):.2f}")
                c.drawString(470, y_offset, f"${float(total):.2f}")
                y_offset -= 20

            c.line(50, y_offset, 550, y_offset)
            y_offset -= 25

            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(colors.darkblue)
            c.drawString(50, y_offset, f"Total a pagar: $ {total_venta:.2f}")

            c.setFillColor(colors.black)
            c.setFont("Helvetica", 16)
            y_offset -= 50
            c.drawString(150, y_offset, "¡Gracias por tu compra, vuelve pronto!")

            y_offset -= 50
            c.setFont("Helvetica", 10)
            c.drawString(50, y_offset, "Términos y condiciones:")
            c.drawString(50, y_offset - 40, "1. Conserve esta factura como comprobante de su compra.")
            c.drawString(50, y_offset - 60, "2. Para más información visite nuestro sitio web o contacte a servicio al cliente.")

            c.save()
            messagebox.showinfo("Factura Generada", f"Se ha generado la factura en:\n{factura_path}")

            if os.name == "nt":
                os.startfile(factura_path)

        except Exception as e:
            messagebox.showerror("Error", f"No se pudo generar la factura: {e}")