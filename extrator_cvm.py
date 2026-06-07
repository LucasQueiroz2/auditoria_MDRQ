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
from concurrent.futures import ThreadPoolExecutor, as_completed
from tkcalendar import Calendar


warnings.filterwarnings("ignore")
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ──────────────────────────────────────────────
#  Paleta de Cores
# ──────────────────────────────────────────────
COR_AZUL_ESCURO  = "#003B6E"   
COR_AZUL_MEDIO   = "#005A8C"   
COR_AZUL_CLARO   = "#E8F1F8"   
COR_VERMELHO     = "#C0392B"  
COR_BRANCO       = "#FFFFFF"
COR_FUNDO        = "#F4F6F9"   
COR_BORDA        = "#C8D8E8"
COR_TEXTO_ESCURO = "#1A2D40"
COR_TEXTO_MUTED  = "#6B7F92"
COR_SUCESSO      = "#1E7E34"
COR_AVISO        = "#E67E22"

FONTE_TITULO   = ("Segoe UI", 16, "bold")
FONTE_SUBTIT   = ("Segoe UI", 11, "bold")
FONTE_LABEL    = ("Segoe UI", 10, "bold")
FONTE_NORMAL   = ("Segoe UI", 10)
FONTE_SMALL    = ("Segoe UI", 9)
FONTE_STATUS   = ("Segoe UI", 9, "italic")


def arredondar_botao(canvas, x1, y1, x2, y2, raio, cor, cor_hover=None):
    """Desenha retângulo arredondado no canvas."""
    canvas.create_arc(x1, y1, x1+raio*2, y1+raio*2, start=90, extent=90, fill=cor, outline=cor)
    canvas.create_arc(x2-raio*2, y1, x2, y1+raio*2, start=0, extent=90, fill=cor, outline=cor)
    canvas.create_arc(x1, y2-raio*2, x1+raio*2, y2, start=180, extent=90, fill=cor, outline=cor)
    canvas.create_arc(x2-raio*2, y2-raio*2, x2, y2, start=270, extent=90, fill=cor, outline=cor)
    canvas.create_rectangle(x1+raio, y1, x2-raio, y2, fill=cor, outline=cor)
    canvas.create_rectangle(x1, y1+raio, x2, y2-raio, fill=cor, outline=cor)


class BotaoEstilizado(tk.Frame):
    """Botão com fundo colorido, hover e borda arredondada simulada via relief."""
    def __init__(self, parent, texto, cor_bg, comando, largura=18, altura=2, **kwargs):
        super().__init__(parent, bg=cor_bg, cursor="hand2", **kwargs)
        self._cor_bg = cor_bg
        self._cor_hover = self._escurecer(cor_bg)
        self._cmd = comando

        self._btn = tk.Label(
            self, text=texto,
            font=("Segoe UI", 10, "bold"),
            fg=COR_BRANCO, bg=cor_bg,
            width=largura, height=altura,
            cursor="hand2"
        )
        self._btn.pack(padx=1, pady=1)

        for w in (self, self._btn):
            w.bind("<Enter>",  self._hover_on)
            w.bind("<Leave>",  self._hover_off)
            w.bind("<Button-1>", self._click)

    def _escurecer(self, hex_cor):
        r, g, b = int(hex_cor[1:3],16), int(hex_cor[3:5],16), int(hex_cor[5:7],16)
        r, g, b = max(0,r-30), max(0,g-30), max(0,b-30)
        return f"#{r:02x}{g:02x}{b:02x}"

    def _hover_on(self, e):
        self.config(bg=self._cor_hover)
        self._btn.config(bg=self._cor_hover)

    def _hover_off(self, e):
        self.config(bg=self._cor_bg)
        self._btn.config(bg=self._cor_bg)

    def _click(self, e):
        if self._btn.cget("state") != "disabled":
            self._cmd()

    def config_state(self, state):
        self._btn.config(state=state)
        alpha = COR_TEXTO_MUTED if state == "disabled" else self._cor_bg
        self.config(bg=alpha)
        self._btn.config(bg=alpha)


