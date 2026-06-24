import tkinter as tk
from tkinter import ttk, filedialog

def crear_tabla_rutina(parent, columnas, headings, height=5):
    tree = ttk.Treeview(parent, columns=columnas, show="headings", height=height)
    for col, head in zip(columnas, headings):
        tree.heading(col, text=head)
    tree.grid(row=0, column=0, columnspan=len(columnas), sticky="we", pady=2)
    return tree

def crear_boton_emergencia(parent, text, command):
    return tk.Button(parent, text=text, bg="#FF0000", fg="white", font=('Arial', 12, 'bold'), relief=tk.RAISED, borderwidth=3, command=command)

def crear_selector_carpeta(parent, var, command):
    btn = ttk.Button(parent, text="Seleccionar Carpeta", command=command)
    label = ttk.Label(parent, textvariable=var, wraplength=350, justify=tk.LEFT)
    return btn, label 