[extrator_cvm.py](https://github.com/user-attachments/files/28692523/extrator_cvm.py)
import os
import sys
import tkinter as tk
from tkinter import messagebox, filedialog
from datetime import datetime
import pandas as pd
import re
import threading
import requests
import urllib3
import urllib.request
import ssl
import csv
import warnings
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from tkcalendar import Calendar

warnings.filterwarnings("ignore")
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# =============================================================================
#  PALETA DE CORES E FONTES 
# =============================================================================
COR_AZUL_ESCURO  = "#003B6E"   
COR_AZUL_MEDIO   = "#005A8C"   
COR_AZUL_CLARO   = "#E8F1F8"   
COR_VERMELHO     = "#C0392B"  
COR_BRANCO       = "#FFFFFF"
COR_FUNDO        = "#F4F6F9"   
COR_BORDA        = "#C8D8E8"
COR_TEXTO_ESCURO = "#1A2D40"
COR_TEXTO_MUTED  = "#6B7F92"
COR_SIDEBAR      = "#E9EEF4"
COR_SUCESSO      = "#1E7E34"   # RESTAURADO: Verde sucesso
COR_AVISO        = "#E67E22"   # RESTAURADO: Laranja carregamento

FONTE_TITULO   = ("Segoe UI", 16, "bold")
FONTE_SUBTIT   = ("Segoe UI", 11, "bold")
FONTE_LABEL    = ("Segoe UI", 10, "bold")
FONTE_NORMAL   = ("Segoe UI", 10)
FONTE_STATUS   = ("Segoe UI", 9, "italic")

APP_LOGS = [] # Armazena o histórico da sessão em memória

# =============================================================================
#  CLASSE PRINCIPAL (Controlador de Telas e Navegação)
# =============================================================================
class ALFRApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ALFR - Automações")
        self.root.geometry("980x750")
        self.root.resizable(False, False)
        self.root.configure(bg=COR_FUNDO)
        
        # 1. Mini-Barra Lateral
        self.sidebar_mini = tk.Frame(self.root, bg=COR_AZUL_ESCURO, width=45)
        self.sidebar_mini.pack_propagate(False)
        lbl_hamburguer = tk.Label(self.sidebar_mini, text="≡", font=("Segoe UI", 20), fg=COR_BRANCO, bg=COR_AZUL_ESCURO, cursor="hand2")
        lbl_hamburguer.pack(pady=15)
        
        # 2. Container principal
        self.container = tk.Frame(self.root, bg=COR_FUNDO)
        self.container.pack(side="left", fill="both", expand=True)
        
        # 3. Barra Lateral Completa (Escondida e animada)
        self.sidebar = tk.Frame(self.root, bg=COR_SIDEBAR, width=240, bd=1, relief="ridge")
        self.sidebar.pack_propagate(False)

        self.sidebar_visible = False
        self.current_frame_class = None
        self.target_x = -240
        self._animando = False
        
        # Sensor de movimento do mouse
        self.root.bind("<Motion>", self.monitorar_mouse)

        # Dicionário de Páginas
        self.frames = {}
        for F in (HomeFrame, CVMFrame, LogFrame):
            frame = F(self.container, self)
            self.frames[F] = frame

        self.show_frame(HomeFrame)
        
    def atualizar_sidebar(self, frame_class):
        """Reconstrói a barra lateral dinamicamente dependendo de onde o usuário está"""
        for widget in self.sidebar.winfo_children():
            widget.destroy()

        # Seção Superior Fixa
        tk.Label(self.sidebar, text="Menu de Navegação", font=FONTE_LABEL, bg=COR_SIDEBAR, fg=COR_TEXTO_ESCURO).pack(pady=(20, 10))
        btn_home = tk.Button(self.sidebar, text="🏠  Home", font=FONTE_LABEL, bg=COR_AZUL_ESCURO, fg=COR_BRANCO, relief="flat", cursor="hand2", command=lambda: self.show_frame(HomeFrame))
        btn_home.pack(fill="x", padx=15, pady=5, ipady=6)
        
        tk.Frame(self.sidebar, bg=COR_BORDA, height=1).pack(fill="x", padx=15, pady=15)
        
        # Seção Inferior Dinâmica
        tk.Label(self.sidebar, text="Ferramentas", font=FONTE_LABEL, bg=COR_SIDEBAR, fg=COR_TEXTO_ESCURO).pack(pady=(5, 10))
        
        # Inversão de botões conforme a tela atual
        if frame_class == CVMFrame:
            btn_log = tk.Button(self.sidebar, text="📋  Log Extrações", font=FONTE_NORMAL, bg=COR_BRANCO, fg=COR_TEXTO_ESCURO, relief="flat", cursor="hand2", command=lambda: self.show_frame(LogFrame))
            btn_log.pack(fill="x", pady=5, padx=15, ipady=4)
        elif frame_class == LogFrame:
            btn_cvm = tk.Button(self.sidebar, text="📄  Extração CVM", font=FONTE_NORMAL, bg=COR_BRANCO, fg=COR_TEXTO_ESCURO, relief="flat", cursor="hand2", command=lambda: self.show_frame(CVMFrame))
            btn_cvm.pack(fill="x", pady=5, padx=15, ipady=4)
        
        btn_cfg = tk.Button(self.sidebar, text="⚙ Configurações", font=FONTE_NORMAL, bg=COR_BRANCO, fg=COR_TEXTO_ESCURO, relief="flat", cursor="arrow")
        btn_cfg.pack(fill="x", pady=5, padx=15, ipady=4)

    def monitorar_mouse(self, event):
        if self.current_frame_class == HomeFrame: return
        x = event.x_root - self.root.winfo_rootx()

        if x <= 45:
            self.target_x = 0
            if not self._animando: self._animar_sidebar()
        elif x > 240:
            self.target_x = -240
            if not self._animando and self.sidebar_visible: self._animar_sidebar()

    def _animar_sidebar(self):
        self._animando = True
        try: current_x = int(self.sidebar.place_info().get('x', -240))
        except Exception: current_x = -240

        step = 30
        if current_x < self.target_x:
            current_x += step
            if current_x > self.target_x: current_x = self.target_x
        elif current_x > self.target_x:
            current_x -= step
            if current_x < self.target_x: current_x = self.target_x
            
        if current_x <= -240:
            self.sidebar.place_forget()
            self.sidebar_visible = False
            self._animando = False
        else:
            self.sidebar.lift()
            self.sidebar.place(x=current_x, y=0, relheight=1)
            self.sidebar_visible = True
            if current_x != self.target_x: self.root.after(10, self._animar_sidebar)
            else: self._animando = False

    def show_frame(self, frame_class):
        self.current_frame_class = frame_class
        for frame in self.frames.values(): frame.pack_forget()

        # Reconstrói a barra lateral para injetar o atalho da aba oposta
        self.atualizar_sidebar(frame_class)

        if frame_class == HomeFrame:
            self.sidebar_mini.pack_forget()
            self.sidebar.place_forget()
            self.target_x = -240
            self.sidebar_visible = False
        else:
            self.sidebar_mini.pack(side="left", fill="y", before=self.container)
            self.sidebar.place_forget()
            self.target_x = -240
            self.sidebar_visible = False

        frame = self.frames[frame_class]
        frame.pack(fill="both", expand=True)
        if hasattr(frame, "on_show"): frame.on_show()


# =============================================================================
#  PÁGINA: HOME 
# =============================================================================
class HomeFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COR_FUNDO)
        self.controller = controller
        
        top_frame = tk.Frame(self, bg=COR_AZUL_ESCURO, height=120)
        top_frame.pack(fill="x")
        top_frame.pack_propagate(False)
        
        # Apenas Texto Limpo (Sem tentar carregar imagens)
        tk.Label(top_frame, text="ALFR - Automações", font=("Segoe UI", 26, "bold"), fg=COR_BRANCO, bg=COR_AZUL_ESCURO).pack(expand=True)
        tk.Frame(self, bg=COR_VERMELHO, height=4).pack(fill="x")

        grid_frame = tk.Frame(self, bg=COR_FUNDO)
        grid_frame.pack(expand=True)

        botoes = [
            {"txt": "📄 Extração CVM", "cmd": lambda: controller.show_frame(CVMFrame), "cor": COR_AZUL_ESCURO},
            {"txt": "Em Breve...", "cmd": None, "cor": COR_BORDA}, {"txt": "Em Breve...", "cmd": None, "cor": COR_BORDA},
            {"txt": "Em Breve...", "cmd": None, "cor": COR_BORDA}, {"txt": "Em Breve...", "cmd": None, "cor": COR_BORDA},
            {"txt": "Em Breve...", "cmd": None, "cor": COR_BORDA}, {"txt": "Em Breve...", "cmd": None, "cor": COR_BORDA},
            {"txt": "Em Breve...", "cmd": None, "cor": COR_BORDA}, {"txt": "Em Breve...", "cmd": None, "cor": COR_BORDA}
        ]

        for i in range(3):
            for j in range(3):
                idx = i * 3 + j
                info = botoes[idx]
                estado = "normal" if info["cmd"] else "disabled"
                fg_cor = COR_BRANCO if info["cmd"] else COR_TEXTO_MUTED
                cursor = "hand2" if info["cmd"] else "arrow"

                tk.Button(
                    grid_frame, text=info["txt"], font=FONTE_LABEL, width=20, height=4,
                    bg=info["cor"], fg=fg_cor, relief="flat", cursor=cursor,
                    state=estado, command=info["cmd"]
                ).grid(row=i, column=j, padx=15, pady=15)