class Separador(tk.Frame):
    def __init__(self, parent, cor=COR_BORDA, espessura=1, **kwargs):
        super().__init__(parent, bg=cor, height=espessura, **kwargs)


class ExtratorCVMApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Extrator de Documentos CVM — Auditoria")
        self.root.geometry("720x740")
        self.root.resizable(False, False)
        self.root.configure(bg=COR_FUNDO)

        self.diretorio_destino = tk.StringVar()
        self.houve_evento = tk.BooleanVar(value=False)

        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                          '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        })

        self._construir_interface()
    def aplicar_mascara_data(self, event):
        texto = event.widget.get()

        texto = "".join(filter(str.isdigit, texto))
        texto = texto[:8]

        if len(texto) > 4:
            texto = f"{texto[:2]}/{texto[2:4]}/{texto[4:]}"
        elif len(texto) > 2:
            texto = f"{texto[:2]}/{texto[2:]}"

        event.widget.delete(0, tk.END)
        event.widget.insert(0, texto)
    def abrir_calendario(self, entry):

        janela = tk.Toplevel(self.root)
        janela.title("Selecionar Data")
        janela.resizable(False, False)
        janela.grab_set()

        cal = Calendar(
            janela,
            selectmode="day",
            date_pattern="dd/mm/yyyy"
        )
        cal.pack(padx=10, pady=10)

        def selecionar():
            entry.delete(0, tk.END)
            entry.insert(0, cal.get_date())
            janela.destroy()

        tk.Button(
            janela,
            text="Selecionar",
            command=selecionar
        ).pack(pady=5)
    # ──────────────────────────────────────────
    #  Helpers
    # ──────────────────────────────────────────
    def resource_path(self, relative_path):
        try:
            base_path = sys._MEIPASS
        except Exception:
            base_path = os.path.abspath(".")
        return os.path.join(base_path, relative_path)

    def limpar_nome_arquivo(self, nome):
        return re.sub(r'[\\/*?:"<>|]', "", str(nome)).strip()

    # ──────────────────────────────────────────
    #  Interface
    # ──────────────────────────────────────────
    def _construir_interface(self):
        # ── CABEÇALHO ──────────────────────────
        header = tk.Frame(self.root, bg=COR_AZUL_ESCURO, height=80)
        header.pack(fill="x")
        header.pack_propagate(False)

        # Barra vermelha lateral esquerda
        tk.Frame(header, bg=COR_VERMELHO, width=6).pack(side="left", fill="y")

        info_frame = tk.Frame(header, bg=COR_AZUL_ESCURO)
        info_frame.pack(side="left", fill="both", expand=True, padx=18, pady=10)

        tk.Label(info_frame,
                 text="EXTRATOR DE DOCUMENTOS CVM",
                 font=("Segoe UI", 15, "bold"),
                 fg=COR_BRANCO, bg=COR_AZUL_ESCURO).pack(anchor="w")

        tk.Label(info_frame,
                 text="Automação de Auditoria · Portal de Dados Abertos CVM",
                 font=("Segoe UI", 9),
                 fg="#A8C8E8", bg=COR_AZUL_ESCURO).pack(anchor="w", pady=(2, 0))

        # Logo 
        try:
            caminho_logo = self.resource_path("logo.png")
            self._img_logo = tk.PhotoImage(file=caminho_logo).subsample(7, 7)
            tk.Label(header, image=self._img_logo, bg=COR_AZUL_ESCURO).pack(
                side="right", padx=18)
        except Exception:
            pass

        # Linha decorativa vermelha abaixo do header
        tk.Frame(self.root, bg=COR_VERMELHO, height=3).pack(fill="x")

        # ── CORPO ──────────────────────────────
        corpo = tk.Frame(self.root, bg=COR_FUNDO)
        corpo.pack(fill="both", expand=True, padx=28, pady=18)

        # ── Seção: CNPJs ───────────────────────
        self._cabecalho_secao(corpo, "IDENTIFICAÇÃO DOS FUNDOS", "01")

        card_cnpj = self._card(corpo)

        tk.Label(card_cnpj,
                 text="CNPJs dos Fundos  (um por linha ou separados por vírgula):",
                 font=FONTE_LABEL, fg=COR_TEXTO_ESCURO, bg=COR_BRANCO).pack(anchor="w", pady=(0, 4))

        self.txt_cnpjs = tk.Text(
            card_cnpj, height=4, width=72,
            font=("Consolas", 10),
            relief="flat", bd=0,
            bg=COR_AZUL_CLARO, fg=COR_TEXTO_ESCURO,
            insertbackground=COR_AZUL_ESCURO,
            highlightthickness=1,
            highlightcolor=COR_AZUL_MEDIO,
            highlightbackground=COR_BORDA,
            padx=8, pady=6
        )
        self.txt_cnpjs.pack(fill="x")
        self.txt_cnpjs.insert(tk.END, "00.000.000/0001-00")

            # ── Seção: Período ─────────────────────
        self._cabecalho_secao(corpo, "PERÍODO DE EXTRAÇÃO", "02")

        card_datas = self._card(corpo)

        linha_datas = tk.Frame(card_datas, bg=COR_BRANCO)
        linha_datas.pack(fill="x")

        for label, attr in [
            ("Data Inicial (DD/MM/AAAA):", "ent_data_ini"),
            ("Data Final (DD/MM/AAAA):", "ent_data_fim"),
        ]:

            bloco = tk.Frame(linha_datas, bg=COR_BRANCO)
            bloco.pack(side="left", padx=(0, 30))

            tk.Label(
                bloco,
                text=label,
                font=FONTE_LABEL,
                fg=COR_TEXTO_ESCURO,
                bg=COR_BRANCO
            ).pack(anchor="w", pady=(0, 4))

            linha_input = tk.Frame(bloco, bg=COR_BRANCO)
            linha_input.pack()

            entry = tk.Entry(
                linha_input,
                width=14,
                font=("Consolas", 11),
                relief="flat",
                bd=0,
                bg=COR_AZUL_CLARO,
                fg=COR_TEXTO_ESCURO,
                insertbackground=COR_AZUL_ESCURO,
                highlightthickness=1,
                highlightcolor=COR_AZUL_MEDIO,
                highlightbackground=COR_BORDA
            )

            entry.pack(
                side="left",
                ipady=5,
                ipadx=4
            )

            entry.bind("<KeyRelease>", self.aplicar_mascara_data)

            btn_cal = tk.Button(
                linha_input,
                text="📅",
                font=("Segoe UI", 10),
                relief="flat",
                bd=0,
                bg=COR_BRANCO,
                activebackground=COR_AZUL_CLARO,
                cursor="hand2",
                command=lambda e=entry: self.abrir_calendario(e)
            )

            btn_cal.pack(side="left", padx=(5, 0))

            setattr(self, attr, entry)

        # Checkbox – evento
        chk_frame = tk.Frame(card_datas, bg=COR_BRANCO)
        chk_frame.pack(anchor="w", pady=(12, 0))

        self._chk_box = tk.Checkbutton(
            chk_frame,
            text="  Houve evento de qualquer origem no Fundo no período",
            variable=self.houve_evento,
            font=FONTE_NORMAL,
            fg=COR_TEXTO_ESCURO,
            bg=COR_BRANCO,
            activebackground=COR_BRANCO,
            selectcolor=COR_AZUL_CLARO,
            cursor="hand2"
        )

        self._chk_box.pack(side="left")

        # ── Seção: Destino ─────────────────────
        self._cabecalho_secao(corpo, "PASTA DE DESTINO", "03")

        card_dest = self._card(corpo)
        linha_dest = tk.Frame(card_dest, bg=COR_BRANCO)
        linha_dest.pack(fill="x")

        self.ent_destino = tk.Entry(
            linha_dest,
            textvariable=self.diretorio_destino,
            font=("Segoe UI", 10),
            relief="flat", bd=0,
            bg=COR_AZUL_CLARO, fg=COR_TEXTO_ESCURO,
            insertbackground=COR_AZUL_ESCURO,
            highlightthickness=1,
            highlightcolor=COR_AZUL_MEDIO,
            highlightbackground=COR_BORDA,
        )
        self.ent_destino.pack(side="left", fill="x", expand=True, ipady=5, ipadx=4)

        btn_loc = tk.Button(
            linha_dest,
            text="  📁  Localizar",
            font=("Segoe UI", 9, "bold"),
            fg=COR_BRANCO, bg=COR_AZUL_MEDIO,
            activebackground=COR_AZUL_ESCURO,
            activeforeground=COR_BRANCO,
            relief="flat", bd=0,
            padx=12, pady=6,
            cursor="hand2",
            command=self.selecionar_pasta
        )
        btn_loc.pack(side="left", padx=(10, 0))

        # ── Seção: Botões de Ação ──────────────
        self._cabecalho_secao(corpo, "AÇÃO", "04")

        card_acao = self._card(corpo)
        linha_botoes = tk.Frame(card_acao, bg=COR_BRANCO)
        linha_botoes.pack(fill="x")

        acoes = [
            ("📄  Extrair DFs",           COR_AZUL_ESCURO, "DF"),
            ("📋  Extrair Regulamentos",   COR_AZUL_MEDIO,  "REG"),
            ("📝  Extrair ATAs",           COR_VERMELHO,    "ATA"),
        ]
        self._botoes_acao = []
        for texto, cor, tipo in acoes:
            btn = tk.Button(
                linha_botoes,
                text=texto,
                font=("Segoe UI", 10, "bold"),
                fg=COR_BRANCO, bg=cor,
                activebackground=self._escurecer_hex(cor),
                activeforeground=COR_BRANCO,
                relief="flat", bd=0,
                padx=0, pady=10,
                cursor="hand2",
                command=lambda t=tipo: self.iniciar_thread(t)
            )
            btn.pack(side="left", fill="x", expand=True, padx=4)
            self._botoes_acao.append(btn)

        # ── Barra de status ────────────────────
        status_bg = tk.Frame(self.root, bg=COR_AZUL_ESCURO, height=34)
        status_bg.pack(fill="x", side="bottom")
        status_bg.pack_propagate(False)

        # Pontinho de status
        self._dot = tk.Label(status_bg, text="●", font=("Segoe UI", 11),
                             fg="#4CAF50", bg=COR_AZUL_ESCURO)
        self._dot.pack(side="left", padx=(12, 4), pady=6)

        self.lbl_status = tk.Label(
            status_bg,
            text="Pronto para iniciar.",
            font=FONTE_STATUS,
            fg="#A8C8E8", bg=COR_AZUL_ESCURO
        )
        self.lbl_status.pack(side="left", pady=6)

        # Versão
        tk.Label(status_bg, text="v1.0", font=("Segoe UI", 8),
                 fg="#6B8EA8", bg=COR_AZUL_ESCURO).pack(side="right", padx=14)

    # ──────────────────────────────────────────
    #  Componentes auxiliares
    # ──────────────────────────────────────────
    def _cabecalho_secao(self, parent, titulo, numero):
        f = tk.Frame(parent, bg=COR_FUNDO)
        f.pack(fill="x", pady=(14, 4))

        # Badge numerado
        badge = tk.Label(f, text=numero,
                         font=("Segoe UI", 8, "bold"),
                         fg=COR_BRANCO, bg=COR_VERMELHO,
                         width=3, height=1)
        badge.pack(side="left", padx=(0, 8))

        tk.Label(f, text=titulo,
                 font=("Segoe UI", 9, "bold"),
                 fg=COR_AZUL_MEDIO, bg=COR_FUNDO).pack(side="left")

        # Linha tracejada à direita
        tk.Frame(f, bg=COR_BORDA, height=1).pack(side="left", fill="x", expand=True, padx=(10, 0), pady=8)

    def _card(self, parent):
        outer = tk.Frame(parent, bg=COR_BORDA, bd=0)
        outer.pack(fill="x", pady=(0, 2))

        inner = tk.Frame(outer, bg=COR_BRANCO, bd=0)
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        content = tk.Frame(inner, bg=COR_BRANCO)
        content.pack(fill="both", expand=True, padx=14, pady=12)
        return content

    @staticmethod
    def _escurecer_hex(hex_cor):
        r, g, b = int(hex_cor[1:3],16), int(hex_cor[3:5],16), int(hex_cor[5:7],16)
        r, g, b = max(0,r-28), max(0,g-28), max(0,b-28)
        return f"#{r:02x}{g:02x}{b:02x}"

    # ──────────────────────────────────────────
    #  Lógica de negócio (idêntica ao original)
    # ──────────────────────────────────────────
    def selecionar_pasta(self):
        pasta = filedialog.askdirectory()
        if pasta:
            self.diretorio_destino.set(pasta)

    def _set_status(self, texto, cor):
        cor_dot = {"azul": "#4A90D9", "verde": "#4CAF50",
                   "vermelho": COR_VERMELHO, "laranja": COR_AVISO,
                   "cinza": COR_TEXTO_MUTED}.get(cor, "#A8C8E8")
        self._dot.config(fg=cor_dot)
        self.lbl_status.config(text=texto)
        self.root.update_idletasks()

    def baixar_pdf_seguro(self, url, caminho_destino):
        try:
            url = str(url).replace('"', '').strip()
            if not url.startswith("http"):
                return False
            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
                'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8',
                'Connection': 'keep-alive'
            })
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            with urllib.request.urlopen(req, timeout=45, context=ctx) as response:
                dados = response.read()
                if not dados.startswith(b'%PDF'):
                    return False
                with open(caminho_destino, 'wb') as out_file:
                    out_file.write(dados)
                return True
        except Exception:
            return False

    def iniciar_thread(self, tipo_doc):
        for btn in self._botoes_acao:
            btn.config(state="disabled")
        self._set_status(f"Conectando aos servidores da CVM para buscar {tipo_doc}...", "azul")
        thread = threading.Thread(target=self.processar_extracao, args=(tipo_doc,))
        thread.daemon = True
        thread.start()

    def finalizar_thread(self):
        for btn in self._botoes_acao:
            btn.config(state="normal")

    def processar_extracao(self, tipo_doc):
        try:
            self._executar_logica_extracao(tipo_doc)
        except Exception as e:
            self._set_status("Erro inesperado na execução.", "vermelho")
            messagebox.showerror("Erro Crítico", f"Ocorreu um problema no processamento:\n{str(e)}")
        finally:
            self.finalizar_thread()

    def _executar_logica_extracao(self, tipo_doc):
        if not self.diretorio_destino.get():
            messagebox.showerror("Aviso", "Selecione a pasta de destino.")
            return

        try:
            if not self.ent_data_ini.get().strip() or not self.ent_data_fim.get().strip():
                messagebox.showerror("Aviso", "Por favor, preencha as datas Inicial e Final.")
                return
            dt_inicio = datetime.strptime(self.ent_data_ini.get().replace(".", "/"), "%d/%m/%Y")
            dt_fim    = datetime.strptime(self.ent_data_fim.get().replace(".", "/"), "%d/%m/%Y")
        except ValueError:
            messagebox.showerror("Erro", "Formato de data inválido. Use DD/MM/AAAA")
            return

        cnpjs_raw = self.txt_cnpjs.get("1.0", tk.END).strip()
        lista_cnpjs_limpos = [
            ''.join(filter(str.isdigit, c))
            for c in cnpjs_raw.replace(",", "\n").split("\n") if c.strip()
        ]

        if not lista_cnpjs_limpos or lista_cnpjs_limpos == ["00000000000100"]:
            messagebox.showerror("Aviso", "Insira ao menos um CNPJ válido diferente do padrão.")
            return

        base_path = self.diretorio_destino.get()
        data_pasta_formatada = datetime.now().strftime("%d.%m.%Y")

        mapa_pasta = {
            "DF":  f"DFs {data_pasta_formatada}",
            "REG": f"Regulamentos {data_pasta_formatada}",
            "ATA": f"ATAs e semelhantes {data_pasta_formatada}",
        }
        pasta_trabalho = os.path.join(base_path, mapa_pasta[tipo_doc])
        os.makedirs(pasta_trabalho, exist_ok=True)

        anos_necessarios = list(range(dt_inicio.year - 1, dt_fim.year + 1))
        df_list = []
        erros_banco_dados = []

        for ano in anos_necessarios:
            self._set_status(f"Acessando base de dados pública ({ano})...", "azul")
            url_csv = f"http://dados.cvm.gov.br/dados/FI/DOC/EVENTUAL/DADOS/eventual_fi_{ano}.csv"
            caminho_temp = os.path.join(base_path, f"temp_cvm_{ano}.csv")

            try:
                r = self.session.get(url_csv, stream=True, timeout=15, verify=False)
                if r.status_code == 200:
                    with open(caminho_temp, 'wb') as f:
                        for chunk in r.iter_content(chunk_size=1024*1024):
                            f.write(chunk)

                    self._set_status(f"Estruturando informações financeiras ({ano})...", "laranja")

                    temp_df = pd.read_csv(
                        caminho_temp, sep=';', encoding='windows-1252',
                        dtype=str, on_bad_lines='skip', engine='python',
                        quoting=csv.QUOTE_NONE
                    )
                    colunas_limpas = [
                        str(c).replace('"', '').replace('\ufeff', '').strip().upper()
                        for c in temp_df.columns
                    ]
                    temp_df.columns = colunas_limpas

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
                            df_filtrado = df_filtrado.rename(
                                columns={col_dt: 'DT_COMP', col_tp: 'TP_DOC', col_link: 'LINK_ARQ'}
                            )
                            if col_aud:
                                df_filtrado = df_filtrado.rename(columns={col_aud: 'RESULTADO_AUDITORIA'})
                            df_list.append(df_filtrado)
                    os.remove(caminho_temp)
                else:
                    erros_banco_dados.append(f"Ano {ano}: Servidor da CVM indisponível (Erro {r.status_code}).")
            except requests.exceptions.Timeout:
                if os.path.exists(caminho_temp): os.remove(caminho_temp)
                erros_banco_dados.append(f"Ano {ano}: Tempo limite excedido. A CVM está fora do ar.")
            except Exception:
                if os.path.exists(caminho_temp): os.remove(caminho_temp)
                erros_banco_dados.append(f"Ano {ano}: Falha de conexão com a CVM.")

        if not df_list:
            self._set_status("Busca finalizada sem resultados.", "vermelho")
            detalhes = "\n".join(erros_banco_dados) if erros_banco_dados else \
                       "Nenhum documento encontrado para este filtro."
            messagebox.showinfo("Aviso de Sistema", f"Extração não realizada.\n\nMotivo:\n{detalhes}")
            return

        self._set_status("Filtrando apenas os documentos solicitados...", "azul")
        df_cvm = pd.concat(df_list, ignore_index=True)

        df_cvm['DT_COMP']    = df_cvm['DT_COMP'].astype(str).str.replace('"', '').str.strip()
        df_cvm['DT_COMP_DT'] = pd.to_datetime(df_cvm['DT_COMP'], errors='coerce', dayfirst=True)
        df_cvm = df_cvm.dropna(subset=['DT_COMP_DT'])
        df_cvm['TP_DOC'] = df_cvm['TP_DOC'].astype(str).str.replace('"', '').str.strip().str.upper()

        tarefas_download = []
        relatorio_contagem = {cnpj: {'BAIXADOS': 0, 'ERR': 0} for cnpj in lista_cnpjs_limpos}

        for cnpj in lista_cnpjs_limpos:
            df_fundo = df_cvm[df_cvm['CNPJ_LIMPO'] == cnpj].copy()
            if df_fundo.empty:
                continue
            df_fundo = df_fundo.sort_values(by='DT_COMP_DT')

            if tipo_doc == "REG":
                df_alvo = df_fundo[df_fundo['TP_DOC'].str.contains('REGUL', na=False, regex=True)]
            elif tipo_doc == "DF":
                df_alvo = df_fundo[df_fundo['TP_DOC'].str.contains('DEMONST|DF', na=False, regex=True)]
            else:
                df_alvo = df_fundo[df_fundo['TP_DOC'].str.contains('ATA|AGO|AGE', na=False, regex=True)]

            if tipo_doc in ["REG", "DF"]:
                anteriores = df_alvo[df_alvo['DT_COMP_DT'] < dt_inicio]
                if not anteriores.empty:
                    row = anteriores.iloc[-1]
                    data_str = datetime.strftime(row['DT_COMP_DT'], "%d.%m.%Y")
                    if tipo_doc == "REG":
                        nome_arq = f"Regulamento {cnpj} {data_str}.pdf"
                    else:
                        opiniao  = self.limpar_nome_arquivo(str(row.get('RESULTADO_AUDITORIA', 'Sem Opiniao')).strip())
                        nome_arq = f"DF {cnpj} {data_str} [{opiniao}].pdf"
                    tarefas_download.append((row['LINK_ARQ'], os.path.join(pasta_trabalho, nome_arq), cnpj))

            dentro_periodo = df_alvo[
                (df_alvo['DT_COMP_DT'] >= dt_inicio) & (df_alvo['DT_COMP_DT'] <= dt_fim)
            ]
            for _, row in dentro_periodo.iterrows():
                data_str = datetime.strftime(row['DT_COMP_DT'], "%d.%m.%Y")
                if tipo_doc == "REG":
                    nome_arq = f"Regulamento {cnpj} {data_str}.pdf"
                elif tipo_doc == "DF":
                    opiniao  = self.limpar_nome_arquivo(str(row.get('RESULTADO_AUDITORIA', 'Sem Opiniao')).strip())
                    sufixo   = " [Evento]" if self.houve_evento.get() else ""
                    nome_arq = f"DF {cnpj} {data_str} [{opiniao}]{sufixo}.pdf"
                else:
                    nome_arq = f"ATA {cnpj} {data_str}.pdf"
                tarefas_download.append((row['LINK_ARQ'], os.path.join(pasta_trabalho, nome_arq), cnpj))

        total_arquivos = len(tarefas_download)
        if total_arquivos == 0:
            self._set_status("Nenhum arquivo elegível encontrado.", "vermelho")
            messagebox.showinfo("Aviso", f"Nenhum documento do tipo '{tipo_doc}' atendeu aos critérios.")
            return

        self._set_status(f"Download paralelo de {total_arquivos} arquivo(s)... Aguarde.", "laranja")

        with ThreadPoolExecutor(max_workers=50) as executor:
            futuros = {
                executor.submit(self.baixar_pdf_seguro, t[0], t[1]): t
                for t in tarefas_download
            }
            for futuro in as_completed(futuros):
                _, _, cnpj = futuros[futuro]
                if futuro.result():
                    relatorio_contagem[cnpj]['BAIXADOS'] += 1
                else:
                    relatorio_contagem[cnpj]['ERR'] += 1

        self._set_status("Processo de Auditoria Concluído com Sucesso!", "verde")

        linhas = []
        for cnpj, cont in relatorio_contagem.items():
            resumo = f"CNPJ {cnpj}: {cont['BAIXADOS']} arquivo(s) salvos."
            if cont['ERR'] > 0:
                resumo += f" (Falha em {cont['ERR']} link(s) na CVM)."
            linhas.append(resumo)

        messagebox.showinfo(
            "Relatório Final",
            f"Extração de {tipo_doc} finalizada!\n\nRESUMO:\n" + "\n".join(linhas)
        )


if __name__ == "__main__":
    root = tk.Tk()
    app = ExtratorCVMApp(root)
    root.mainloop()
