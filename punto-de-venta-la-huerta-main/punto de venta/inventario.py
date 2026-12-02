import sqlite3
from tkinter import *
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk
import threading
import sys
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
    """Muestra 12.0 como '12' y 12.5 como '12.5'."""
    try:
        return ("%.3f" % float(valor)).rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        return str(valor)


class Inventario(tk.Frame):

    def __init__(self, padre):
        super().__init__(padre)
        self.image_folder = os.path.join(BASE_DIR, "fotos")
        os.makedirs(self.image_folder, exist_ok=True)
        self.image_path = None
        self.row = 0
        self.column = 0

        self.widgets()
        self.articulos_combobox()
        self.cargar_articulos()
        self.timer_articulos = None

    def widgets(self):
        #==============================================================================================
        canvas_articulos = tk.LabelFrame(self, text="Articulos", font="arial 14 bold", bg="#C6D9E3")
        canvas_articulos.place(x=300, y=10, width=780, height=580)

        self.canvas = tk.Canvas(canvas_articulos, bg="#C6D9E3")
        self.scrollbar = tk.Scrollbar(canvas_articulos, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg="#C6D9E3")

        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        #==============================================================================================
        lblframe_buscar = LabelFrame(self, text="Buscar", font="arial 14 bold", bg="#C6D9E3")
        lblframe_buscar.place(x=10, y=10, width=280, height=80)

        self.comboboxbuscar = ttk.Combobox(lblframe_buscar, font="arial 12")
        self.comboboxbuscar.place(x=5, y=5, width=260, height=40)
        self.comboboxbuscar.bind("<KeyRelease>", self.filtrar_articulos)


        self.comboboxbuscar.bind("<<ComboboxSelected>>", self.al_seleccionar)
        #==============================================================================================
        lblframe_seleccion = LabelFrame(self, text="selección", font="arial 14 bold", bg="#C6D9E3")
        lblframe_seleccion.place(x=10, y=95, width=280, height=190)

        self.label1 = tk.Label(lblframe_seleccion, text="Articulo: ", font="arial 12", bg="#C6D9E3", wraplength=300)
        self.label1.place(x=5, y=5)

        self.label2 = tk.Label(lblframe_seleccion, text="Precio: ", font="arial 12", bg="#C6D9E3")
        self.label2.place(x=5, y=40)

        self.label3 = tk.Label(lblframe_seleccion, text="Costo: ", font="arial 12", bg="#C6D9E3")
        self.label3.place(x=5, y=70)

        self.label4 = tk.Label(lblframe_seleccion, text="Stock: ", font="arial 12", bg="#C6D9E3")
        self.label4.place(x=5, y=100)

        self.label5 = tk.Label(lblframe_seleccion, text="Estado: ", font="arial 12", bg="#C6D9E3")
        self.label5.place(x=5, y=130)
        #==============================================================================================
        lblframe_botones = LabelFrame(self, bg="#C6D9E3", text="Opciones", font="arial 14 bold")
        lblframe_botones.place(x=10, y=290, width=280, height=300)

        btn1 = tk.Button(lblframe_botones, text="Agregar", font="arial 14 bold", command=self.agregar_articulo)
        btn1.place(x=20, y=20, width=180, height=40)

        btn2 = tk.Button(lblframe_botones, text="Editar", font="arial 14 bold", command=self.editar_articulo)
        btn2.place(x=20, y=80, width=180, height=40)

    # ------------------------------------------------------------------
    # Búsqueda / selección
    # ------------------------------------------------------------------
    def al_seleccionar(self, event=None):
        nombre = self.comboboxbuscar.get()
        self.cur.execute(
            "SELECT articulo, precio, costo, stock, estado FROM articulos WHERE articulo = ?",
            (nombre,),
        )
        fila = self.cur.fetchone()
        if fila:
            estado = (fila[4] or "").strip().lower()
            if estado == "activo":
                color_estado = "green"
            elif estado == "inactivo":
                color_estado = "red"
            else:
                color_estado = "black"

            self.label1.config(text=f"Articulo: {fila[0]}")
            self.label2.config(text=f"Precio: ${fila[1]:.2f}")
            self.label3.config(text=f"Costo: ${fila[2]:.2f}")
            self.label4.config(text=f"Stock: {fila[3]}")
            self.label5.config(text=f"Estado: {fila[4]}", fg=color_estado)
        else:
            self.label5.config(fg="black")
        self.cargar_articulos(filtro=nombre)

    def al_escribir(self, event=None):
        texto = self.comboboxbuscar.get().strip()
        self.cargar_articulos(filtro=texto if texto else None)

    # ------------------------------------------------------------------
    # Imagen
    # ------------------------------------------------------------------
    def load_image(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp *.gif")]
        )
        if file_path:
            image = Image.open(file_path)
            image = image.resize((200, 200), Image.Resampling.LANCZOS)
            image_name = os.path.basename(file_path)
            image_save_path = os.path.join(self.image_folder, image_name)

            # JPG no admite transparencia
            if image_name.lower().endswith((".jpg", ".jpeg")):
                image = image.convert("RGB")
            image.save(image_save_path)

            self.image_tk = ImageTk.PhotoImage(image)
            self.product_image = self.image_tk
            # Se guarda en la BD solo "fotos/nombre.ext" (relativa al proyecto)
            self.image_path = "fotos/" + image_name

            img_label = tk.Label(self.frameimg, image=self.image_tk)
            img_label.place(x=0, y=0, width=200, height=200)

    def resolver_imagen(self, image_path):
        """Devuelve una ruta existente para la imagen o None."""
        if not image_path:
            return None

        # En la BD hay rutas con "\" (Windows); se normalizan
        ruta = image_path.replace("\\", "/")
        nombre = os.path.basename(ruta)

        candidatos = [
            ruta,
            os.path.join(BASE_DIR, ruta),
            os.path.join(self.image_folder, nombre),
            os.path.join(BASE_DIR, "fotos", "default.png"),
        ]
        for c in candidatos:
            if os.path.exists(c):
                return c
        return None

    # ------------------------------------------------------------------
    # Base de datos
    # ------------------------------------------------------------------
    def articulos_combobox(self):
        if not hasattr(self, "con"):
            self.con = sqlite3.connect(DB_PATH)
            self.cur = self.con.cursor()
        self.cur.execute("SELECT articulo FROM articulos")
        self.articulos = [row[0] for row in self.cur.fetchall()]
        self.comboboxbuscar["values"] = self.articulos

    def agregar_articulo(self):
        self.image_path = None  # evita reutilizar la imagen del artículo anterior

        top = tk.Toplevel(self)
        top.title("Agregar Articulo")
        top.geometry("700x400+200+50")
        top.config(bg="#C6D9E3")
        top.resizable(False, False)

        top.transient(self.master)
        top.grab_set()
        top.focus_set()
        top.lift()

        tk.Label(top, text="Articulo", font="Arial 12 bold", bg="#C6D9E3").place(x=20, y=20, width=80, height=25)
        entry_articulo = ttk.Entry(top, font="arial 12 bold")
        entry_articulo.place(x=120, y=20, width=250, height=30)

        tk.Label(top, text="Precio", font="Arial 12 bold", bg="#C6D9E3").place(x=20, y=60, width=80, height=25)
        entry_precio = ttk.Entry(top, font="arial 12 bold")
        entry_precio.place(x=120, y=60, width=250, height=30)

        tk.Label(top, text="Costo", font="Arial 12 bold", bg="#C6D9E3").place(x=20, y=100, width=80, height=25)
        entry_costo = ttk.Entry(top, font="arial 12 bold")
        entry_costo.place(x=120, y=100, width=250, height=30)

        tk.Label(top, text="Stock", font="Arial 12 bold", bg="#C6D9E3").place(x=20, y=140, width=80, height=25)
        entry_stock = ttk.Entry(top, font="arial 12 bold")
        entry_stock.place(x=120, y=140, width=250, height=30)

        tk.Label(top, text="Estado", font="Arial 12 bold", bg="#C6D9E3").place(x=20, y=180, width=80, height=25)
        entry_estado = ttk.Entry(top, font="arial 12 bold")
        entry_estado.place(x=120, y=180, width=250, height=30)

        self.frameimg = tk.Frame(top, bg="white", highlightbackground="gray", highlightthickness=1)
        self.frameimg.place(x=440, y=30, width=200, height=200)

        btnimage = tk.Button(top, text="cargar imagen", font="arial 12 bold ", command=self.load_image)
        btnimage.place(x=470, y=260, width=150, height=40)

        def guardar():
            articulo = entry_articulo.get()
            precio = entry_precio.get()
            costo = entry_costo.get()
            stock = entry_stock.get()
            estado = entry_estado.get()

            if not articulo or not precio or not costo or not stock or not estado:
                messagebox.showerror("error", "Todos los campos deben ser completados")
                return

            try:
                precio = float(precio)
                costo = float(costo)
            except ValueError:
                messagebox.showerror("error", "precio y costo deben ser numeros validos")
                return

            stock = leer_decimal(stock)
            if stock is None or stock < 0:
                messagebox.showerror("error", "El stock debe ser un numero valido (se permiten decimales, ej. 12.5)")
                return

            image_path = self.image_path if self.image_path else "fotos/default.png"

            try:
                self.cur.execute(
                    "INSERT INTO articulos (articulo, precio, costo, stock, estado, image_path) VALUES (?, ?, ?, ?, ?, ?)",
                    (articulo, precio, costo, stock, estado, image_path),
                )
                self.con.commit()
                messagebox.showinfo("exito", "articulo agregado correctamente")
                top.destroy()
                self.articulos_combobox()   # refresca el buscador
                self.cargar_articulos()     # refresca el contenedor
            except sqlite3.Error as e:
                print("error al cargar el articulo", e)
                messagebox.showerror("error", "error al agregar el articulo")

        tk.Button(top, text="guardar", font="arial 12 bold", command=guardar).place(x=50, y=260, width=150, height=40)
        tk.Button(top, text="cancelar", font="arial 12 bold", command=top.destroy).place(x=260, y=260, width=150, height=40)

    # ------------------------------------------------------------------
    # Mostrar artículos en el contenedor
    # ------------------------------------------------------------------
    def cargar_articulos(self, filtro=None, categoria=None):
        self.after(0, self._cargar_articulos, filtro, categoria)

    def _cargar_articulos(self, filtro=None, categoria=None):
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()

        query = "SELECT articulo, precio, image_path FROM articulos"
        params = []

        if filtro:
            query += " WHERE articulo LIKE ?"
            params.append(f"%{filtro}%")

        self.cur.execute(query, params)
        articulos = self.cur.fetchall()

        self.row = 0
        self.column = 0

        for articulo, precio, image_path in articulos:
            self.mostrar_articulo(articulo, precio, image_path)

    def mostrar_articulo(self, articulo, precio, image_path):
        article_frame = tk.Frame(self.scrollable_frame, bg="white", relief="solid", bd=1)
        article_frame.grid(row=self.row, column=self.column, padx=10, pady=10)

        ruta = self.resolver_imagen(image_path)

        if ruta:
            try:
                image = Image.open(ruta).convert("RGBA")
                image = image.resize((150, 150), Image.Resampling.LANCZOS)
                imagen = ImageTk.PhotoImage(image)
                image_label = tk.Label(article_frame, image=imagen, bg="white")
                image_label.image = imagen  # evita que Python borre la imagen
                image_label.pack(side="top")
            except Exception as e:
                print("Error al abrir imagen:", ruta, e)
        else:
            print("No se encontró la imagen de:", articulo, "->", image_path)

        name_label = tk.Label(article_frame, text=articulo, bg="white", anchor="w",
                              wraplength=150, font="arial 10 bold")
        name_label.pack(side="top", fill="x")

        precio_label = tk.Label(article_frame, text=f"Precio: ${precio:.2f}", bg="white",
                                anchor="w", font="arial 8 bold")
        precio_label.pack(side="top", fill="x")

        self.column += 1
        if self.column > 3:
            self.column = 0
            self.row += 1

    def on_combobox_select(self, event):
        self.actualizar_label()

    def actualizar_label(self, event=None):
        articulo_seleccionado = self.comboboxbuscar.get()

        try:
            self.cur.execute("SELECT articulo, precio, costo, stock, estado FROM articulos WHERE articulo=?", (articulo_seleccionado,))
            resultado = self.cur.fetchone()

            if resultado is not None:
                articulo, precio, costo, stock, estado = resultado

                self.label1.config(text=f"Articulo: {articulo}")
                self.label2.config(text=f"Precio: {precio}")
                self.label3.config(text=f"Costo: {costo}")
                self.label4.config(text=f"Stock: {formato_cantidad(stock)}")

                self.label5.config(text=f"Estado: {estado}")
                if estado.lower() == "activo":
                    self.label5.config(fg= "green")
                elif estado.lower() == "inactivo":
                    self.label5.config(fg= "red")
                else:
                    self.label5.config(fg= "black")

            else:
                self.label1.config(text="Articulo: No encontrado")
                self.label2.config(text="Precio: N/A")
                self.label3.config(text="Costo: N/A")
                self.label4.config(text="Stock: N/A")
                self.label5.config(text="Estado: N/A", fg="black")


        except sqlite3.error as e:
            print("Error al obtener datos del articulo:", e)
            messagebox.showerror("Error", "Error al obtener los datos del articulo")

    def filtrar_articulos(self, event):
        if self.timer_articulos:
            self.timer_articulos.cancel()
        self.timer_articulos = threading.Timer(0.5, self._filter_articulos)
        self.timer_articulos.start()

    def _filter_articulos(self):
        typed = self.comboboxbuscar.get()

        if typed == '':
            data = self.articulos
        else:
            data = [item for item in self.articulos if typed.lower() in item.lower()]

            if data:
                self.comboboxbuscar['values'] = data
                self.comboboxbuscar.event_generate('<Down>')
            else:
                self.comboboxbuscar['values'] = ['No se encontraron resultados']
                self.comboboxbuscar.event_generate('<Down>')

            self.cargar_articulos(filtro=typed)

    def editar_articulo(self):
        selected_item = self.comboboxbuscar.get()

        if not selected_item:
            messagebox.showerror("Error", "Selecciona un articulo para editar")
            return

        self.cur.execute(
            "SELECT articulo, precio, costo, stock, estado, image_path FROM articulos WHERE articulo=?",
            (selected_item,),
        )
        resultado = self.cur.fetchone()

        if not resultado:
            messagebox.showerror("Error", "Articulo no encontrado")
            return

        top = tk.Toplevel(self)
        top.title("Editar Articulo")
        top.geometry("700x400+200+50")
        top.config(bg="#C6D9E3")
        top.resizable(False, False)

        top.transient(self.master)
        top.grab_set()
        top.focus_set()
        top.lift()

        (articulo, precio, costo, stock, estado, image_path) = resultado
        # Conserva la imagen actual a menos que el usuario cargue una nueva
        self.image_path = image_path

        tk.Label(top, text="Articulo: ", font="arial 12 bold", bg="#C6D9E3").place(x=20, y=20, width=80, height=25)
        entry_articulo = ttk.Entry(top, font="arial 12 bold")
        entry_articulo.place(x=120, y=20, width=250, height=30)
        entry_articulo.insert(0, articulo)

        tk.Label(top, text="Precio: ", font="arial 12 bold", bg="#C6D9E3").place(x=20, y=60, width=80, height=25)
        entry_precio = ttk.Entry(top, font="arial 12 bold")
        entry_precio.place(x=120, y=60, width=250, height=30)
        entry_precio.insert(0, precio)

        tk.Label(top, text="Costo: ", font="arial 12 bold", bg="#C6D9E3").place(x=20, y=100, width=80, height=25)
        entry_costo = ttk.Entry(top, font="arial 12 bold")
        entry_costo.place(x=120, y=100, width=250, height=30)
        entry_costo.insert(0, costo)

        tk.Label(top, text="Stock: ", font="arial 12 bold", bg="#C6D9E3").place(x=20, y=140, width=80, height=25)
        entry_stock = ttk.Entry(top, font="arial 12 bold")
        entry_stock.place(x=120, y=140, width=250, height=30)
        entry_stock.insert(0, formato_cantidad(stock))

        tk.Label(top, text="Estado: ", font="arial 12 bold", bg="#C6D9E3").place(x=20, y=180, width=80, height=25)
        entry_estado = ttk.Entry(top, font="arial 12 bold")
        entry_estado.place(x=120, y=180, width=250, height=30)
        entry_estado.insert(0, estado)

        self.frameimg = tk.Frame(top, bg="white", highlightbackground="gray", highlightthickness=1)
        self.frameimg.place(x=440, y=30, width=200, height=200)

        ruta_resuelta = self.resolver_imagen(image_path)
        if ruta_resuelta:
            try:
                image = Image.open(ruta_resuelta)
                image = image.resize((200, 200), Image.Resampling.LANCZOS)
                self.product_image = ImageTk.PhotoImage(image)
                image_label = tk.Label(self.frameimg, image=self.product_image)
                image_label.place(x=0, y=0, width=200, height=200)
            except Exception as e:
                print("Error al cargar imagen en editar:", ruta_resuelta, e)

        btnimage = tk.Button(top, text="Cargar Imagen", font="arial 12 bold", command=self.load_image)
        btnimage.place(x=465, y=250, width=150, height=40)

        def guardar():
            nuevo_articulo = entry_articulo.get().strip()
            precio_str = entry_precio.get().strip()
            costo_str = entry_costo.get().strip()
            stock_str = entry_stock.get().strip()
            estado_str = entry_estado.get().strip()

            if not nuevo_articulo or not precio_str or not costo_str or not stock_str or not estado_str:
                messagebox.showerror("Error", "Todos los campos deben de ser completados !")
                return

            try:
                precio_val = float(precio_str)
                costo_val = float(costo_str)
            except ValueError:
                messagebox.showerror("Error", "Precio y Costo deben de ser numeros validos !")
                return

            stock_val = leer_decimal(stock_str)
            if stock_val is None or stock_val < 0:
                messagebox.showerror("Error", "El Stock debe ser un numero valido (se permiten decimales, ej. 12.5)")
                return

            ruta_guardar = self.image_path if self.image_path else "fotos/default.png"

            try:
                self.cur.execute(
                    """
                    UPDATE articulos
                    SET articulo=?, precio=?, costo=?, stock=?, estado=?, image_path=?
                    WHERE articulo=?
                    """,
                    (nuevo_articulo, precio_val, costo_val, stock_val, estado_str, ruta_guardar, selected_item),
                )
                self.con.commit()

                self.articulos_combobox()
                self.comboboxbuscar.set(nuevo_articulo)
                self.after(0, lambda: self.cargar_articulos(filtro=nuevo_articulo))

                top.destroy()
                messagebox.showinfo("Exito", "Articulo editado exitosamente :)")
            except sqlite3.Error as e:
                print("Error al actualizar articulo:", e)
                messagebox.showerror("Error", f"No se pudo actualizar el articulo: {e}")

        btn_guardar = tk.Button(top, text="Guardar", font="arial 12 bold", command=guardar)
        btn_guardar.place(x=120, y=250, width=150, height=40)

        btn_cancelar = tk.Button(top, text="Cancelar", font="arial 12 bold", command=top.destroy)
        btn_cancelar.place(x=285, y=250, width=150, height=40)