import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox

BANCO = "qualidade.db"

def conectar():
    return sqlite3.connect(BANCO)

def criar_tabela():
    conn = conectar()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS nao_conformidades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            descricao TEXT NOT NULL,
            severidade INTEGER,
            ocorrencia INTEGER,
            deteccao INTEGER,
            rpn INTEGER
        );
    """)
    conn.commit()
    conn.close()

def salvar_nc():
    try:
        descricao = entry_descricao.get()
        severidade = int(entry_severidade.get())
        ocorrencia = int(entry_ocorrencia.get())
        deteccao = int(entry_deteccao.get())

        if not descricao:
            messagebox.showwarning("Aviso", "A descrição não pode estar vazia.")
            return

        if not (1 <= severidade <= 10 and 1 <= ocorrencia <= 10 and 1 <= deteccao <= 10):
            messagebox.showwarning("Aviso", "Os valores devem estar entre 1 e 10.")
            return

        rpn = severidade * ocorrencia * deteccao

        conn = conectar()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO nao_conformidades (descricao, severidade, ocorrencia, deteccao, rpn)
            VALUES (?, ?, ?, ?, ?)
        """, (descricao, severidade, ocorrencia, deteccao, rpn))
        conn.commit()
        conn.close()

        messagebox.showinfo("Sucesso", f"Registro salvo! RPN = {rpn}")
        entry_descricao.delete(0, tk.END)
        entry_severidade.delete(0, tk.END)
        entry_ocorrencia.delete(0, tk.END)
        entry_deteccao.delete(0, tk.END)

        listar()

    except ValueError:
        messagebox.showerror("Erro", "Digite apenas números válidos!")

def listar():
    for row in tabela.get_children():
        tabela.delete(row)

    conn = conectar()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM nao_conformidades ORDER BY rpn DESC")
    dados = cursor.fetchall()
    conn.close()

    for row in dados:
        tabela.insert("", tk.END, values=row)

def mostrar_alertas():
    limite = 120
    alerta_win = tk.Toplevel(root)
    alerta_win.title("Alertas de Criticidade")

    tree = ttk.Treeview(alerta_win, columns=("ID", "Descrição", "S", "O", "D", "RPN"), show="headings")
    tree.pack(fill="both", expand=True)

    for col in ("ID", "Descrição", "S", "O", "D", "RPN"):
        tree.heading(col, text=col)

    conn = conectar()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM nao_conformidades WHERE rpn > ? ORDER BY rpn DESC", (limite,))
    dados = cursor.fetchall()
    conn.close()

    if not dados:
        messagebox.showinfo("Informação", "Nenhuma NC crítica encontrada.")
        return

    for row in dados:
        tree.insert("", tk.END, values=row)

# ---------------------- INTERFACE GRÁFICA ----------------------

criar_tabela()

root = tk.Tk()
root.title("Sistema de Gestão da Qualidade - RPN")
root.geometry("750x500")
root.configure(bg="#e8e8e8")

frame_form = tk.Frame(root, bg="#e8e8e8")
frame_form.pack(pady=10)

tk.Label(frame_form, text="Descrição:", bg="#e8e8e8").grid(row=0, column=0, sticky="w")
entry_descricao = tk.Entry(frame_form, width=50)
entry_descricao.grid(row=0, column=1)

tk.Label(frame_form, text="Severidade (1-10):", bg="#e8e8e8").grid(row=1, column=0, sticky="w")
entry_severidade = tk.Entry(frame_form, width=10)
entry_severidade.grid(row=1, column=1, sticky="w")

tk.Label(frame_form, text="Ocorrência (1-10):", bg="#e8e8e8").grid(row=2, column=0, sticky="w")
entry_ocorrencia = tk.Entry(frame_form, width=10)
entry_ocorrencia.grid(row=2, column=1, sticky="w")

tk.Label(frame_form, text="Detecção (1-10):", bg="#e8e8e8").grid(row=3, column=0, sticky="w")
entry_deteccao = tk.Entry(frame_form, width=10)
entry_deteccao.grid(row=3, column=1, sticky="w")

btn_salvar = tk.Button(root, text="Salvar Registro", bg="#4CAF50", fg="white", command=salvar_nc)
btn_salvar.pack(pady=5)

btn_alertas = tk.Button(root, text="Ver Alertas Críticos (RPN > 120)", bg="#d9534f", fg="white", command=mostrar_alertas)
btn_alertas.pack(pady=5)

tabela = ttk.Treeview(root, columns=("ID", "Descrição", "S", "O", "D", "RPN"), show="headings")
tabela.pack(fill="both", expand=True)

for col in ("ID", "Descrição", "S", "O", "D", "RPN"):
    tabela.heading(col, text=col)

listar()

root.mainloop()