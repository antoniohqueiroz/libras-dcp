#!/usr/bin/env python3
"""Interface (Tkinter) do conversor Libras para DCP. O trabalho pesado fica em libras_dcp.py;
o player fica em reprodutor.py; os textos em inglês ficam em idiomas.py."""

import json
import os
import queue
import re
import struct
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import colorchooser, filedialog, messagebox, ttk

import idiomas
import libras_dcp as motor
import reprodutor as rp
from idiomas import t

VERMELHO = "#B70003"
VERMELHO_ESCURO = "#8A0002"
# paleta do tema (escuro, discreto; o vermelho fica só no botão principal e na barra de progresso)
FUNDO = "#1B1C20"
PAINEL = "#22242A"
CAMPO = "#2B2E35"
BORDA = "#3A3D46"
TEXTO = "#E8E8EA"
SUTIL = "#9AA0A8"
APAGADO = "#62666E"
BOTAO = "#30333B"
BOTAO_ATIVO = "#3C404A"
VERDE = "#6CC27A"
AMBAR = "#E2AE52"
ERRO_COR = "#FF7A70"
PASTA_APP = os.path.dirname(os.path.abspath(__file__))
TITULO = "Libras para DCP — Setup Filmes"
ARQ_CONFIG = os.path.join(PASTA_APP, "libras_dcp_config.json")
URL_PROJETO = "https://github.com/antoniohqueiroz/libras-dcp"
URL_DOC13 = "https://files.isdcf.com/papers/ISDCF-Doc13-Sign-Language-Video-Encoding-for-Digital-Cinema.pdf"
CORES_HEX = {"preto": "#000000", "branco": "#FFFFFF", "cinza": "#808080",
             "black": "#000000", "white": "#FFFFFF", "gray": "#808080"}