# =============================================================================
#  PÁGINA: LOG DE EXTRAÇÕES
# =============================================================================
class LogFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COR_FUNDO)
        
        header = tk.Frame(self, bg=COR_AZUL_ESCURO, height=80)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Frame(header, bg=COR_VERMELHO, width=6).pack(side="left", fill="y")
        info_frame = tk.Frame(header, bg=COR_AZUL_ESCURO)
        info_frame.pack(side="left", fill="both", expand=True, padx=18, pady=10)
        tk.Label(info_frame, text="LOG DE EXTRAÇÕES", font=("Segoe UI", 15, "bold"), fg=COR_BRANCO, bg=COR_AZUL_ESCURO).pack(anchor="w")
        tk.Frame(self, bg=COR_VERMELHO, height=3).pack(fill="x")

        self.txt_log = tk.Text(self, font=("Consolas", 10), bg=COR_BRANCO, fg=COR_TEXTO_ESCURO, relief="solid", bd=1)
        self.txt_log.pack(fill="both", expand=True, padx=28, pady=18)
        self.txt_log.config(state="disabled")

    def on_show(self):
        self.txt_log.config(state="normal")
        self.txt_log.delete(1.0, tk.END)
        
        if not APP_LOGS:
            self.txt_log.insert(tk.END, "O log está vazio. Nenhuma extração registrada na sessão atual.\n")
        else:
            for log in reversed(APP_LOGS):
                data_hora = log["data"].strftime("%d/%m/%Y às %H:%M:%S")
                self.txt_log.insert(tk.END, f"[{data_hora}] - TIPO: {log['tipo']}\n", "header")
                self.txt_log.insert(tk.END, f"{log['texto']}\n")
                self.txt_log.insert(tk.END, "="*90 + "\n\n")
                
        self.txt_log.tag_config("header", foreground=COR_VERMELHO, font=("Consolas", 10, "bold"))
        self.txt_log.config(state="disabled")

