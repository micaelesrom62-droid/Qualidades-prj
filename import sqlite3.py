# -*- coding: utf-8 -*-
import sqlite3, tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from datetime import datetime
# ReportLab: Tenta importar e define flag de instalação
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from reportlab.lib import colors
    from reportlab.lib.units import inch
    REPORTLAB_INSTALADO = True
except ImportError:
    REPORTLAB_INSTALADO = False

# --- Constantes e Conexão ---
BANCO = "qualidade.db"
LIMITE_RPN_CRITICO = 120
DOWNLOADS_DIR = Path.home() / "Downloads"

def conectar(): return sqlite3.connect(BANCO)

def criar_tabela():
    with conectar() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS nao_conformidades (
                             id INTEGER PRIMARY KEY AUTOINCREMENT, descricao TEXT NOT NULL,
                             severidade INTEGER, ocorrencia INTEGER, deteccao INTEGER, rpn INTEGER, 
                             pdca_plan TEXT, pdca_do TEXT, pdca_check TEXT, pdca_act TEXT,
                             efetividade_calc TEXT)""")
        cursor = conn.cursor()
        for col in ["media_antes_calc", "media_depois_calc", "dummy1", "dummy2"]:
            try: cursor.execute(f"ALTER TABLE nao_conformidades ADD COLUMN {col} TEXT")
            except sqlite3.OperationalError as e: 
                if "duplicate column name" not in str(e): raise e
        conn.commit()

# --- Funções de Animação Simplificadas ---
def fade_in(win):
    def anim(a):
        if a < 1.0: win.attributes('-alpha', min(1, a + 0.05)); win.after(10, lambda: anim(a + 0.05))
        else: win.attributes('-alpha', 1.0)
    win.attributes('-alpha', 0.0); anim(0.0)

# -------------------------------------------------------------------------------------------------------
# --- CLASSE PRINCIPAL DA APLICAÇÃO (SGQApp) ---
# -------------------------------------------------------------------------------------------------------

class SGQApp:
    def __init__(self, root):
        criar_tabela()
        self.root = root
        self.root.title("QUALY MASTER")
        self.root.geometry("1000x700")
        self.setup_ui()
        self.listar()

    def setup_ui(self):
        tabControl = ttk.Notebook(self.root)
        tab1, tab2, tab3 = ttk.Frame(tabControl), ttk.Frame(tabControl), ttk.Frame(tabControl)
        for t,l in zip([tab1, tab2, tab3], ["Cadastro FMEA","Alertas","Relatórios"]): tabControl.add(t,text=l)
        tabControl.pack(expand=1, fill="both")
        self.setup_fmea_tab(tab1)
        self.setup_alertas_tab(tab2)
        tk.Label(tab3,text="O Relatório Consolidado (PDCA + Efetividade, em PDF) é gerado exclusivamente no módulo de Cálculo de Efetividade (Botão '📊 Calcular Efetividade').").pack(pady=20)
        self.setup_context_menu()

    def setup_fmea_tab(self, tab):
        frame = tk.Frame(tab); frame.pack(pady=10)
        labels = ["Descrição:", "Severidade (1-10):", "Ocorrência (1-10):", "Detecção (1-10):"]
        self.entries = []
        for i, lbl in enumerate(labels):
            tk.Label(frame, text=lbl).grid(row=i, column=0, sticky="e", padx=5, pady=2)
            e = tk.Entry(frame, width=50 if i==0 else 10)
            e.grid(row=i, column=1, columnspan=2 if i==0 else 1)
            self.entries.append(e)
        self.entry_descricao, self.entry_severidade, self.entry_ocorrencia, self.entry_deteccao = self.entries
        
        frame_btn = tk.Frame(tab); frame_btn.pack(pady=5)
        for t,c,f in [("Salvar","#4CAF50",self.salvar_nc),("Apagar","#ffc107",self.apagar_nc),("Ver Alertas","#d9534f",self.mostrar_alertas)]:
            tk.Button(frame_btn, text=t, bg=c, fg="white" if c!="#ffc107" else "black", command=f).pack(side=tk.LEFT,padx=5)
        
        self.tabela = ttk.Treeview(tab, columns=("ID","Descrição","S","O","D","RPN"), show="headings")
        self.tabela.pack(fill="both", expand=True, padx=10, pady=10)
        for c in ("ID","Descrição","S","O","D","RPN"): 
            self.tabela.heading(c, text=c)
            self.tabela.column(c, anchor="center", width=70 if c in ("S","O","D","RPN") else 300)
        self.tabela.tag_configure("critico", background="#ffcccc")

    def setup_alertas_tab(self, tab):
        self.tree_alerta = ttk.Treeview(tab, columns=("ID","Descrição","S","O","D","RPN"), show="headings")
        self.tree_alerta.pack(fill="both", expand=True, padx=10, pady=10)
        for c in ("ID","Descrição","S","O","D","RPN"): 
            self.tree_alerta.heading(c, text=c)
            self.tree_alerta.column(c, anchor="center", width=100 if c!="Descrição" else 400)

    def setup_context_menu(self):
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Criar/Visualizar PDCA", command=self.abrir_pdca)
        menu.add_command(label="📊 Calcular Efetividade", command=self.abrir_efetividade) 
        self.tabela.bind("<Button-3>", lambda e: (self.tabela.selection_set(self.tabela.identify_row(e.y)), menu.post(e.x_root, e.y_root)))

    def salvar_nc(self):
        try:
            s,o,d = map(int,[self.entry_severidade.get(), self.entry_ocorrencia.get(), self.entry_deteccao.get()])
            desc = self.entry_descricao.get().strip()
            if not desc or not all(1<=x<=10 for x in (s,o,d)): raise ValueError
            rpn = s*o*d
            with conectar() as conn:
                conn.execute("INSERT INTO nao_conformidades (descricao,severidade,ocorrencia,deteccao,rpn) VALUES (?,?,?,?,?)",(desc,s,o,d,rpn))
            messagebox.showinfo("Sucesso",f"Registro salvo! RPN={rpn}")
            for e in self.entries: e.delete(0,tk.END)
            self.listar()
        except: messagebox.showerror("Erro","Preencha corretamente S,O,D (1-10) e descrição.")

    def apagar_nc(self):
        sel = self.tabela.selection()
        if sel:
            id_ = self.tabela.item(sel[0],"values")[0]
            if messagebox.askyesno("Confirmação",f"Apagar ID {id_}?"):
                with conectar() as conn: conn.execute("DELETE FROM nao_conformidades WHERE id=?",(id_,))
            self.listar()
        else: messagebox.showwarning("Aviso","Selecione um registro.")

    def listar(self):
        for r in self.tabela.get_children(): self.tabela.delete(r)
        for r in self.tree_alerta.get_children() if hasattr(self, 'tree_alerta') else []: self.tree_alerta.delete(r)
        
        with conectar() as conn:
            for row in conn.execute("SELECT id, descricao, severidade, ocorrencia, deteccao, rpn, efetividade_calc FROM nao_conformidades ORDER BY id ASC"):
                self.tabela.insert("",tk.END,values=row[:6],tags=("critico",) if row[5]>LIMITE_RPN_CRITICO else ())
            if hasattr(self, 'tree_alerta'):
                dados_alerta = conn.execute("SELECT id, descricao, severidade, ocorrencia, deteccao, rpn FROM nao_conformidades WHERE rpn>? ORDER BY id ASC",(LIMITE_RPN_CRITICO,)).fetchall()
                for row in dados_alerta: self.tree_alerta.insert("",tk.END,values=row)

    def mostrar_alertas(self):
        self.root.nametowidget('.!notebook').select(1)

    def salvar_pdca_no_banco(self, id_, txts, win, fechar=True):
        try:
            data = tuple(t.get("1.0",tk.END).strip() for t in [txts['Plan'],txts['Do'],txts['Check'],txts['Act']]) + (id_,)
            with conectar() as conn:
                conn.execute("UPDATE nao_conformidades SET pdca_plan=?,pdca_do=?,pdca_check=?,pdca_act=? WHERE id=?", data)
            messagebox.showinfo("Sucesso",f"Plano PDCA para ID {id_} salvo!")
            if fechar: win.destroy()
        except Exception as e: messagebox.showerror("Erro",f"Não foi possível salvar: {e}")

    def abrir_pdca(self):
        sel = self.tabela.selection()
        if not sel: return messagebox.showwarning("Aviso","Selecione um registro.")
        id_oc = int(self.tabela.item(sel[0],"values")[0])

        with conectar() as conn: 
            oc = conn.execute("SELECT * FROM nao_conformidades WHERE id=?",(id_oc,)).fetchone()
        
        # Desempacotamento flexível (oc[6] a oc[9] são os PDCA)
        oc_data = oc[:13] if len(oc) >= 13 else oc
        id_,desc,s,o,d,rpn,plan,do_,check,act = oc_data[0:6] + oc_data[6:10]
        
        win = tk.Toplevel(self.root); win.title(f"PDCA ID {id_}"); win.geometry("900x750"); 
        win.attributes('-alpha',0.0); win.grab_set(); win.transient(self.root)
        tk.Label(win,text=f"PDCA - {desc} | RPN: {rpn}",font=("Arial",14)).pack(pady=5)
        
        # Lógica do Diagrama PDCA (Canvas e Quadrantes)
        canvas = tk.Canvas(win,width=700,height=500,bg="#f0f0f0",highlightbackground="#ccc"); canvas.pack(pady=20)
        cx,cy,r = 350,250,220; cores = {"Plan":"#4da6ff","Do":"#ff6666","Check":"#ffcc33","Act":"#33cc33"}
        angs = {"Plan":(0,90),"Do":(90,90),"Check":(180,90),"Act":(270,90)}; offsets = {"Plan":(r*.35,-r*.35),"Do":(-r*.35,-r*.35),"Check":(-r*.35,r*.35),"Act":(r*.35,r*.35)}
        quadrantes = {}; dados = {"Plan":plan,"Do":do_,"Check":check,"Act":act} 
        
        def on_key_release(event, text_widget, title_label):
            content = text_widget.get("1.0", "end-1c").strip() 
            title_label.lower() if content else title_label.lift() 

        for e,(st,ex) in angs.items():
            canvas.create_arc(cx-r,cy-r,cx+r,cy+r,start=st,extent=ex,fill=cores[e],outline="#333",width=2,style=tk.PIESLICE)
            label = tk.Label(win,text=e.upper(),bg=cores[e],fg="white",font=("Arial",12,"bold"))
            txt = tk.Text(win,height=5,width=20,wrap="word",font=("Arial",10),bd=2,relief=tk.FLAT,bg="#fff",highlightbackground="black",highlightthickness=1)
            canvas.create_window(cx+offsets[e][0],cy+offsets[e][1],window=label)
            canvas.create_window(cx+offsets[e][0],cy+offsets[e][1],window=txt)
            txt.lift(); quadrantes[e] = txt
            txt.bind("<KeyRelease>", lambda event, t=txt, l=label: on_key_release(event, t, l))
            if dados.get(e, ''): txt.insert(tk.END, dados[e])
            on_key_release(None, txt, label) 
            
        frame = tk.Frame(win); frame.pack(pady=10)
        tk.Button(frame,text="💾 Salvar PDCA",bg="#007bff",fg="white",command=lambda: self.salvar_pdca_no_banco(id_,quadrantes,win,fechar=False)).pack(side=tk.LEFT,padx=10)
        tk.Label(win, text="Para o Relatório Consolidado (PDCA + Efetividade), use o módulo de Cálculo de Efetividade.", fg="gray", font=("Arial", 9, "italic")).pack(pady=5)
        fade_in(win)
        
    def abrir_efetividade(self):
        sel = self.tabela.selection()
        if not sel: return messagebox.showwarning("Aviso","Selecione um registro.")
        id_nc = int(self.tabela.item(sel[0],"values")[0])
        win = tk.Toplevel(self.root); win.grab_set(); win.transient(self.root); win.attributes('-alpha',0.0)
        EfetividadeApp(win, id_nc, self.listar) 

# -------------------------------------------------------------------------------------------------------
# --- CLASSE DE EFETIVIDADE (EfetividadeApp) ---
# -------------------------------------------------------------------------------------------------------

class EfetividadeApp:
    def __init__(self, master, id_oc, listar_callback):
        self.master = master
        self.id_oc = id_oc
        self.listar_callback = listar_callback 
        self.master.title(f"Módulo de Efetividade (NC ID: {id_oc})")
        self.master.geometry("500x450"); self.master.resizable(False, False); self.master.configure(bg="#f0f0f0") 
        self.resultado_calculo = None
        self.setup_ui()
        self.carregar_valores_iniciais()
        fade_in(self.master)

    def setup_ui(self):
        style = ttk.Style(self.master); style.theme_use('clam') 
        for name, font, fg, bg, mapping in [
            ('Header.TLabel', ('Arial', 16, 'bold'), '#004d99', '#f0f0f0', None),
            ('Obs.TLabel', ('Arial', 9, 'italic'), 'gray', '#f0f0f0', None),
            ('Calc.TButton', ('Arial', 10, 'bold'), 'white', '#007acc', [('active', '#005f99')]),
            ('Save.TButton', ('Arial', 10, 'bold'), 'white', '#4CAF50', [('active', '#45a049')])
        ]:
            style.configure(name, font=font, foreground=fg, background=bg, padding=(10, 5) if 'Button' in name else 0)
            if mapping: style.map(name, background=mapping)

        ttk.Label(self.master, text="📈 Cálculo de Efetividade da Ação", style='Header.TLabel').pack(pady=(15, 5))
        ttk.Label(self.master, text="*O cálculo da efetividade é realizado através das MÉDIAS (Antes vs. Depois)*.", style='Obs.TLabel').pack()
        frame_entradas = tk.Frame(self.master, padx=15, pady=15, bg="white", relief="groove", borderwidth=1)
        frame_entradas.pack(pady=15, fill='x', padx=20)
        
        ttk.Label(frame_entradas, text="Valores ANTES da Ação (separados por espaço):", background="white").pack(anchor="w")
        self.entry_antes = ttk.Entry(frame_entradas, width=50, justify='center'); self.entry_antes.pack(pady=5, ipady=3, fill='x')
        ttk.Label(frame_entradas, text="Valores DEPOIS da Ação (separados por espaço):", background="white").pack(anchor="w", pady=(10, 0))
        self.entry_depois = ttk.Entry(frame_entradas, width=50, justify='center'); self.entry_depois.pack(pady=5, ipady=3, fill='x')
        
        frame_botoes = tk.Frame(self.master, bg="#f0f0f0"); frame_botoes.pack(pady=(5, 10))
        ttk.Button(frame_botoes, text="Calcular Efetividade", command=self.calcular, style='Calc.TButton').pack(side=tk.LEFT, padx=5, ipadx=20, ipady=5)
        ttk.Button(frame_botoes, text="💾 Salvar Resultados", command=self.calcular, style='Save.TButton').pack(side=tk.LEFT, padx=5, ipadx=20, ipady=5)
        
        self.label_media_antes = tk.Label(self.master, text="Média ANTES: --", font=("Arial", 11), bg="#f0f0f0"); self.label_media_antes.pack()
        self.label_media_depois = tk.Label(self.master, text="Média DEPOIS: --", font=("Arial", 11), bg="#f0f0f0"); self.label_media_depois.pack()
        self.label_efetividade = tk.Label(self.master, text="Efetividade: --%", font=("Arial", 12, "bold"), bg="#f0f0f0"); self.label_efetividade.pack(pady=10)
        
        self.btn_download = tk.Button(self.master, text="📥 Download dos dados", command=self.download_resultados, bg='#2ecc71', fg='white', font=('Arial', 10, 'bold'), relief='flat', state='disabled', padx=10, pady=5)
        self.btn_download.pack(pady=(15, 20), ipadx=10, ipady=5) 

    def carregar_valores_iniciais(self):
        with conectar() as conn:
            dados = conn.execute("SELECT efetividade_calc, media_antes_calc, media_depois_calc FROM nao_conformidades WHERE id=?", (self.id_oc,)).fetchone()
        
        if dados and dados[0]: 
            efet_calc_str, media_antes_str, media_depois_str = dados
            self.resultado_calculo = {"media_antes": media_antes_str or 'N/D', "media_depois": media_depois_str or 'N/D', "efetividade": efet_calc_str}
            
            try:
                self.label_media_antes.config(text=f"Média ANTES: {media_antes_str}", foreground="#004d99" if media_antes_str else "gray")
                self.label_media_depois.config(text=f"Média DEPOIS: {media_depois_str}", foreground="#cc0000" if media_depois_str else "gray")
                efetividade_val = float(efet_calc_str.strip('%')) if efet_calc_str else 0
                cor = "green" if efetividade_val >= 0 else "red"
                self.label_efetividade.config(text=f"Efetividade: {efet_calc_str}", foreground=cor, font=("Arial", 12, "bold"))
                self.btn_download.config(state='normal', text="📥 Download dos dados") 
            except Exception: pass

    def calcular(self):
        self.btn_download.config(state='disabled', text="Calculando..."); self.master.update_idletasks(); self.resultado_calculo = None 
        try:
            get_float = lambda t: [float(x.replace(",", ".")) for x in t.get().split() if x.strip()]
            valores_antes, valores_depois = get_float(self.entry_antes), get_float(self.entry_depois)
            if not valores_antes or not valores_depois: raise ValueError("Campos vazios")
            media_antes = sum(valores_antes) / len(valores_antes); media_depois = sum(valores_depois) / len(valores_depois)
            if media_antes == 0: raise ValueError("Média ANTES zero")
            efetividade = ((media_antes - media_depois) / media_antes) * 100
            self.resultado_calculo = {"media_antes": f"{media_antes:.2f}", "media_depois": f"{media_depois:.2f}", "efetividade": f"{efetividade:.2f}%"}
            
            with conectar() as conn: 
                conn.execute("UPDATE nao_conformidades SET efetividade_calc=?, media_antes_calc=?, media_depois_calc=? WHERE id=?", 
                             (self.resultado_calculo['efetividade'], self.resultado_calculo['media_antes'], self.resultado_calculo['media_depois'], self.id_oc))
            self.listar_callback() 
            
            self.label_media_antes.config(text=f"Média ANTES: {self.resultado_calculo['media_antes']}", foreground="#004d99")
            self.label_media_depois.config(text=f"Média DEPOIS: {self.resultado_calculo['media_depois']}", foreground="#cc0000")
            cor = "green" if efetividade >= 0 else "red"
            self.label_efetividade.config(text=f"Efetividade: {self.resultado_calculo['efetividade']}", foreground=cor, font=("Arial", 12, "bold"))
            self.btn_download.config(state='normal', text="📥 Download dos dados") 
            
        except ValueError as ve:
            msg = "Insira apenas números válidos separados por espaço." if str(ve) == "Campos vazios" else "A Média ANTES não pode ser zero."
            messagebox.showerror("Erro", msg); self.btn_download.config(text="📥 Download dos dados") 
        except Exception as e:
            messagebox.showerror("Erro Inesperado", f"Ocorreu um erro no cálculo: {e}"); self.btn_download.config(text="📥 Download dos dados") 

    def download_resultados(self):
        if not REPORTLAB_INSTALADO:
            messagebox.showerror("Erro de Dependência", "A biblioteca 'ReportLab' não está instalada. Execute 'pip install reportlab'."); return
        if not self.resultado_calculo: messagebox.showwarning("Aviso", "Calcule a efetividade primeiro."); return

        try:
            with conectar() as conn: oc = conn.execute("SELECT * FROM nao_conformidades WHERE id=?", (self.id_oc,)).fetchone()
            if not oc: messagebox.showerror("Erro", "Ocorrência não encontrada."); return

            oc_data = oc[:13] if len(oc) >= 13 else oc
            id_nc, desc, s, o, d, rpn, plan, do_, check, act = oc_data[0:6] + oc_data[6:10]
            efet_calc, media_antes_calc, media_depois_calc = oc_data[10] if len(oc_data) > 10 else 'N/D', oc_data[11] if len(oc_data) > 11 else 'N/D', oc_data[12] if len(oc_data) > 12 else 'N/D'

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            caminho_completo = DOWNLOADS_DIR / f"RELATORIO_CONSOLIDADO_NC_{id_nc}_{timestamp}.pdf"
            doc = SimpleDocTemplate(str(caminho_completo), pagesize=A4, rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=72)
            elements = []
            
            # --- 1. ESTILOS (Mantém a correção de Heading2 para CustomHeading2) ---
            styles = getSampleStyleSheet()
            styles.add(ParagraphStyle(name='TitleBold', fontSize=18, leading=22, fontName='Helvetica-Bold', alignment=1, spaceAfter=12))
            styles.add(ParagraphStyle(name='Subtitle', fontSize=12, leading=14, fontName='Helvetica', alignment=1, spaceAfter=18, textColor=colors.gray))
            styles.add(ParagraphStyle(name='CustomHeading2', fontSize=14, leading=18, fontName='Helvetica-Bold', spaceBefore=18, textColor=colors.HexColor('#004d99')))
            styles.add(ParagraphStyle(name='NormalContent', fontSize=10, leading=14, fontName='Helvetica', spaceBefore=6, spaceAfter=6))
            styles.add(ParagraphStyle(name='PDCAHeader', fontSize=12, leading=14, fontName='Helvetica-Bold', spaceBefore=5, spaceAfter=5, textColor=colors.white))
            styles.add(ParagraphStyle(name='RPNCritico', fontSize=14, leading=16, fontName='Helvetica-Bold', textColor=colors.HexColor('#cc0000')))
            styles.add(ParagraphStyle(name='RPNNormal', fontSize=14, leading=16, fontName='Helvetica-Bold', textColor=colors.HexColor('#008000')))

            # --- 2. CONTEÚDO ---
            elements.append(Paragraph("QUALY MASTER", styles['TitleBold']))
            elements.append(Paragraph("FMEA / RPN / PDCA / EFETIVIDADE DA AÇÃO - RELATÓRIO CONSOLIDADO", styles['Subtitle']))
            elements.append(Spacer(1, 0.25 * inch))

            # Tabela Sumário FMEA/Efetividade
            status = 'CRÍTICO' if rpn > LIMITE_RPN_CRITICO else 'NÃO CRÍTICO'
            status_style = styles['RPNCritico'] if rpn > LIMITE_RPN_CRITICO else styles['RPNNormal']
            efetividade_val = float(efet_calc.strip('%')) if efet_calc.strip('%').replace('.', '', 1).isdigit() else 0
            efet_cor = colors.HexColor('#008000') if efetividade_val >= 0 else colors.HexColor('#cc0000')

            col1_data = [[Paragraph("SUMÁRIO DA OCORRÊNCIA", styles['CustomHeading2'])],
                         [Paragraph(f"<b>ID:</b> {id_nc}", styles['NormalContent'])],
                         [Paragraph(f"<b>S:</b> {s}, <b>O:</b> {o}, <b>D:</b> {d}", styles['NormalContent'])],
                         [Paragraph(f"<b>RPN:</b> {rpn}", styles['CustomHeading2'])],
                         [Paragraph(f"STATUS: {status}", status_style)]]
            col2_data = [[Paragraph("EFETIVIDADE DA AÇÃO (CHECK)", styles['CustomHeading2'])],
                         [Paragraph(f"Média ANTES: {media_antes_calc}", styles['NormalContent'])],
                         [Paragraph(f"Média DEPOIS: {media_depois_calc}", styles['NormalContent'])],
                         [Spacer(1, 0.1 * inch)],
                         [Paragraph(f"<b>{efet_calc}</b>", ParagraphStyle(name='EfetividadeValue', fontSize=16, fontName='Helvetica-Bold', textColor=efet_cor))]]
            
            sumario_table = Table([[col1_data, col2_data]], colWidths=[3.0 * inch, 3.0 * inch])
            sumario_table.setStyle(TableStyle([
                ('ALIGN', (0,0), (-1,-1), 'LEFT'), ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('GRID', (0,0), (-1,-1), 1, colors.HexColor('#cccccc')),
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f5f5f5')),
                ('LEFTPADDING', (0,0), (-1,-1), 10), ('RIGHTPADDING', (0,0), (-1,-1), 10)
            ]))
            elements.append(sumario_table); elements.append(Spacer(1, 0.3 * inch))

            # Descrição
            elements.append(Paragraph("DESCRIÇÃO DA NÃO CONFORMIDADE", styles['CustomHeading2']))
            elements.append(Paragraph(desc, styles['NormalContent'])); elements.append(Spacer(1, 0.2 * inch))

            # Detalhamento PDCA
            elements.append(Paragraph("DETALHAMENTO PDCA", styles['CustomHeading2']))
            etapas_pdca = [("PLAN (Planejar)", plan, '#4da6ff'), ("DO (Executar)", do_, '#ff6666'), 
                           ("CHECK (Verificar)", check, '#ffcc33'), ("ACT (Padronizar/Agir)", act, '#33cc33')]
            
            pdca_table_data = []
            for titulo, conteudo, cor in etapas_pdca:
                header_p = Paragraph(titulo, styles['PDCAHeader'])
                content_p = Paragraph(conteudo if conteudo else '<< Não Preenchido >>', styles['NormalContent'])
                pdca_table_data.append([header_p, content_p])
                
            pdca_table = Table(pdca_table_data, colWidths=[1.5 * inch, 4.5 * inch])
            pdca_style = TableStyle([
                ('ALIGN', (0,0), (-1,-1), 'LEFT'), ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('LEFTPADDING', (0,0), (-1,-1), 8), ('RIGHTPADDING', (0,0), (-1,-1), 8),
                ('BOTTOMPADDING', (0,0), (-1,-1), 10),
                ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cccccc')),
            ])
            for i, (_, _, cor) in enumerate(etapas_pdca):
                pdca_style.add('BACKGROUND', (0, i), (0, i), colors.HexColor(cor))

            pdca_table.setStyle(pdca_style); elements.append(pdca_table)

            # Salva o documento
            doc.build(elements)
            messagebox.showinfo("Download Concluído", f"Relatório PDF salvo em: {caminho_completo}")

        except Exception as e:
            messagebox.showerror("Erro de Download do PDF", f"Não foi possível salvar o arquivo PDF.\nErro: {e}")

# --- Execução Principal ---
if __name__=="__main__": 
    root = tk.Tk()
    app = SGQApp(root)
    root.mainloop()