def ler_config():
    try:
        with open(ARQ_CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def salvar_config(cfg):
    with open(ARQ_CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def abrir_no_sistema(caminho):
    if os.name == "nt":
        os.startfile(caminho)  # noqa: pylint
    elif sys.platform == "darwin":
        subprocess.Popen(["open", caminho])
    else:
        subprocess.Popen(["xdg-open", caminho])


def cor_hex(cor):
    c = (cor or "").strip()
    if c.lower() in CORES_HEX:
        return CORES_HEX[c.lower()]
    return c.upper() if re.fullmatch(r"#[0-9a-fA-F]{6}", c) else None


def manual():
    c = os.path.join(os.path.dirname(PASTA_APP), "Manual de uso.pdf")
    return c if os.path.isfile(c) else None


def fonte_disponivel(raiz, nomes, padrao):
    from tkinter import font as tkfont
    disponiveis = set(tkfont.families(raiz))
    return next((n for n in nomes if n in disponiveis), padrao)


def aplicar_tema(raiz):
    """Tema escuro próprio sobre o 'clam' do ttk. Devolve (fonte, fonte_mono)."""
    f = fonte_disponivel(raiz, ("Segoe UI", "Inter", "Helvetica Neue", "DejaVu Sans"), "TkDefaultFont")
    fm = fonte_disponivel(raiz, ("Cascadia Mono", "Consolas", "DejaVu Sans Mono"), "TkFixedFont")
    fs = fonte_disponivel(raiz, ("Segoe UI Symbol", "DejaVu Sans"), f)
    raiz.configure(bg=FUNDO)
    st = ttk.Style(raiz)
    st.theme_use("clam")
    st.configure(".", background=FUNDO, foreground=TEXTO, fieldbackground=CAMPO, bordercolor=BORDA,
                 lightcolor=FUNDO, darkcolor=FUNDO, troughcolor=CAMPO, focuscolor=BORDA,
                 selectbackground="#4A4E59", selectforeground=TEXTO, insertcolor=TEXTO, font=(f, 10))
    st.configure("TFrame", background=FUNDO)
    st.configure("Painel.TFrame", background=PAINEL)
    st.configure("TLabel", background=FUNDO, foreground=TEXTO)
    st.configure("Painel.TLabel", background=PAINEL)
    st.configure("Sutil.TLabel", background=PAINEL, foreground=SUTIL)
    st.configure("SutilFundo.TLabel", background=FUNDO, foreground=SUTIL)
    st.configure("Titulo.TLabel", background=FUNDO, foreground=TEXTO, font=(f, 15, "bold"))
    st.configure("Veredito.TLabel", background=PAINEL, font=(f, 10, "bold"))
    st.configure("TButton", background=BOTAO, foreground=TEXTO, bordercolor=BORDA, lightcolor=BOTAO,
                 darkcolor=BOTAO, relief="flat", padding=(12, 6))
    st.map("TButton", background=[("disabled", PAINEL), ("pressed", BORDA), ("active", BOTAO_ATIVO)],
           lightcolor=[("active", BOTAO_ATIVO)], darkcolor=[("active", BOTAO_ATIVO)],
           foreground=[("disabled", APAGADO)])
    st.configure("Player.TButton", padding=(4, 3), font=(fs, 11))
    st.configure("Pequeno.TButton", padding=(8, 3))
    for w in ("TEntry", "TSpinbox", "TCombobox"):
        st.configure(w, fieldbackground=CAMPO, foreground=TEXTO, bordercolor=BORDA, lightcolor=CAMPO,
                     darkcolor=CAMPO, insertcolor=TEXTO, arrowcolor=TEXTO, background=BOTAO, padding=5)
        st.map(w, fieldbackground=[("disabled", PAINEL), ("readonly", CAMPO)], foreground=[("disabled", APAGADO)],
               bordercolor=[("focus", SUTIL)], lightcolor=[("focus", CAMPO)], darkcolor=[("focus", CAMPO)])
    for w in ("TRadiobutton", "TCheckbutton"):
        st.configure(w, background=PAINEL, foreground=TEXTO, indicatorbackground=CAMPO, indicatorforeground=TEXTO,
                     upperbordercolor=APAGADO, lowerbordercolor=APAGADO, padding=(2, 3))
        st.map(w, background=[("active", PAINEL)], foreground=[("disabled", APAGADO)],
               indicatorbackground=[("selected", VERMELHO), ("disabled", PAINEL)])
    st.configure("TNotebook", background=FUNDO, bordercolor=FUNDO, lightcolor=FUNDO, darkcolor=FUNDO,
                 tabmargins=(0, 0, 0, 0))
    st.configure("TNotebook.Tab", background=FUNDO, foreground=SUTIL, bordercolor=FUNDO, lightcolor=FUNDO,
                 darkcolor=FUNDO, padding=(18, 9), font=(f, 10))
    st.map("TNotebook.Tab", background=[("selected", PAINEL), ("active", "#1F2126")],
           foreground=[("selected", TEXTO)], lightcolor=[("selected", PAINEL)], darkcolor=[("selected", PAINEL)],
           bordercolor=[("selected", PAINEL)], padding=[("selected", (18, 9))])
    st.configure("Horizontal.TProgressbar", background=VERMELHO, troughcolor=CAMPO, bordercolor=CAMPO,
                 lightcolor=VERMELHO, darkcolor=VERMELHO, thickness=8)
    st.configure("Vertical.TScrollbar", background=BOTAO, troughcolor=CAMPO, bordercolor=CAMPO,
                 lightcolor=BOTAO, darkcolor=BOTAO, arrowcolor=SUTIL, relief="flat")
    st.map("Vertical.TScrollbar", background=[("active", BOTAO_ATIVO)])
    st.configure("TLabelframe", background=PAINEL, bordercolor=BORDA, lightcolor=BORDA, darkcolor=BORDA,
                 relief="flat", borderwidth=1)
    st.configure("TLabelframe.Label", background=PAINEL, foreground=SUTIL, font=(f, 9, "bold"))
    raiz.option_add("*TCombobox*Listbox.background", CAMPO)
    raiz.option_add("*TCombobox*Listbox.foreground", TEXTO)
    raiz.option_add("*TCombobox*Listbox.selectBackground", "#4A4E59")
    raiz.option_add("*TCombobox*Listbox.selectForeground", TEXTO)
    return f, fm


def aplicar_icone(janela):
    try:
        if os.name == "nt" and os.path.isfile(os.path.join(PASTA_APP, "icone.ico")):
            janela.iconbitmap(os.path.join(PASTA_APP, "icone.ico"))
        else:
            janela._icone = tk.PhotoImage(file=os.path.join(PASTA_APP, "icone.png"))
            janela.iconphoto(True, janela._icone)
    except tk.TclError:
        pass  # sem ícone o programa funciona igual


def barra_titulo_escura(janela):
    """Windows 10/11: barra de título escura, combinando com o tema."""
    if os.name != "nt":
        return
    try:
        import ctypes
        janela.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(janela.winfo_id())
        valor = ctypes.c_int(1)
        for atributo in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (20; 19 em builds antigas do Windows 10)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, atributo, ctypes.byref(valor), 4) == 0:
                break
    except (AttributeError, OSError):
        pass


def caixa_log(pai, altura, fonte):
    """Área de log com barra de rolagem no tema. Devolve (moldura, texto)."""
    m = tk.Frame(pai, bg=BORDA, bd=0, highlightthickness=0)
    tx = tk.Text(m, height=altura, width=40, wrap="word", state="disabled", font=(fonte, 9), bg="#15161A",
                 fg="#C9CCD1", insertbackground=TEXTO, selectbackground="#4A4E59", relief="flat", bd=0, padx=10,
                 pady=8, highlightthickness=0)
    sb = ttk.Scrollbar(m, orient="vertical", command=tx.yview)
    tx.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y", padx=(0, 1), pady=1)
    tx.pack(side="left", fill="both", expand=True, padx=(1, 0), pady=1)
    return m, tx


def cor_veredito(v):
    return VERDE if v.startswith("APROVADO:") else (ERRO_COR if v.startswith("REPROVADO") else AMBAR)


class App:
    def __init__(self, raiz):
        self.raiz = raiz
        self.fonte, self.mono = aplicar_tema(raiz)
        aplicar_icone(raiz)
        self.cfg = ler_config()
        idiomas.definir(self.cfg.get("idioma", "pt"))
        self.fila = queue.Queue()
        self.tarefa = None
        self.tipo_tarefa = None
        self.ocupado = False
        self.relatorio = None
        self.trabalho = None
        self.info_entrada = None
        self.fonte_conv = None
        self.fonte_conf = None
        self.veredito_conv = None
        self.veredito_conf = None
        self.enq = dict(motor.ENQ_PADRAO)
        self.enq_desenhado = None
        self.arraste = None
        self.id_previa = None
        self.sincronizando = False
        raiz.title(TITULO)
        escala = max(1.0, raiz.winfo_fpixels("1i") / 96.0)  # telas com escala acima de 100%
        raiz.minsize(int(980 * escala), int(840 * escala))
        raiz.protocol("WM_DELETE_WINDOW", self.fechar)
        self.criar_variaveis()
        self.montar()
        raiz.bind("<KeyPress>", self.tecla)
        raiz.bind("<Control-o>", lambda e: self.menu_abrir_video())
        raiz.bind("<Control-O>", lambda e: self.menu_abrir_wav())
        self.raiz.after(100, self.processar_fila)

    # ------------------------------------------------------------ estado (sobrevive à troca de idioma)
    def criar_variaveis(self):
        self.v_entrada = tk.StringVar()
        self.v_pasta = tk.StringVar()
        self.v_nome = tk.StringVar()
        self.v_qual = tk.StringVar(value="boa")
        self.v_taxa = tk.StringVar(value=str(motor.TAXA_PADRAO))
        self.v_cor = tk.StringVar(value=t("preto"))
        self.v_frames = tk.StringVar()
        self.v_manter = tk.BooleanVar(value=False)
        self.v_sobrescrever = tk.BooleanVar(value=False)
        self.v_pct = tk.StringVar(value="")
        self.v_zoom = tk.StringVar(value="100")
        self.v_wav = tk.StringVar()
        self.v_frames_conf = tk.StringVar()
        self.v_formato = tk.StringVar(value="mp4")
        self.v_idioma = tk.StringVar(value=idiomas.IDIOMA)
        self.v_cor.trace_add("write", lambda *a: self.cor_mudou())
        self.v_zoom.trace_add("write", lambda *a: self.zoom_digitado())

    # ------------------------------------------------------------ montagem
    def montar(self):
        self.campos = []
        self.montar_menu()
        topo = ttk.Frame(self.raiz, padding=(22, 14, 22, 6))
        topo.pack(fill="x")
        ttk.Label(topo, text="Libras para DCP", style="Titulo.TLabel").pack(side="left")
        ttk.Label(topo, text=t("Vídeo de Libras para o WAV do canal 15 (ISDCF Doc13)"),
                  style="SutilFundo.TLabel").pack(side="left", padx=(14, 0), pady=(6, 0))

        self.abas = ttk.Notebook(self.raiz)
        self.abas.pack(fill="both", expand=True, padx=22, pady=(6, 22))
        self.aba_conv = ttk.Frame(self.abas, padding=18, style="Painel.TFrame")
        self.aba_conf = ttk.Frame(self.abas, padding=18, style="Painel.TFrame")
        self.abas.add(self.aba_conv, text=t("Converter"))
        self.abas.add(self.aba_conf, text=t("Conferir e assistir"))
        self.montar_converter(self.aba_conv)
        self.montar_conferir(self.aba_conf)
        self.caixa_atual = self.log_conv
        barra_titulo_escura(self.raiz)

    def montar_menu(self):
        m = tk.Menu(self.raiz)
        arq = tk.Menu(m, tearoff=0)
        arq.add_command(label=t("Abrir vídeo para converter..."), accelerator="Ctrl+O", command=self.menu_abrir_video)
        arq.add_command(label=t("Abrir WAV para conferir..."), accelerator="Ctrl+Shift+O", command=self.menu_abrir_wav)
        arq.add_separator()
        arq.add_command(label=t("Sair"), accelerator="Alt+F4", command=self.fechar)
        m.add_cascade(label=t("Arquivo"), menu=arq)
        cfg = tk.Menu(m, tearoff=0)
        cfg.add_command(label=t("Pasta do ffmpeg..."), command=self.dialogo_config)
        idi = tk.Menu(cfg, tearoff=0)
        for cod, nome in idiomas.IDIOMAS.items():
            idi.add_radiobutton(label=nome, value=cod, variable=self.v_idioma, command=lambda c=cod: self.mudar_idioma(c))
        cfg.add_cascade(label="Idioma / Language", menu=idi)
        m.add_cascade(label=t("Configurações"), menu=cfg)
        aj = tk.Menu(m, tearoff=0)
        if manual():
            aj.add_command(label=t("Manual de uso"), command=lambda: abrir_no_sistema(manual()))
        aj.add_command(label=t("Atalhos do player"), command=self.dialogo_atalhos)
        aj.add_separator()
        aj.add_command(label=t("Norma ISDCF Doc13 (site)"), command=lambda: webbrowser.open(URL_DOC13))
        aj.add_command(label=t("Página do projeto no GitHub"), command=lambda: webbrowser.open(URL_PROJETO))
        aj.add_separator()
        aj.add_command(label=t("Sobre o Libras para DCP"), command=self.dialogo_sobre)
        m.add_cascade(label=t("Ajuda"), menu=aj)
        self.raiz.configure(menu=m)
        self.menu = m

    def _linha_arquivo(self, pai, linha, rotulo, var, comando, sufixo=None):
        ttk.Label(pai, style="Painel.TLabel", text=rotulo).grid(row=linha, column=0, columnspan=2, sticky="w")
        e = ttk.Entry(pai, textvariable=var)
        e.grid(row=linha + 1, column=0, sticky="ew", pady=(2, 8))
        if comando:
            b = ttk.Button(pai, text=t("Escolher..."), command=comando)
            b.grid(row=linha + 1, column=1, padx=(6, 0), pady=(2, 8), sticky="ew")
            self.campos.append(b)
        else:
            ttk.Label(pai, style="Painel.TLabel", text=sufixo).grid(row=linha + 1, column=1, sticky="w", padx=(6, 0))
        self.campos.append(e)
        return e

    def montar_converter(self, f):
        f.columnconfigure(1, weight=1)
        f.rowconfigure(0, weight=1)
        # ---- esquerda: prévia do enquadramento
        esq = ttk.Frame(f, style="Painel.TFrame")
        esq.grid(row=0, column=0, sticky="n", padx=(0, 20))
        self.player_conv = rp.Reprodutor(esq, self.fonte, self.mono, cor_hex(self.v_cor.get()) or "#000000",
                                         ao_desenhar=self.quadro_desenhado)
        self.player_conv.pack()
        self.player_conv.limpar(t("Escolha o vídeo de entrada para ver a prévia do enquadramento."))
        tela = self.player_conv.tela
        tela.bind("<ButtonPress-1>", self.enq_inicio)
        tela.bind("<B1-Motion>", self.enq_mover)
        tela.bind("<ButtonRelease-1>", self.enq_fim)
        tela.bind("<MouseWheel>", self.enq_roda)
        tela.bind("<Button-4>", lambda e: self.enq_roda(e, 1))
        tela.bind("<Button-5>", lambda e: self.enq_roda(e, -1))

        enq = ttk.LabelFrame(esq, text=t("Enquadramento"), padding=(12, 8, 12, 10))
        enq.pack(fill="x", pady=(12, 0))
        lin = ttk.Frame(enq, style="Painel.TFrame")
        lin.pack(fill="x")
        ttk.Label(lin, style="Painel.TLabel", text=t("Zoom")).pack(side="left")
        sp = ttk.Spinbox(lin, from_=int(motor.ZOOM_MIN * 100), to=int(motor.ZOOM_MAX * 100), increment=5, width=5,
                         textvariable=self.v_zoom)
        sp.pack(side="left", padx=(6, 2))
        ttk.Label(lin, style="Painel.TLabel", text="%").pack(side="left")
        b3 = ttk.Button(lin, text=t("Centralizar"), style="Pequeno.TButton", command=self.enq_centralizar)
        b2 = ttk.Button(lin, text=t("Preencher"), style="Pequeno.TButton", command=self.enq_preencher)
        b1 = ttk.Button(lin, text=t("Caber"), style="Pequeno.TButton", command=self.enq_caber)
        for b in (b3, b2, b1):
            b.pack(side="right", padx=(4, 0))
        rp.Dica(b1, t("Imagem inteira dentro do quadro, com faixas onde sobrar"), self.fonte)
        rp.Dica(b2, t("Cobre o quadro todo, sem faixas (recorta o que passar)"), self.fonte)
        rp.Dica(b3, t("Volta a imagem para o centro"), self.fonte)
        self.v_pos = tk.StringVar()
        ttk.Label(enq, textvariable=self.v_pos, style="Sutil.TLabel").pack(anchor="w", pady=(8, 0))
        ttk.Label(enq, style="Sutil.TLabel", wraplength=rp.LARG_TELA,
                  text=t("Arraste a imagem para reposicionar. Roda do mouse: zoom.")).pack(anchor="w")
        self.campos_enq = [sp, b1, b2, b3]
        self.mostrar_posicao()

        # ---- direita: arquivos, opções, conversão
        d = ttk.Frame(f, style="Painel.TFrame")
        d.grid(row=0, column=1, sticky="nsew")
        d.columnconfigure(0, weight=1)
        e = self._linha_arquivo(d, 0, t("Vídeo de entrada"), self.v_entrada, self.escolher_entrada)
        e.bind("<Return>", lambda ev: self.carregar_entrada(self.v_entrada.get().strip()))
        self.v_info = tk.StringVar(value=self.texto_info())
        ttk.Label(d, textvariable=self.v_info, style="Sutil.TLabel", wraplength=420).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(0, 8))
        self._linha_arquivo(d, 3, t("Pasta de saída"), self.v_pasta, self.escolher_pasta)
        self._linha_arquivo(d, 5, t("Nome do arquivo"), self.v_nome, None, ".wav")

        op = ttk.LabelFrame(d, text=t("Opções"), padding=(12, 8, 12, 10))
        op.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(4, 12))
        op.columnconfigure(2, weight=1)
        ttk.Label(op, style="Painel.TLabel", text=t("Qualidade")).grid(row=0, column=0, sticky="w")
        r1 = ttk.Radiobutton(op, text=t("Boa (mais lenta)"), value="boa", variable=self.v_qual)
        r2 = ttk.Radiobutton(op, text=t("Rápida (igual ao script ISDCF)"), value="rapida", variable=self.v_qual)
        r1.grid(row=0, column=1, columnspan=2, sticky="w", padx=6)
        r2.grid(row=1, column=1, columnspan=2, sticky="w", padx=6)
        ttk.Label(op, style="Painel.TLabel", text=t("Taxa de bits")).grid(row=2, column=0, sticky="w", pady=4)
        sp2 = ttk.Spinbox(op, from_=50, to=motor.TAXA_MAX, increment=8, width=6, textvariable=self.v_taxa)
        sp2.grid(row=2, column=1, sticky="w", padx=6)
        ttk.Label(op, style="Sutil.TLabel", text=t("kb/s (padrão {p}, máx. {m})", p=motor.TAXA_PADRAO,
                                                   m=motor.TAXA_MAX)).grid(row=2, column=2, sticky="w")
        ttk.Label(op, style="Painel.TLabel", text=t("Cor das faixas")).grid(row=3, column=0, sticky="w", pady=4)
        cb = ttk.Combobox(op, textvariable=self.v_cor, values=[t("preto"), t("branco"), t("cinza")], width=9)
        cb.grid(row=3, column=1, sticky="w", padx=6)
        bc = ttk.Button(op, text=t("Outra cor..."), style="Pequeno.TButton", command=self.escolher_cor)
        bc.grid(row=3, column=2, sticky="w")
        ttk.Label(op, style="Painel.TLabel", text=t("Frames do filme")).grid(row=4, column=0, sticky="w", pady=4)
        ef = ttk.Entry(op, textvariable=self.v_frames, width=12)
        ef.grid(row=4, column=1, sticky="w", padx=6)
        ttk.Label(op, style="Sutil.TLabel", text=t("opcional, para conferir a duração")).grid(row=4, column=2, sticky="w")
        ttk.Label(op, style="Sutil.TLabel", text=t("frames ou HH:MM:SS:FF a 24 fps")).grid(
            row=5, column=1, columnspan=2, sticky="w", padx=6)
        c1 = ttk.Checkbutton(op, text=t("Manter arquivos temporários"), variable=self.v_manter)
        c2 = ttk.Checkbutton(op, text=t("Sobrescrever WAV existente"), variable=self.v_sobrescrever)
        c1.grid(row=6, column=0, columnspan=3, sticky="w", pady=(6, 0))
        c2.grid(row=7, column=0, columnspan=3, sticky="w")
        self.campos += [r1, r2, sp2, cb, bc, ef, c1, c2]

        bts = ttk.Frame(d, style="Painel.TFrame")
        bts.grid(row=8, column=0, columnspan=2, sticky="ew")
        self.bt_converter = tk.Button(bts, text=t("Converter"), command=self.iniciar_conversao, bg=VERMELHO,
                                      fg="white", activebackground=VERMELHO_ESCURO, activeforeground="white",
                                      relief="flat", bd=0, highlightthickness=0, disabledforeground="#D9A0A1",
                                      padx=26, pady=7, font=(self.fonte, 10, "bold"), cursor="hand2")
        self.bt_converter.pack(side="left")
        self.bt_cancelar = ttk.Button(bts, text=t("Cancelar"), command=self.cancelar, state="disabled")
        self.bt_cancelar.pack(side="left", padx=8)
        ttk.Label(bts, style="Painel.TLabel", textvariable=self.v_pct).pack(side="right")
        self.barra = ttk.Progressbar(d, maximum=100)
        self.barra.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(10, 10))

        moldura, self.log_conv = caixa_log(d, 6, self.mono)
        moldura.grid(row=10, column=0, columnspan=2, sticky="nsew")
        d.rowconfigure(10, weight=1)

        fim = ttk.Frame(d, style="Painel.TFrame")
        fim.grid(row=11, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.lb_veredito = ttk.Label(fim, style="Veredito.TLabel", wraplength=420)
        self.lb_veredito.pack(side="top", anchor="w")
        self.bt_pasta = ttk.Button(fim, text=t("Abrir pasta"), state="disabled",
                                   command=lambda: abrir_no_sistema(os.path.dirname(self.relatorio)))
        self.bt_pasta.pack(side="right", pady=(6, 0))
        self.bt_relatorio = ttk.Button(fim, text=t("Abrir relatório"), state="disabled",
                                       command=lambda: abrir_no_sistema(self.relatorio))
        self.bt_relatorio.pack(side="right", padx=6, pady=(6, 0))

    def montar_conferir(self, f):
        f.columnconfigure(1, weight=1)
        f.rowconfigure(0, weight=1)
        esq = ttk.Frame(f, style="Painel.TFrame")
        esq.grid(row=0, column=0, sticky="n", padx=(0, 20))
        self.player_conf = rp.Reprodutor(esq, self.fonte, self.mono)
        self.player_conf.pack()
        self.player_conf.limpar(t("Escolha um WAV do canal 15 para assistir ao vídeo que está dentro dele."))

        d = ttk.Frame(f, style="Painel.TFrame")
        d.grid(row=0, column=1, sticky="nsew")
        d.columnconfigure(0, weight=1)
        self._linha_arquivo(d, 0, t("Arquivo WAV do canal 15"), self.v_wav, self.escolher_wav)

        cf = ttk.LabelFrame(d, text=t("Conferência"), padding=(12, 8, 12, 10))
        cf.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(4, 12))
        cf.columnconfigure(1, weight=1)
        cf.rowconfigure(3, weight=1)
        d.rowconfigure(2, weight=1)
        ttk.Label(cf, style="Painel.TLabel", text=t("Frames do filme")).grid(row=0, column=0, sticky="w")
        ef = ttk.Entry(cf, textvariable=self.v_frames_conf, width=12)
        ef.grid(row=0, column=1, sticky="w", padx=6)
        ttk.Label(cf, style="Sutil.TLabel", text=t("opcional: frames ou HH:MM:SS:FF a 24 fps")).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(2, 8))
        b1 = ttk.Button(cf, text=t("Conferir"), command=self.conferir)
        b1.grid(row=0, column=2, sticky="e")
        Dica = rp.Dica
        Dica(b1, t("Confere formato, cabeçalhos, frames e quadros-chave do WAV"), self.fonte)
        self.lb_veredito_conf = ttk.Label(cf, style="Veredito.TLabel", wraplength=400)
        self.lb_veredito_conf.grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 6))
        moldura, self.log_conf = caixa_log(cf, 8, self.mono)
        moldura.grid(row=3, column=0, columnspan=3, sticky="nsew")

        ex = ttk.LabelFrame(d, text=t("Exportar vídeo"), padding=(12, 8, 12, 10))
        ex.grid(row=3, column=0, columnspan=2, sticky="ew")
        ex.columnconfigure(0, weight=1)
        r1 = ttk.Radiobutton(ex, text=t("MP4 (H.264): abre em qualquer player, bom para aprovação"),
                             value="mp4", variable=self.v_formato)
        r2 = ttk.Radiobutton(ex, text=t("WebM (VP9): o vídeo original do WAV, sem recodificar"),
                             value="webm", variable=self.v_formato)
        r1.grid(row=0, column=0, columnspan=2, sticky="w")
        r2.grid(row=1, column=0, columnspan=2, sticky="w")
        lin = ttk.Frame(ex, style="Painel.TFrame")
        lin.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        b2 = ttk.Button(lin, text=t("Exportar..."), command=self.exportar)
        b2.pack(side="left")
        self.bt_cancelar_exp = ttk.Button(lin, text=t("Cancelar"), command=self.cancelar, state="disabled")
        self.bt_cancelar_exp.pack(side="left", padx=8)
        self.barra_exp = ttk.Progressbar(lin, maximum=100)
        self.barra_exp.pack(side="left", fill="x", expand=True, padx=(4, 0))
        self.campos += [ef, b1, r1, r2, b2]

    # ------------------------------------------------------------ menu e diálogos
    def menu_abrir_video(self):
        if not self.ocupado:
            self.abas.select(0)
            self.escolher_entrada()

    def menu_abrir_wav(self):
        if not self.ocupado:
            self.abas.select(1)
            self.escolher_wav()

    def mudar_idioma(self, cod):
        if cod == idiomas.IDIOMA:
            return
        if self.ocupado:
            self.v_idioma.set(idiomas.IDIOMA)
            messagebox.showinfo(TITULO, t("Espere a tarefa atual terminar para trocar o idioma."), parent=self.raiz)
            return
        self.cfg["idioma"] = cod
        try:
            salvar_config(self.cfg)
        except OSError:
            pass
        cor = self.v_cor.get()
        aba = self.abas.index("current")
        logs = (self.log_conv.get("1.0", "end-1c"), self.log_conf.get("1.0", "end-1c"))
        pos = (self.player_conv.atual, self.player_conf.atual)
        estados = (str(self.bt_relatorio["state"]),)
        idiomas.definir(cod)
        nomes = {"preto": t("preto"), "branco": t("branco"), "cinza": t("cinza"),
                 "black": t("preto"), "white": t("branco"), "gray": t("cinza")}
        for w in self.raiz.winfo_children():
            w.destroy()
        self.montar()
        self.v_cor.set(nomes.get(cor, cor))
        self.abas.select(aba)
        for caixa, texto in zip((self.log_conv, self.log_conf), logs):
            if texto:
                self.escrever(caixa, texto)
        if self.fonte_conv:
            self.player_conv.definir_fonte(self.fonte_conv, pos[0])
        if self.fonte_conf:
            self.player_conf.definir_fonte(self.fonte_conf, pos[1])
        self.mostrar_veredito(self.lb_veredito, self.veredito_conv)
        self.mostrar_veredito(self.lb_veredito_conf, self.veredito_conf)
        if estados[0] == "normal":
            self.bt_relatorio.configure(state="normal")
            self.bt_pasta.configure(state="normal")

    def dialogo_atalhos(self):
        messagebox.showinfo(TITULO, t("Atalhos do player (com o vídeo na tela):\n\n"
                                      "Espaço: reproduzir / pausar\n"
                                      "← / →: quadro anterior / próximo\n"
                                      "Shift + ← / →: voltar / avançar 1 segundo\n"
                                      "Home / End: início / fim\n\n"
                                      "Na linha do tempo, clique ou arraste para ir a qualquer ponto.\n"
                                      "Na prévia do enquadramento, arraste a imagem para reposicionar "
                                      "e use a roda do mouse para o zoom."), parent=self.raiz)

    def dialogo_sobre(self):
        messagebox.showinfo(TITULO, t("Libras para DCP {v}\n\n"
                                      "Converte o vídeo de Libras no WAV do canal 15 do DCP (ISDCF Doc13).\n\n"
                                      "Setup Filmes, Goiânia (GO).\n"
                                      "Licença GNU GPL v3.0. Baseado no script de referência da ISDCF "
                                      "(Mike Radford, 2017).\n\n{url}", v=motor.VERSAO, url=URL_PROJETO),
                            parent=self.raiz)

    def dialogo_config(self):
        d = tk.Toplevel(self.raiz)
        d.title(t("Configurações"))
        d.transient(self.raiz)
        d.resizable(False, False)
        d.configure(bg=FUNDO)
        if os.name == "nt":
            aplicar_icone(d)
        fr = ttk.Frame(d, padding=20)
        fr.pack(fill="both")
        v = tk.StringVar(value=self.cfg.get("pasta_ffmpeg", ""))
        st = tk.StringVar()
        ttk.Label(fr, text=t("Pasta do ffmpeg (vazio = automático: ao lado do programa ou no PATH)")).grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Entry(fr, textvariable=v, width=60).grid(row=1, column=0, columnspan=2, sticky="ew", pady=4)

        def escolher():
            c = filedialog.askdirectory(parent=d, title=t("Pasta do ffmpeg"))
            if c:
                v.set(os.path.normpath(c))
        ttk.Button(fr, text=t("Escolher..."), command=escolher).grid(row=1, column=2, padx=4)
        ttk.Label(fr, textvariable=st, style="SutilFundo.TLabel", wraplength=480).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=4)

        def testar():
            try:
                fe = motor.localizar_ferramentas(v.get().strip() or None)
                h264 = t("sim") if motor.tem_codificador(fe, "libx264") else t("não (exportar MP4 não vai funcionar)")
                st.set(f"ffmpeg {motor.versao_ffmpeg(fe)}\n{fe['ffmpeg']}\n" + t("H.264 (libx264): {r}", r=h264))
            except motor.ErroLibras as e:
                st.set(str(e))

        def salvar():
            self.cfg["pasta_ffmpeg"] = v.get().strip()
            try:
                salvar_config(self.cfg)
            except OSError as e:
                messagebox.showerror(TITULO, t("Não foi possível salvar as configurações:\n{e}", e=e), parent=d)
                return
            d.destroy()

        bts = ttk.Frame(fr)
        bts.grid(row=3, column=0, columnspan=3, sticky="e", pady=(8, 0))
        ttk.Button(bts, text=t("Testar"), command=testar).pack(side="left", padx=4)
        ttk.Button(bts, text=t("Automático"), command=lambda: (v.set(""), testar())).pack(side="left", padx=4)
        ttk.Button(bts, text=t("Salvar"), command=salvar).pack(side="left", padx=4)
        ttk.Button(bts, text=t("Fechar"), command=d.destroy).pack(side="left", padx=4)
        testar()
        barra_titulo_escura(d)
        d.grab_set()

    # ------------------------------------------------------------ utilidades
    def escrever(self, caixa, texto, limpar=False):
        caixa.configure(state="normal")
        if limpar:
            caixa.delete("1.0", "end")
        if texto:
            caixa.insert("end", texto + "\n")
        caixa.see("end")
        caixa.configure(state="disabled")

    def mostrar_veredito(self, rotulo, v):
        rotulo.configure(text=t(v) if v else "", foreground=cor_veredito(v) if v else TEXTO)

    def ferramentas(self):
        return motor.localizar_ferramentas(self.cfg.get("pasta_ffmpeg") or None)

    def travar(self, sim, tipo=None):
        self.ocupado = sim
        self.tipo_tarefa = tipo if sim else None
        estado = "disabled" if sim else "normal"
        for w in self.campos + self.campos_enq:
            try:
                w.configure(state=estado)
            except tk.TclError:
                pass
        self.bt_converter.configure(state=estado)
        self.bt_cancelar.configure(state="normal" if sim and tipo == "conv" else "disabled")
        self.bt_cancelar_exp.configure(state="normal" if sim and tipo == "exp" else "disabled")
        for i in range(self.menu.index("end") + 1):
            self.menu.entryconfigure(i, state=estado)

    def em_segundo_plano(self, func, *args):
        """Roda func numa thread; resultado/erro voltam pela fila."""
        def alvo():
            try:
                func(*args)
            except motor.Cancelado as e:
                self.fila.put(("cancelado", str(e)))
            except motor.ErroLibras as e:
                self.fila.put(("erro", str(e)))
            except Exception as e:  # erro inesperado: mostra em vez de travar a interface
                self.fila.put(("erro", f"{type(e).__name__}: {e}"))
        self.trabalho = threading.Thread(target=alvo, daemon=True)
        self.trabalho.start()

    def processar_fila(self):
        try:
            while True:
                msg = self.fila.get_nowait()
                tipo = msg[0]
                if tipo == "log":
                    self.escrever(self.log_conv, msg[1])
                elif tipo == "prog":
                    self.barra["value"] = msg[1]
                    self.v_pct.set(f"{msg[1]:.0f}%  {msg[2]}")
                elif tipo == "video":
                    self.video_carregado(*msg[1:])
                elif tipo == "fim":
                    self.fim_conversao(msg[1])
                elif tipo == "logconf":
                    self.escrever(self.log_conf, msg[1])
                elif tipo == "vered_conf":
                    self.veredito_conf = msg[1]
                    self.mostrar_veredito(self.lb_veredito_conf, msg[1])
                elif tipo == "wav":
                    self.wav_carregado(*msg[1:])
                elif tipo == "exp_prog":
                    self.barra_exp["value"] = msg[1]
                elif tipo == "livre":
                    self.tarefa = None
                    self.travar(False)
                    self.barra_exp["value"] = 0
                elif tipo in ("erro", "cancelado"):
                    self.tarefa = None
                    self.travar(False)
                    self.barra["value"] = 0
                    self.barra_exp["value"] = 0
                    self.v_pct.set("")
                    self.escrever(self.caixa_atual, (t("ERRO: {e}", e=msg[1]) if tipo == "erro" else msg[1]))
                    if tipo == "erro":
                        messagebox.showerror(TITULO, msg[1], parent=self.raiz)
        except queue.Empty:
            pass
        self.raiz.after(100, self.processar_fila)

    def tecla(self, ev):
        try:
            foco = self.raiz.focus_get()
        except (KeyError, tk.TclError):
            foco = None
        if isinstance(foco, (tk.Entry, ttk.Entry, tk.Text, ttk.Button, tk.Button, ttk.Radiobutton, ttk.Checkbutton)):
            return None
        player = self.player_conv if self.abas.index("current") == 0 else self.player_conf
        return "break" if player.tecla(ev) else None

    # ------------------------------------------------------------ aba Converter
    def texto_info(self):
        i = self.info_entrada
        if not i:
            return t("Resolução: -    fps: -    Frames: -    Duração: -")
        return t("Resolução: {l}x{a}    fps: {fps:.3f}    Frames: {f}{est}    Duração: {tc} ({d:.2f} s)",
                 l=i["largura"], a=i["altura"], fps=float(i["fps"]), f=i["frames"],
                 est=t(" (estimado)") if i["frames_estimado"] else "",
                 tc=motor.tc(i["frames"], round(float(i["fps"]))), d=i["duracao"])

    def escolher_entrada(self):
        tipos = [(t("Vídeos"), "*.mov *.mp4 *.mxf *.mkv *.avi *.m4v *.webm"), (t("Todos os arquivos"), "*.*")]
        c = filedialog.askopenfilename(parent=self.raiz, title=t("Vídeo de Libras"), filetypes=tipos)
        if c:
            self.carregar_entrada(c)

    def carregar_entrada(self, c):
        if not c or not os.path.isfile(c):
            return
        c = os.path.normpath(c)
        self.v_entrada.set(c)
        self.v_pasta.set(os.path.dirname(c))
        self.v_nome.set(os.path.splitext(os.path.basename(c))[0] + motor.SUFIXO_SAIDA)
        self.info_entrada = None
        self.fonte_conv = None
        self.v_info.set(t("Lendo o arquivo..."))
        self.player_conv.limpar(t("Lendo o arquivo..."))

        def analisar():
            try:
                ferr = self.ferramentas()
                self.fila.put(("video", c, motor.analisar_video(c, ferr), ferr, None))
            except motor.ErroLibras as e:
                self.fila.put(("video", c, None, None, str(e)))
        threading.Thread(target=analisar, daemon=True).start()

    def video_carregado(self, c, info, ferr, erro):
        if c != self.v_entrada.get():
            return  # outro arquivo foi escolhido nesse meio-tempo
        if erro:
            self.v_info.set(t("Não foi possível ler: {e}", e=erro))
            self.player_conv.limpar(t("Não foi possível ler o vídeo."))
            return
        self.info_entrada = info
        self.v_info.set(self.texto_info())
        self.enq = dict(motor.ENQ_PADRAO)
        self.sincronizar_zoom()
        self.mostrar_posicao()
        self.fonte_conv = rp.FonteVideo(c, info, ferr, self.enq, self.cor_motor())
        self.player_conv.definir_fonte(self.fonte_conv)
        self.player_conv.tela.configure(cursor="fleur")
        self.player_conv.tela.focus_set()

    def escolher_pasta(self):
        c = filedialog.askdirectory(parent=self.raiz, title=t("Pasta de saída"), initialdir=self.v_pasta.get() or None)
        if c:
            self.v_pasta.set(os.path.normpath(c))

    def escolher_cor(self):
        _, hexa = colorchooser.askcolor(parent=self.raiz, title=t("Cor das faixas"))
        if hexa:
            self.v_cor.set(hexa.upper())

    def cor_motor(self):
        return self.v_cor.get().strip() or "preto"

    def cor_mudou(self):
        h = cor_hex(self.v_cor.get())
        if not h or not hasattr(self, "player_conv"):
            return
        self.player_conv.definir_cor_fundo(h)
        self.agendar_previa(150)

    # ---- enquadramento
    def mostrar_posicao(self):
        self.v_pos.set(t("Zoom {z:.0f}%   Posição {dx:+d}, {dy:+d} px", z=self.enq["zoom"] * 100,
                         dx=self.enq["dx"], dy=self.enq["dy"]))

    def sincronizar_zoom(self):
        self.sincronizando = True
        self.v_zoom.set(str(int(round(self.enq["zoom"] * 100))))
        self.sincronizando = False

    def definir_zoom(self, z):
        z = min(motor.ZOOM_MAX, max(motor.ZOOM_MIN, z))
        fator = z / self.enq["zoom"]
        self.enq.update(zoom=z, dx=int(round(self.enq["dx"] * fator)), dy=int(round(self.enq["dy"] * fator)))
        self.mostrar_posicao()
        self.agendar_previa(120)

    def zoom_digitado(self):
        if self.sincronizando:
            return
        try:
            z = int(self.v_zoom.get()) / 100.0
        except ValueError:
            return
        if motor.ZOOM_MIN <= z <= motor.ZOOM_MAX and abs(z - self.enq["zoom"]) > 1e-9:
            self.definir_zoom(z)

    def enq_caber(self):
        self.enq = dict(motor.ENQ_PADRAO)
        self.sincronizar_zoom()
        self.mostrar_posicao()
        self.agendar_previa(0)

    def enq_preencher(self):
        if not self.info_entrada:
            return
        self.enq = {"zoom": motor.zoom_preencher(self.info_entrada["largura"], self.info_entrada["altura"]),
                    "dx": 0, "dy": 0}
        self.sincronizar_zoom()
        self.mostrar_posicao()
        self.agendar_previa(0)

    def enq_centralizar(self):
        self.enq.update(dx=0, dy=0)
        self.mostrar_posicao()
        self.agendar_previa(0)

    def enq_inicio(self, ev):
        self.player_conv.tela.focus_set()
        if not self.fonte_conv or self.ocupado:
            return
        self.player_conv.pausar()
        self.arraste = (ev.x, ev.y, self.enq["dx"], self.enq["dy"])

    def enq_mover(self, ev):
        if not self.arraste:
            return
        x0, y0, dx0, dy0 = self.arraste
        self.enq["dx"] = int(round(dx0 + (ev.x - x0) / rp.ESCALA_TELA))
        self.enq["dy"] = int(round(dy0 + (ev.y - y0) / rp.ESCALA_TELA))
        self.mostrar_posicao()
        self.deslocar_previa()
        self.agendar_previa(150)

    def enq_fim(self, ev):
        if self.arraste:
            self.arraste = None
            self.agendar_previa(0)

    def enq_roda(self, ev, sentido=None):
        if not self.fonte_conv or self.ocupado:
            return
        s = sentido if sentido is not None else (1 if ev.delta > 0 else -1)
        self.definir_zoom(self.enq["zoom"] * (1.05 if s > 0 else 1 / 1.05))
        self.sincronizar_zoom()

    def deslocar_previa(self):
        d = self.enq_desenhado
        if d and abs(d["zoom"] - self.enq["zoom"]) < 1e-9:
            self.player_conv.mover_imagem((self.enq["dx"] - d["dx"]) * rp.ESCALA_TELA,
                                          (self.enq["dy"] - d["dy"]) * rp.ESCALA_TELA)

    def quadro_desenhado(self, meta):
        self.enq_desenhado = meta
        if self.arraste:
            self.deslocar_previa()

    def agendar_previa(self, ms):
        if self.id_previa:
            self.raiz.after_cancel(self.id_previa)
        self.id_previa = self.raiz.after(ms, self.aplicar_previa)

    def aplicar_previa(self):
        self.id_previa = None
        if self.fonte_conv:
            self.fonte_conv.ajustar(self.enq, self.cor_motor())
            self.player_conv.atualizar()

    # ---- conversão
    def iniciar_conversao(self):
        if self.ocupado:
            return
        entrada, pasta, nome = self.v_entrada.get().strip(), self.v_pasta.get().strip(), self.v_nome.get().strip()
        try:
            if not entrada or not os.path.isfile(entrada):
                raise motor.ErroLibras(t("Escolha o vídeo de entrada."))
            if not pasta or not os.path.isdir(pasta):
                raise motor.ErroLibras(t("Escolha uma pasta de saída que exista."))
            if not nome:
                raise motor.ErroLibras(t("Informe o nome do arquivo de saída."))
            try:
                taxa = int(self.v_taxa.get())
            except ValueError:
                raise motor.ErroLibras(t("A taxa de bits deve ser um número inteiro em kb/s."))
            if not 50 <= taxa <= motor.TAXA_MAX:
                raise motor.ErroLibras(t("A taxa de bits deve ficar entre 50 e {m} kb/s.", m=motor.TAXA_MAX))
            frames_filme = motor.ler_frames_filme(self.v_frames.get())
            if self.info_entrada:
                motor.filtro_enquadramento(self.info_entrada, self.cor_motor(), self.enq)
        except motor.ErroLibras as e:
            messagebox.showwarning(TITULO, str(e), parent=self.raiz)
            return
        if nome.lower().endswith(".wav"):
            nome = nome[:-4]
        saida = os.path.join(pasta, nome + ".wav")
        if os.path.exists(saida) and not self.v_sobrescrever.get():
            if not messagebox.askyesno(TITULO, t("O arquivo já existe:\n{c}\n\nSobrescrever?", c=saida), parent=self.raiz):
                return
            sobrescrever = True
        else:
            sobrescrever = self.v_sobrescrever.get()

        self.player_conv.pausar()
        self.caixa_atual = self.log_conv
        self.escrever(self.log_conv, "", limpar=True)
        self.veredito_conv = None
        self.mostrar_veredito(self.lb_veredito, None)
        self.bt_relatorio.configure(state="disabled")
        self.bt_pasta.configure(state="disabled")
        self.barra["value"] = 0
        self.tarefa = motor.Tarefa()
        self.travar(True, "conv")
        args = dict(entrada=entrada, saida=saida, qualidade=self.v_qual.get(), taxa=taxa, cor=self.cor_motor(),
                    frames_filme=frames_filme, manter_temporarios=self.v_manter.get(), sobrescrever=sobrescrever,
                    pasta_ffmpeg=self.cfg.get("pasta_ffmpeg") or None, tarefa=self.tarefa,
                    enquadramento=dict(self.enq),
                    progresso=lambda p, e: self.fila.put(("prog", p, e)),
                    log=lambda m: self.fila.put(("log", m)))
        self.em_segundo_plano(lambda: self.fila.put(("fim", motor.converter(**args))))

    def cancelar(self):
        if self.tarefa:
            self.escrever(self.caixa_atual, t("Cancelando..."))
            self.tarefa.cancelar()

    def fim_conversao(self, rel):
        self.tarefa = None
        self.travar(False)
        self.relatorio = rel["relatorio"]
        self.veredito_conv = rel["veredito"]
        self.mostrar_veredito(self.lb_veredito, rel["veredito"])
        self.escrever(self.log_conv, "\n" + "\n".join(motor._linhas_verificacoes(rel["conferencia"]["verificacoes"])))
        self.escrever(self.log_conv, "\n" + t("Relatório: {c}", c=self.relatorio))
        self.bt_relatorio.configure(state="normal")
        self.bt_pasta.configure(state="normal")
        if not self.v_wav.get():
            self.v_wav.set(rel["saida"])
            self.carregar_wav(rel["saida"])

    # ------------------------------------------------------------ aba Conferir
    def escolher_wav(self):
        c = filedialog.askopenfilename(parent=self.raiz, title=t("WAV do canal 15"),
                                       filetypes=[("WAV", "*.wav"), (t("Todos os arquivos"), "*.*")])
        if c:
            self.v_wav.set(os.path.normpath(c))
            self.carregar_wav(self.v_wav.get())

    def carregar_wav(self, w):
        self.fonte_conf = None
        self.veredito_conf = None
        self.mostrar_veredito(self.lb_veredito_conf, None)
        self.player_conf.limpar(t("Lendo o WAV..."))

        def ler():
            try:
                self.fila.put(("wav", w, rp.FonteWav(w, self.ferramentas()), None))
            except (motor.ErroLibras, OSError, struct.error) as e:
                self.fila.put(("wav", w, None, str(e)))
        threading.Thread(target=ler, daemon=True).start()

    def wav_carregado(self, w, fonte, erro):
        if w != self.v_wav.get():
            return
        if erro:
            self.player_conf.limpar(t("Não foi possível abrir o vídeo deste WAV:\n{e}", e=erro))
            return
        self.fonte_conf = fonte
        self.player_conf.definir_fonte(fonte)
        self.player_conf.tela.focus_set()

    def _wav_ok(self):
        w = self.v_wav.get().strip()
        if not w or not os.path.isfile(w):
            messagebox.showwarning(TITULO, t("Escolha um arquivo WAV."), parent=self.raiz)
            return None
        return w

    def conferir(self):
        w = self._wav_ok()
        if not w:
            return
        try:
            ff = motor.ler_frames_filme(self.v_frames_conf.get())
        except motor.ErroLibras as e:
            messagebox.showwarning(TITULO, str(e), parent=self.raiz)
            return
        self.caixa_atual = self.log_conf
        self.escrever(self.log_conf, "", limpar=True)
        self.veredito_conf = None
        self.mostrar_veredito(self.lb_veredito_conf, None)
        self.travar(True, "conf")

        def tarefa():
            r = motor.conferir(w, self.ferramentas(), frames_filme=ff, log=lambda m: self.fila.put(("logconf", m)))
            self.fila.put(("logconf", motor.texto_conferencia(r)))
            self.fila.put(("vered_conf", r["veredito"]))
            self.fila.put(("livre",))
        self.em_segundo_plano(tarefa)

    def exportar(self):
        w = self._wav_ok()
        if not w:
            return
        fmt = self.v_formato.get()
        tipos = [("MP4 (H.264)", "*.mp4")] if fmt == "mp4" else [("WebM (VP9)", "*.webm")]
        destino = filedialog.asksaveasfilename(parent=self.raiz, title=t("Salvar vídeo exportado"),
                                               defaultextension="." + fmt, initialdir=os.path.dirname(w),
                                               filetypes=tipos,
                                               initialfile=os.path.splitext(os.path.basename(w))[0] + "." + fmt)
        if not destino:
            return
        destino = os.path.normpath(destino)
        self.caixa_atual = self.log_conf
        self.barra_exp["value"] = 0
        if fmt == "mp4":
            self.tarefa = motor.Tarefa()
            self.travar(True, "exp")
            self.escrever(self.log_conf, t("Exportando MP4 (H.264)..."))
        else:
            self.travar(True, "conf")

        def tarefa():
            if fmt == "mp4":
                r = motor.exportar_mp4(w, destino, self.ferramentas(), sobrescrever=True, tarefa=self.tarefa,
                                       progresso=lambda p: self.fila.put(("exp_prog", p)))
            else:
                r = motor.extrair(w, destino, sobrescrever=True)
            self.fila.put(("logconf", motor.texto_exportacao(r)))
            self.fila.put(("livre",))
        self.em_segundo_plano(tarefa)

    # ------------------------------------------------------------ saída
    def fechar(self):
        if self.tarefa and self.ocupado:
            if not messagebox.askyesno(TITULO, t("Há uma tarefa em andamento. Cancelar e sair?"), parent=self.raiz):
                return
            self.tarefa.cancelar()
        self.player_conv.fechar()
        self.player_conf.fechar()
        self.esperar_e_sair()

    def esperar_e_sair(self):
        # espera a thread limpar temporários e o .parcial antes de fechar
        if self.trabalho and self.trabalho.is_alive():
            self.raiz.after(100, self.esperar_e_sair)
        else:
            self.raiz.destroy()


def preparar_windows():
    """Nitidez em telas com escala (DPI) e ícone próprio na barra de tarefas. Sem efeito fora do Windows."""
    if os.name != "nt":
        return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SetupFilmes.LibrasParaDCP")
    except (AttributeError, OSError):
        pass


def main(fechar_apos_ms=None):
    preparar_windows()
    raiz = tk.Tk()
    App(raiz)
    if fechar_apos_ms:
        raiz.after(fechar_apos_ms, raiz.destroy)
    raiz.mainloop()


if __name__ == "__main__":
    main()