# =============================================================================
#  PÁGINA: EXTRATOR CVM
# =============================================================================
class CVMFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COR_FUNDO)
        self.controller = controller
        
        self.diretorio_destino = tk.StringVar()
        self.houve_evento = tk.BooleanVar(value=False)
        
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
        
        self._construir_interface()

    def abrir_calendario(self, entry, btn_widget):
        if hasattr(self, 'janela_cal') and self.janela_cal.winfo_exists():
            self.janela_cal.destroy()
            
        self.janela_cal = tk.Toplevel(self)
        self.janela_cal.overrideredirect(True) 
        
        x = btn_widget.winfo_rootx()
        y = btn_widget.winfo_rooty() + btn_widget.winfo_height()
        self.janela_cal.geometry(f"+{x}+{y}")
        
        frame_cal = tk.Frame(self.janela_cal, bd=1, relief="solid", bg=COR_BORDA)
        frame_cal.pack()
        
        top_bar = tk.Frame(frame_cal, bg=COR_BRANCO)
        top_bar.pack(fill="x")
        btn_close = tk.Button(top_bar, text="✖ Fechar", font=("Segoe UI", 8, "bold"), fg=COR_VERMELHO, bg=COR_BRANCO, relief="flat", cursor="hand2", command=self.janela_cal.destroy)
        btn_close.pack(side="right", padx=2, pady=2)
        
        cal = Calendar(frame_cal, selectmode="day", date_pattern="dd/mm/yyyy", background=COR_AZUL_ESCURO, headersbackground=COR_AZUL_MEDIO)
        cal.pack(padx=2, pady=(0,2))
        
        def selecionar(e):
            entry.delete(0, tk.END)
            entry.insert(0, cal.get_date())
            self.janela_cal.destroy()
            
        cal.bind("<<CalendarSelected>>", selecionar)

    def aplicar_mascara_data(self, event):
        texto = "".join(filter(str.isdigit, event.widget.get()))[:8]
        if len(texto) > 4: texto = f"{texto[:2]}/{texto[2:4]}/{texto[4:]}"
        elif len(texto) > 2: texto = f"{texto[:2]}/{texto[2:]}"
        event.widget.delete(0, tk.END)
        event.widget.insert(0, texto)

    def selecionar_pasta(self):
        pasta = filedialog.askdirectory()
        if pasta: self.diretorio_destino.set(pasta)

    def limpar_nome_arquivo(self, nome):
        return re.sub(r'[\\/*?:"<>|]', "", str(nome)).strip()

    def _cabecalho_secao(self, parent, titulo, numero):
        f = tk.Frame(parent, bg=COR_FUNDO)
        f.pack(fill="x", pady=(14, 4))
        badge = tk.Label(f, text=numero, font=("Segoe UI", 8, "bold"), fg=COR_BRANCO, bg=COR_VERMELHO, width=3, height=1)
        badge.pack(side="left", padx=(0, 8))
        tk.Label(f, text=titulo, font=("Segoe UI", 9, "bold"), fg=COR_AZUL_MEDIO, bg=COR_FUNDO).pack(side="left")
        tk.Frame(f, bg=COR_BORDA, height=1).pack(side="left", fill="x", expand=True, padx=(10, 0), pady=8)

    def _card(self, parent):
        outer = tk.Frame(parent, bg=COR_BORDA, bd=0)
        outer.pack(fill="x", pady=(0, 2))
        inner = tk.Frame(outer, bg=COR_BRANCO, bd=0)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        content = tk.Frame(inner, bg=COR_BRANCO)
        content.pack(fill="both", expand=True, padx=14, pady=12)
        return content

    def _escurecer_hex(self, hex_cor):
        r, g, b = int(hex_cor[1:3],16), int(hex_cor[3:5],16), int(hex_cor[5:7],16)
        r, g, b = max(0,r-28), max(0,g-28), max(0,b-28)
        return f"#{r:02x}{g:02x}{b:02x}"

    # PONTE DE SEGURANÇA: Comunica com a interface sem travar
    def _set_status_thread_safe(self, texto, cor):
        self.controller.root.after(0, self._apply_status_ui, texto, cor)

    def _apply_status_ui(self, texto, cor):
        cor_dot = {"azul": "#4A90D9", "verde": COR_SUCESSO, "vermelho": COR_VERMELHO, "laranja": COR_AVISO, "cinza": COR_TEXTO_MUTED}.get(cor, "#A8C8E8")
        self._dot.config(fg=cor_dot)
        self.lbl_status.config(text=texto)

    def _construir_interface(self):
        header = tk.Frame(self, bg=COR_AZUL_ESCURO, height=80)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Frame(header, bg=COR_VERMELHO, width=6).pack(side="left", fill="y")
        info_frame = tk.Frame(header, bg=COR_AZUL_ESCURO)
        info_frame.pack(side="left", fill="both", expand=True, padx=18, pady=10)
        tk.Label(info_frame, text="EXTRATOR DE DOCUMENTOS CVM", font=("Segoe UI", 15, "bold"), fg=COR_BRANCO, bg=COR_AZUL_ESCURO).pack(anchor="w")
        tk.Label(info_frame, text="Automação de Auditoria · Portal de Dados Abertos CVM", font=("Segoe UI", 9), fg="#A8C8E8", bg=COR_AZUL_ESCURO).pack(anchor="w", pady=(2, 0))
        tk.Frame(self, bg=COR_VERMELHO, height=3).pack(fill="x")

        corpo = tk.Frame(self, bg=COR_FUNDO)
        corpo.pack(fill="both", expand=True, padx=28, pady=18)

        self._cabecalho_secao(corpo, "IDENTIFICAÇÃO DOS FUNDOS", "01")
        card_cnpj = self._card(corpo)
        tk.Label(card_cnpj, text="CNPJs dos Fundos  (um por linha ou separados por vírgula):", font=FONTE_LABEL, fg=COR_TEXTO_ESCURO, bg=COR_BRANCO).pack(anchor="w", pady=(0, 4))
        self.txt_cnpjs = tk.Text(card_cnpj, height=4, width=72, font=("Consolas", 10), relief="flat", bd=0, bg=COR_AZUL_CLARO, fg=COR_TEXTO_ESCURO, insertbackground=COR_AZUL_ESCURO, highlightthickness=1, highlightcolor=COR_AZUL_MEDIO, highlightbackground=COR_BORDA, padx=8, pady=6)
        self.txt_cnpjs.pack(fill="x")

        self._cabecalho_secao(corpo, "PERÍODO DE EXTRAÇÃO", "02")
        card_datas = self._card(corpo)
        linha_datas = tk.Frame(card_datas, bg=COR_BRANCO)
        linha_datas.pack(fill="x")

        for label, attr in [("Data Inicial (DD/MM/AAAA):", "ent_data_ini"), ("Data Final (DD/MM/AAAA):", "ent_data_fim")]:
            bloco = tk.Frame(linha_datas, bg=COR_BRANCO)
            bloco.pack(side="left", padx=(0, 30))
            tk.Label(bloco, text=label, font=FONTE_LABEL, fg=COR_TEXTO_ESCURO, bg=COR_BRANCO).pack(anchor="w", pady=(0, 4))
            linha_input = tk.Frame(bloco, bg=COR_BRANCO)
            linha_input.pack()
            
            entry = tk.Entry(linha_input, width=14, font=("Consolas", 11), relief="flat", bd=0, bg=COR_AZUL_CLARO, fg=COR_TEXTO_ESCURO, insertbackground=COR_AZUL_ESCURO, highlightthickness=1, highlightcolor=COR_AZUL_MEDIO, highlightbackground=COR_BORDA)
            entry.pack(side="left", ipady=5, ipadx=4)
            entry.bind("<KeyRelease>", self.aplicar_mascara_data)
            
            btn_cal = tk.Button(linha_input, text="📅", font=("Segoe UI", 10), relief="flat", bd=0, bg=COR_BRANCO, activebackground=COR_AZUL_CLARO, cursor="hand2")
            btn_cal.config(command=lambda e=entry, b=btn_cal: self.abrir_calendario(e, b))
            btn_cal.pack(side="left", padx=(5, 0))
            setattr(self, attr, entry)

        chk_frame = tk.Frame(card_datas, bg=COR_BRANCO)
        chk_frame.pack(anchor="w", pady=(12, 0))
        tk.Checkbutton(chk_frame, text="  Houve evento de qualquer origem no Fundo no período", variable=self.houve_evento, font=FONTE_NORMAL, fg=COR_TEXTO_ESCURO, bg=COR_BRANCO, activebackground=COR_BRANCO, selectcolor=COR_AZUL_CLARO, cursor="hand2").pack(side="left")

        self._cabecalho_secao(corpo, "PASTA DE DESTINO", "03")
        card_dest = self._card(corpo)
        linha_dest = tk.Frame(card_dest, bg=COR_BRANCO)
        linha_dest.pack(fill="x")
        self.ent_destino = tk.Entry(linha_dest, textvariable=self.diretorio_destino, font=("Segoe UI", 10), relief="flat", bd=0, bg=COR_AZUL_CLARO, fg=COR_TEXTO_ESCURO, insertbackground=COR_AZUL_ESCURO, highlightthickness=1, highlightcolor=COR_AZUL_MEDIO, highlightbackground=COR_BORDA)
        self.ent_destino.pack(side="left", fill="x", expand=True, ipady=5, ipadx=4)
        tk.Button(linha_dest, text="  📁  Localizar", font=("Segoe UI", 9, "bold"), fg=COR_BRANCO, bg=COR_AZUL_MEDIO, activebackground=COR_AZUL_ESCURO, activeforeground=COR_BRANCO, relief="flat", bd=0, padx=12, pady=6, cursor="hand2", command=self.selecionar_pasta).pack(side="left", padx=(10, 0))

        self._cabecalho_secao(corpo, "AÇÃO", "04")
        card_acao = self._card(corpo)
        linha_botoes = tk.Frame(card_acao, bg=COR_BRANCO)
        linha_botoes.pack(fill="x")

        acoes = [("📄  Extrair DFs", "DF"), ("📋  Extrair Regulamentos", "REG"), ("📝  Extrair ATAs", "ATA")]
        self._botoes_acao = []
        for texto, tipo in acoes:
            btn = tk.Button(
                linha_botoes, text=texto, font=("Segoe UI", 10, "bold"), fg=COR_BRANCO, bg=COR_AZUL_ESCURO,
                activebackground=self._escurecer_hex(COR_AZUL_ESCURO), activeforeground=COR_BRANCO, relief="flat", bd=0, padx=0, pady=10, cursor="hand2",
                command=lambda t=tipo: self.iniciar_thread(t)
            )
            btn.pack(side="left", fill="x", expand=True, padx=4)
            self._botoes_acao.append(btn)

        status_bg = tk.Frame(self, bg=COR_AZUL_ESCURO, height=34)
        status_bg.pack(fill="x", side="bottom")
        status_bg.pack_propagate(False)
        self._dot = tk.Label(status_bg, text="●", font=("Segoe UI", 11), fg="#4CAF50", bg=COR_AZUL_ESCURO)
        self._dot.pack(side="left", padx=(12, 4), pady=6)
        self.lbl_status = tk.Label(status_bg, text="Pronto para iniciar.", font=FONTE_STATUS, fg="#A8C8E8", bg=COR_AZUL_ESCURO)
        self.lbl_status.pack(side="left", pady=6)
        tk.Label(status_bg, text="v7.0", font=("Segoe UI", 8), fg="#6B8EA8", bg=COR_AZUL_ESCURO).pack(side="right", padx=14)

    def baixar_pdf_seguro(self, url, caminho_destino):
        try:
            url = str(url).replace('"', '').strip()
            if not url.startswith("http"): return False
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            with urllib.request.urlopen(req, timeout=45, context=ctx) as response:
                dados = response.read()
                if not dados.startswith(b'%PDF'): return False
                with open(caminho_destino, 'wb') as out_file:
                    out_file.write(dados)
                return True
        except Exception:
            return False

    def iniciar_thread(self, tipo_doc):
        # Validação na Tela Principal ANTES de ligar o robô 
        destino = self.diretorio_destino.get()
        if not destino:
            messagebox.showerror("Aviso", "Selecione a pasta de destino.")
            return

        dt_ini_str = self.ent_data_ini.get().strip()
        dt_fim_str = self.ent_data_fim.get().strip()
        if not dt_ini_str or not dt_fim_str:
            messagebox.showerror("Aviso", "Por favor, preencha as datas Inicial e Final.")
            return

        try:
            dt_inicio = datetime.strptime(dt_ini_str.replace(".", "/"), "%d/%m/%Y")
            dt_fim    = datetime.strptime(dt_fim_str.replace(".", "/"), "%d/%m/%Y")
        except ValueError:
            messagebox.showerror("Erro", "Formato de data inválido. Use DD/MM/AAAA")
            return

        cnpjs_raw = self.txt_cnpjs.get("1.0", tk.END).strip()
        lista_cnpjs_limpos = [''.join(filter(str.isdigit, c)) for c in cnpjs_raw.replace(",", "\n").split("\n") if c.strip()]

        if not lista_cnpjs_limpos:
            messagebox.showerror("Aviso", "Insira ao menos um CNPJ válido.")
            return

        evento = self.houve_evento.get()

        for btn in self._botoes_acao: btn.config(state="disabled")
        
        # AQUI FOI ONDE ACONTECIA O TRAVAMENTO. Agora chamamos de forma 100% segura usando o método adaptado.
        self._apply_status_ui(f"Conectando aos servidores para buscar {tipo_doc}...", "laranja")
        
        thread = threading.Thread(target=self.processar_extracao, args=(tipo_doc, destino, dt_inicio, dt_fim, lista_cnpjs_limpos, evento))
        thread.daemon = True
        thread.start()

    def processar_extracao(self, tipo_doc, destino, dt_inicio, dt_fim, lista_cnpjs_limpos, evento):
        try:
            self._executar_logica_extracao(tipo_doc, destino, dt_inicio, dt_fim, lista_cnpjs_limpos, evento)
        except Exception as e:
            self._set_status_thread_safe("Erro inesperado na execução.", "vermelho")
            erro_detalhado = traceback.format_exc()
            APP_LOGS.append({
                "data": datetime.now(), 
                "tipo": tipo_doc, 
                "texto": f"ERRO CRÍTICO NO SISTEMA:\n{str(e)}\n\n--- Traceback Completo ---\n{erro_detalhado}"
            })
            self.controller.root.after(0, lambda: messagebox.showerror("Erro Crítico", f"Ocorreu um problema no processamento.\nVerifique os detalhes na aba 'Log Extrações'."))
        finally:
            self.controller.root.after(0, self._reabilitar_botoes)

    def _reabilitar_botoes(self):
        for btn in self._botoes_acao: btn.config(state="normal")

    def _executar_logica_extracao(self, tipo_doc, destino, dt_inicio, dt_fim, lista_cnpjs_limpos, evento):
        data_pasta_formatada = datetime.now().strftime("%d.%m.%Y")
        mapa_pasta = {"DF": f"DFs {data_pasta_formatada}", "REG": f"Regulamentos {data_pasta_formatada}", "ATA": f"ATAs e semelhantes {data_pasta_formatada}"}
        pasta_trabalho = os.path.join(destino, mapa_pasta[tipo_doc])
        os.makedirs(pasta_trabalho, exist_ok=True)

        anos_necessarios = list(range(dt_inicio.year - 1, dt_fim.year + 1))
        df_list = []
        erros_banco_dados = []

        for ano in anos_necessarios:
            self._set_status_thread_safe(f"Acessando base de dados pública ({ano})...", "azul")
            url_csv = f"http://dados.cvm.gov.br/dados/FI/DOC/EVENTUAL/DADOS/eventual_fi_{ano}.csv"
            caminho_temp = os.path.join(destino, f"temp_cvm_{ano}.csv")

            try:
                r = self.session.get(url_csv, stream=True, timeout=15, verify=False)
                if r.status_code == 200:
                    with open(caminho_temp, 'wb') as f:
                        for chunk in r.iter_content(chunk_size=1024*1024):
                            f.write(chunk)

                    self._set_status_thread_safe(f"Estruturando informações financeiras ({ano})...", "laranja")
                    temp_df = pd.read_csv(caminho_temp, sep=';', encoding='windows-1252', dtype=str, on_bad_lines='skip', engine='python', quoting=csv.QUOTE_NONE)
                    temp_df.columns = [str(c).replace('"', '').replace('\ufeff', '').strip().upper() for c in temp_df.columns]

                    col_cnpj = next((c for c in temp_df.columns if 'CNPJ_FUNDO_CLASSE' in c), None)
                    col_dt   = next((c for c in temp_df.columns if 'DT_COMP'           in c), None)
                    col_tp   = next((c for c in temp_df.columns if 'TP_DOC'            in c), None)
                    col_link = next((c for c in temp_df.columns if 'LINK_ARQ'          in c), None)
                    col_aud  = next((c for c in temp_df.columns if 'RESULTADO_AUDITORIA' in c), None)

                    if col_cnpj and col_dt and col_tp and col_link:
                        temp_df['CNPJ_LIMPO'] = temp_df[col_cnpj].astype(str).str.replace(r'\D', '', regex=True)
                        mask = temp_df['CNPJ_LIMPO'].isin(lista_cnpjs_limpos)
                        df_filtrado = temp_df[mask].copy()
                        if not df_filtrado.empty:
                            df_filtrado = df_filtrado.rename(columns={col_dt: 'DT_COMP', col_tp: 'TP_DOC', col_link: 'LINK_ARQ'})
                            if col_aud: df_filtrado = df_filtrado.rename(columns={col_aud: 'RESULTADO_AUDITORIA'})
                            df_list.append(df_filtrado)
                    os.remove(caminho_temp)
                else:
                    erros_banco_dados.append(f"Ano {ano}: Servidor indisponível (Erro {r.status_code}).")
            except Exception as e:
                if os.path.exists(caminho_temp): os.remove(caminho_temp)
                erros_banco_dados.append(f"Ano {ano}: Falha de conexão. (Detalhe: {str(e)[:40]})")

        if not df_list:
            self._set_status_thread_safe("Extração abortada: Base de dados indisponível.", "vermelho")
            detalhes = "\n".join(erros_banco_dados) if erros_banco_dados else "Nenhum documento encontrado."
            APP_LOGS.append({"data": datetime.now(), "tipo": tipo_doc, "texto": f"FALHA NA EXTRAÇÃO:\n{detalhes}"})
            self.controller.root.after(0, lambda: messagebox.showinfo("Aviso de Sistema", f"Extração não realizada.\n\nVerifique a aba de Logs para mais detalhes."))
            return

        self._set_status_thread_safe("Organizando filas de download...", "azul")
        df_cvm = pd.concat(df_list, ignore_index=True)

        df_cvm['DT_COMP']    = df_cvm['DT_COMP'].astype(str).str.replace('"', '').str.strip()
        df_cvm['DT_COMP_DT'] = pd.to_datetime(df_cvm['DT_COMP'], errors='coerce', dayfirst=True)
        df_cvm = df_cvm.dropna(subset=['DT_COMP_DT'])
        df_cvm['TP_DOC'] = df_cvm['TP_DOC'].astype(str).str.replace('"', '').str.strip().str.upper()

        tarefas_download = []
        relatorio_contagem = {cnpj: {'BAIXADOS': 0, 'ERR': 0} for cnpj in lista_cnpjs_limpos}

        for cnpj in lista_cnpjs_limpos:
            df_fundo = df_cvm[df_cvm['CNPJ_LIMPO'] == cnpj].copy()
            if df_fundo.empty: continue
            df_fundo = df_fundo.sort_values(by='DT_COMP_DT')

            if tipo_doc == "REG": df_alvo = df_fundo[df_fundo['TP_DOC'].str.contains('REGUL', na=False, regex=True)]
            elif tipo_doc == "DF": df_alvo = df_fundo[df_fundo['TP_DOC'].str.contains('DEMONST|DF', na=False, regex=True)]
            else: df_alvo = df_fundo[df_fundo['TP_DOC'].str.contains('ATA|AGO|AGE', na=False, regex=True)]

            if tipo_doc in ["REG", "DF"]:
                anteriores = df_alvo[df_alvo['DT_COMP_DT'] < dt_inicio]
                if not anteriores.empty:
                    row = anteriores.iloc[-1]
                    data_str = datetime.strftime(row['DT_COMP_DT'], "%d.%m.%Y")
                    if tipo_doc == "REG": nome_arq = f"Regulamento {cnpj} {data_str}.pdf"
                    else:
                        opiniao  = self.limpar_nome_arquivo(str(row.get('RESULTADO_AUDITORIA', 'Sem Opiniao')).strip())
                        nome_arq = f"DF {cnpj} {data_str} [{opiniao}].pdf"
                    tarefas_download.append((row['LINK_ARQ'], os.path.join(pasta_trabalho, nome_arq), cnpj))

            dentro_periodo = df_alvo[(df_alvo['DT_COMP_DT'] >= dt_inicio) & (df_alvo['DT_COMP_DT'] <= dt_fim)]
            for _, row in dentro_periodo.iterrows():
                data_str = datetime.strftime(row['DT_COMP_DT'], "%d.%m.%Y")
                if tipo_doc == "REG": nome_arq = f"Regulamento {cnpj} {data_str}.pdf"
                elif tipo_doc == "DF":
                    opiniao  = self.limpar_nome_arquivo(str(row.get('RESULTADO_AUDITORIA', 'Sem Opiniao')).strip())
                    sufixo   = " [Evento]" if evento else ""
                    nome_arq = f"DF {cnpj} {data_str} [{opiniao}]{sufixo}.pdf"
                else: nome_arq = f"ATA {cnpj} {data_str}.pdf"
                tarefas_download.append((row['LINK_ARQ'], os.path.join(pasta_trabalho, nome_arq), cnpj))

        total_arquivos = len(tarefas_download)
        if total_arquivos == 0:
            self._set_status_thread_safe("Nenhum arquivo atendeu aos critérios de data.", "vermelho")
            APP_LOGS.append({"data": datetime.now(), "tipo": tipo_doc, "texto": "Sem documentos nas datas filtradas."})
            self.controller.root.after(0, lambda: messagebox.showinfo("Aviso de Sistema", "Nenhum arquivo atendeu aos critérios de data na CVM."))
            return

        self._set_status_thread_safe(f"Download paralelo de {total_arquivos} arquivo(s)... Aguarde.", "laranja")

        with ThreadPoolExecutor(max_workers=50) as executor:
            futuros = {executor.submit(self.baixar_pdf_seguro, t[0], t[1]): t for t in tarefas_download}
            for futuro in as_completed(futuros):
                _, _, cnpj = futuros[futuro]
                if futuro.result(): relatorio_contagem[cnpj]['BAIXADOS'] += 1
                else: relatorio_contagem[cnpj]['ERR'] += 1

        self._set_status_thread_safe("Processo de Auditoria Concluído com Sucesso!", "verde")
        self.controller.root.after(0, self.controller.root.bell)

        linhas = []
        for cnpj, cont in relatorio_contagem.items():
            resumo = f"Fundo CNPJ {cnpj}:\n  -> Sucesso: {cont['BAIXADOS']} arquivo(s)."
            if cont['ERR'] > 0: resumo += f"\n  -> Falha: {cont['ERR']} link(s) da CVM inacessível(is)."
            linhas.append(resumo)

        APP_LOGS.append({"data": datetime.now(), "tipo": tipo_doc, "texto": "\n".join(linhas)})
        self.controller.root.after(0, lambda: messagebox.showinfo("Status da Extração", "Download Concluído!\n\nVocê pode visualizar os detalhes de erros ou acertos na aba 'Log Extrações'."))

if __name__ == "__main__":
    root = tk.Tk()
    app = ALFRApp(root)
    root.mainloop()
