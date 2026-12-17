#!/usr/bin/env python3
"""Player de vídeo dentro da janela: Tkinter + ffmpeg por pipe. Só biblioteca padrão.

Duas fontes de imagem:
- FonteWav: o vídeo de Libras que está dentro do WAV do canal 15. Lê os blocos direto do WAV (cada bloco
  de 2 s se decodifica sozinho), então abre na hora e pula para qualquer ponto de um longa sem extrair nada.
- FonteVideo: o vídeo de origem, já com o enquadramento escolhido (zoom, posição, faixas) aplicado pelo
  mesmo filtro do ffmpeg que a conversão usa. O que aparece é o que vai para o WAV.

A tela mostra o quadro 480x640 a 75% (360x480).
"""

import os
import queue
import subprocess
import threading
import time
import tkinter as tk
from tkinter import ttk

import libras_dcp as motor
from idiomas import t

LARG_TELA, ALT_TELA = 360, 480
ESCALA_TELA = LARG_TELA / motor.LARGURA
TAM_QUADRO = LARG_TELA * ALT_TELA * 3
FIM = object()
CACHE_BLOCOS = 3

# cores (as mesmas do tema da interface)
PAINEL = "#22242A"
CAMPO = "#2B2E35"
BORDA = "#3A3D46"
TEXTO = "#E8E8EA"
SUTIL = "#9AA0A8"
TRILHA_FEITA = "#C9CCD1"


def _ppm(dados):
    return b"P6 %d %d 255\n" % (LARG_TELA, ALT_TELA) + dados


def _saida_rgb():
    return ["-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]


# ---------------------------------------------------------------- fontes

class FonteWav:
    """Vídeo VP9 guardado nos blocos de um WAV do canal 15."""

    def __init__(self, wav, ferr):
        self.wav, self.ferr = wav, ferr
        self.fps = float(motor.FPS)
        self.fps_tc = motor.FPS
        _, self.blocos = motor.indice_blocos(wav)
        if not any(self.blocos):
            raise motor.ErroLibras(t("Nenhum bloco de vídeo válido encontrado no WAV."))
        self.cache, self.ordem = {}, []
        self.trava = threading.Lock()
        ult = len(self.blocos) - 1
        quadros = self._decodificar(ult) if self.blocos[ult] else None
        self.total = ult * motor.FRAMES_BLOCO + (len(quadros) if quadros else motor.FRAMES_BLOCO)

    def _bytes(self, f, k, com_cabecalho):
        pos, le, lv = self.blocos[k]
        if com_cabecalho:
            f.seek(pos)
            return f.read(le + lv)
        f.seek(pos + le)
        return f.read(lv)

    def _cmd(self):
        return [self.ferr["ffmpeg"], "-v", "error", "-f", "matroska", "-i", "pipe:0", "-map", "0:v:0",
                "-vf", f"scale={LARG_TELA}:{ALT_TELA}"] + _saida_rgb()

    def _decodificar(self, k):
        with self.trava:
            if k in self.cache:
                return self.cache[k]
        if not self.blocos[k]:
            return None
        with open(self.wav, "rb") as f:
            dados = self._bytes(f, k, True)
        r = subprocess.run(self._cmd(), input=dados, capture_output=True, **motor._kw_processo())
        quadros = [r.stdout[i:i + TAM_QUADRO] for i in range(0, len(r.stdout) - TAM_QUADRO + 1, TAM_QUADRO)]
        with self.trava:
            self.cache[k] = quadros
            self.ordem.append(k)
            while len(self.ordem) > CACHE_BLOCOS:
                self.cache.pop(self.ordem.pop(0), None)
        return quadros

    def quadro(self, n):
        k = n // motor.FRAMES_BLOCO
        quadros = self._decodificar(k)
        if not quadros:
            return None
        return quadros[min(n - k * motor.FRAMES_BLOCO, len(quadros) - 1)], None

    def fluxo(self, n):
        k = n // motor.FRAMES_BLOCO
        while k < len(self.blocos) and not self.blocos[k]:
            k += 1
        if k >= len(self.blocos):
            return None, n
        proc = subprocess.Popen(self._cmd(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, **motor._kw_processo())

        def escrever():
            try:
                with open(self.wav, "rb") as f:
                    proc.stdin.write(self._bytes(f, k, True))
                    for j in range(k + 1, len(self.blocos)):
                        if self.blocos[j]:
                            proc.stdin.write(self._bytes(f, j, False))
            except (OSError, ValueError):
                pass  # o player parou o ffmpeg
            finally:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
        threading.Thread(target=escrever, daemon=True).start()
        return proc, k * motor.FRAMES_BLOCO


class FonteVideo:
    """Vídeo de origem com o enquadramento aplicado (prévia exata da conversão)."""

    def __init__(self, caminho, info, ferr, enq, cor):
        self.caminho, self.info, self.ferr = caminho, info, ferr
        self.total = max(1, int(info["frames"]))
        self.fps = float(info["fps"])
        self.fps_tc = max(1, round(self.fps))
        self.enq, self.cor = motor.normalizar_enquadramento(enq), cor

    def ajustar(self, enq, cor):
        self.enq, self.cor = motor.normalizar_enquadramento(enq), cor

    def _filtro(self, enq, cor):
        partes = motor.filtro_enquadramento(self.info, cor, enq)
        return ",".join(partes + [f"scale={LARG_TELA}:{ALT_TELA}"])

    def _cmd(self, n, enq, cor, um_quadro):
        ss = max(0.0, (n - 0.5) / self.fps)
        cmd = [self.ferr["ffmpeg"], "-v", "error", "-nostdin"]
        if ss > 0:
            cmd += ["-ss", "%.4f" % ss]
        cmd += ["-i", self.caminho, "-map", "0:v:0", "-vf", self._filtro(enq, cor)]
        if um_quadro:
            cmd += ["-frames:v", "1"]
        return cmd + _saida_rgb()

    def quadro(self, n):
        enq, cor = self.enq, self.cor
        try:
            cmd = self._cmd(n, enq, cor, True)
        except motor.ErroLibras:
            return None
        r = subprocess.run(cmd, capture_output=True, **motor._kw_processo())
        dados = r.stdout[:TAM_QUADRO]
        return (dados, enq) if len(dados) == TAM_QUADRO else None

    def fluxo(self, n):
        cmd = self._cmd(n, self.enq, self.cor, False)
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **motor._kw_processo())
        return proc, n


# ---------------------------------------------------------------- dica (tooltip)

class Dica:
    def __init__(self, widget, texto, fonte):
        self.widget, self.texto, self.fonte, self.janela, self.id = widget, texto, fonte, None, None
        widget.bind("<Enter>", lambda e: self._agendar(), add="+")
        widget.bind("<Leave>", lambda e: self._esconder(), add="+")
        widget.bind("<ButtonPress>", lambda e: self._esconder(), add="+")

    def _agendar(self):
        self._esconder()
        self.id = self.widget.after(500, self._mostrar)

    def _mostrar(self):
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.janela = tk.Toplevel(self.widget)
        self.janela.wm_overrideredirect(True)
        self.janela.wm_geometry(f"+{x}+{y}")
        tk.Label(self.janela, text=self.texto, bg="#101114", fg=TEXTO, font=(self.fonte, 9), padx=8, pady=4,
                 relief="solid", bd=1).pack()

    def _esconder(self):
        if self.id:
            self.widget.after_cancel(self.id)
            self.id = None
        if self.janela:
            self.janela.destroy()
            self.janela = None


# ---------------------------------------------------------------- player

class Reprodutor(ttk.Frame):
    """Tela + linha do tempo + controles. ao_desenhar(meta) é chamado a cada quadro avulso desenhado."""

    def __init__(self, pai, fonte_texto, fonte_mono, cor_fundo="#000000", ao_desenhar=None):
        super().__init__(pai, style="Painel.TFrame")
        self.fonte = None
        self.atual = 0
        self.tocando = False
        self.ao_desenhar = ao_desenhar
        self.gen_fonte = 0
        self.gen_fluxo = 0
        self.proc = None
        self.fila = None
        self.pendente = None
        self.t0 = self.f0 = None
        self.arrastando = False
        self.retomar = False
        self.encerrar = False
        self.pedido = None
        self.cond = threading.Condition()
        self.resultados = queue.Queue()

        self.foto = tk.PhotoImage(width=LARG_TELA, height=ALT_TELA)
        self.tela = tk.Canvas(self, width=LARG_TELA, height=ALT_TELA, bg=cor_fundo, bd=0, highlightthickness=1,
                              highlightbackground=BORDA)
        self.tela.grid(row=0, column=0)
        self.id_img = self.tela.create_image(0, 0, anchor="nw", image=self.foto, state="hidden")
        self.id_msg = self.tela.create_text(LARG_TELA / 2, ALT_TELA / 2, text="", fill=SUTIL, justify="center",
                                            width=LARG_TELA - 40, font=(fonte_texto, 10))

        self.linha = tk.Canvas(self, width=LARG_TELA, height=22, bg=PAINEL, bd=0, highlightthickness=0, cursor="hand2")
        self.linha.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self.linha.bind("<ButtonPress-1>", self._linha_inicio)
        self.linha.bind("<B1-Motion>", self._linha_mover)
        self.linha.bind("<ButtonRelease-1>", self._linha_fim)
        self.linha.bind("<Configure>", lambda e: self._desenhar_linha())

        tempo = ttk.Frame(self, style="Painel.TFrame")
        tempo.grid(row=2, column=0, sticky="ew")
        self.v_tc = tk.StringVar(value="--:--:--:-- / --:--:--:--")
        self.v_quadro = tk.StringVar(value="")
        ttk.Label(tempo, textvariable=self.v_tc, style="Painel.TLabel", font=(fonte_mono, 10)).pack(side="left")
        ttk.Label(tempo, textvariable=self.v_quadro, style="Sutil.TLabel").pack(side="right")

        bts = ttk.Frame(self, style="Painel.TFrame")
        bts.grid(row=3, column=0, pady=(6, 0))
        self.botoes = []
        for simb, dica, cmd in (("⏮", t("Início (Home)"), self.ir_inicio),
                                ("⏪", t("Voltar 1 s (Shift+←)"), lambda: self.pular(-self._fps_int())),
                                ("◀", t("Quadro anterior (←)"), lambda: self.pular(-1)),
                                ("▶", t("Reproduzir / pausar (espaço)"), self.alternar),
                                ("▶", t("Próximo quadro (→)"), lambda: self.pular(1)),
                                ("⏩", t("Avançar 1 s (Shift+→)"), lambda: self.pular(self._fps_int())),
                                ("⏭", t("Fim (End)"), self.ir_fim)):
            b = ttk.Button(bts, text=simb, width=3, style="Player.TButton", command=cmd)
            b.pack(side="left", padx=2)
            Dica(b, dica, fonte_texto)
            self.botoes.append(b)
        self.bt_play = self.botoes[3]
        self.botoes[2].configure(text="◂")
        self.botoes[4].configure(text="▸")
        self.bt_play.configure(width=4)

        self._estado_botoes()
        self.trabalhador = threading.Thread(target=self._laco_quadros, daemon=True)
        self.trabalhador.start()
        self.id_ciclo = self.after(30, self._ciclo)
        self.limpar(t("Nenhum vídeo carregado."))

    # ------------------------------------------------ fonte
    def definir_fonte(self, fonte, inicio=0):
        self.pausar()
        self.gen_fonte += 1
        self.fonte = fonte
        self.atual = max(0, min(inicio, fonte.total - 1))
        self.tela.itemconfigure(self.id_msg, text="")
        self._estado_botoes()
        self._atualizar_tempo()
        self._pedir(self.atual)

    def limpar(self, mensagem=""):
        self.pausar()
        self.gen_fonte += 1
        self.fonte = None
        self.atual = 0
        self.tela.itemconfigure(self.id_img, state="hidden")
        self.tela.itemconfigure(self.id_msg, text=mensagem)
        self.v_tc.set("--:--:--:-- / --:--:--:--")
        self.v_quadro.set("")
        self._estado_botoes()
        self._desenhar_linha()

    def mensagem(self, texto):
        self.tela.itemconfigure(self.id_msg, text=texto)

    def definir_cor_fundo(self, cor):
        try:
            self.tela.configure(bg=cor)
        except tk.TclError:
            pass

    def atualizar(self):
        """Redesenha o quadro atual (depois de mudar enquadramento ou cor)."""
        if not self.fonte:
            return
        if self.tocando:
            self._iniciar_fluxo(self.atual)
        else:
            self._pedir(self.atual)

    def mover_imagem(self, dx, dy):
        """Desloca o quadro desenhado (em pixels de tela) enquanto o novo não chega."""
        self.tela.coords(self.id_img, dx, dy)

    # ------------------------------------------------ comandos
    def _fps_int(self):
        return self.fonte.fps_tc if self.fonte else motor.FPS

    def alternar(self):
        if self.tocando:
            self.pausar()
        else:
            self.tocar()

    def tocar(self):
        if not self.fonte or self.tocando:
            return
        if self.atual >= self.fonte.total - 1:
            self.atual = 0
        self.tocando = True
        self._iniciar_fluxo(self.atual)
        self._estado_botoes()

    def pausar(self):
        if self.tocando:
            self.tocando = False
            self._parar_fluxo()
            self._estado_botoes()
            if self.fonte:
                self._pedir(self.atual)  # garante o quadro exato onde parou

    def ir_para(self, n):
        if not self.fonte:
            return
        self.atual = max(0, min(int(n), self.fonte.total - 1))
        self._atualizar_tempo()
        if self.tocando:
            self._iniciar_fluxo(self.atual)
        else:
            self._pedir(self.atual)

    def pular(self, d):
        self.pausar()
        self.ir_para(self.atual + d)

    def ir_inicio(self):
        self.pausar()
        self.ir_para(0)

    def ir_fim(self):
        self.pausar()
        if self.fonte:
            self.ir_para(self.fonte.total - 1)

    def tecla(self, ev):
        """Atalhos de teclado; devolve True se a tecla foi usada."""
        if not self.fonte:
            return False
        shift = bool(ev.state & 0x0001)
        passo = self._fps_int() if shift else 1
        acoes = {"space": self.alternar, "Left": lambda: self.pular(-passo), "Right": lambda: self.pular(passo),
                 "Home": self.ir_inicio, "End": self.ir_fim}
        if ev.keysym in acoes:
            acoes[ev.keysym]()
            return True
        return False

    def fechar(self):
        self.encerrar = True
        self._parar_fluxo()
        with self.cond:
            self.cond.notify_all()
        try:
            self.after_cancel(self.id_ciclo)
        except tk.TclError:
            pass

    def destroy(self):
        self.fechar()
        super().destroy()

    # ------------------------------------------------ linha do tempo
    def _x_para_quadro(self, x):
        w = max(1, self.linha.winfo_width() - 16)
        return round((min(max(x - 8, 0), w) / w) * (self.fonte.total - 1))

    def _linha_inicio(self, ev):
        if not self.fonte:
            return
        self.arrastando = True
        self.retomar = self.tocando
        if self.tocando:
            self.tocando = False
            self._parar_fluxo()
            self._estado_botoes()
        self.ir_para(self._x_para_quadro(ev.x))

    def _linha_mover(self, ev):
        if self.arrastando and self.fonte:
            self.ir_para(self._x_para_quadro(ev.x))

    def _linha_fim(self, ev):
        if self.arrastando:
            self.arrastando = False
            if self.retomar:
                self.tocar()

    def _desenhar_linha(self):
        c = self.linha
        c.delete("all")
        w = max(c.winfo_width(), LARG_TELA)
        y = 11
        c.create_rectangle(8, y - 2, w - 8, y + 2, fill=CAMPO, outline=BORDA)
        if not self.fonte:
            return
        frac = self.atual / max(1, self.fonte.total - 1)
        x = 8 + frac * (w - 16)
        c.create_rectangle(8, y - 2, x, y + 2, fill=TRILHA_FEITA, outline="")
        c.create_oval(x - 6, y - 6, x + 6, y + 6, fill=TEXTO, outline=PAINEL, width=2)

    def _atualizar_tempo(self):
        if not self.fonte:
            return
        f = self._fps_int()
        self.v_tc.set(f"{motor.tc(self.atual, f)} / {motor.tc(self.fonte.total - 1, f)}")
        self.v_quadro.set(t("Quadro {n} de {total}", n=self.atual + 1, total=self.fonte.total))
        self._desenhar_linha()

    def _estado_botoes(self):
        estado = "normal" if self.fonte else "disabled"
        for b in self.botoes:
            b.configure(state=estado)
        self.bt_play.configure(text="❚❚" if self.tocando else "▶")

    # ------------------------------------------------ quadros avulsos (pausado, arrastando, passo a passo)
    def _pedir(self, n):
        with self.cond:
            self.pedido = (self.gen_fonte, n, self.fonte)
            self.cond.notify()

    def _laco_quadros(self):
        while True:
            with self.cond:
                while self.pedido is None and not self.encerrar:
                    self.cond.wait()
                if self.encerrar:
                    return
                gen, n, fonte = self.pedido
                self.pedido = None
            try:
                res = fonte.quadro(n) if fonte else None
            except Exception:  # quadro ilegível: a tela fica como está
                res = None
            self.resultados.put((gen, n, res))

    def _desenhar(self, dados, meta=None):
        self.foto.configure(data=_ppm(dados), format="PPM")
        self.tela.coords(self.id_img, 0, 0)
        self.tela.itemconfigure(self.id_img, state="normal")
        if self.ao_desenhar:
            self.ao_desenhar(meta)

    # ------------------------------------------------ reprodução contínua
    def _parar_fluxo(self):
        self.gen_fluxo += 1
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            try:
                p.kill()
            except OSError:
                pass

    def _iniciar_fluxo(self, n):
        self._parar_fluxo()
        gen = self.gen_fluxo
        fila = queue.Queue(maxsize=24)
        self.fila, self.pendente, self.t0, self.f0 = fila, None, None, n
        fonte = self.fonte

        def por(item):
            while gen == self.gen_fluxo and not self.encerrar:
                try:
                    fila.put(item, timeout=0.2)
                    return True
                except queue.Full:
                    continue
            return False

        def ler():
            proc = None
            try:
                proc, idx = fonte.fluxo(n)
                if proc is None:
                    return
                if gen != self.gen_fluxo:
                    proc.kill()
                    return
                self.proc = proc
                while gen == self.gen_fluxo:
                    dados = proc.stdout.read(TAM_QUADRO)
                    if not dados or len(dados) < TAM_QUADRO:
                        break
                    if idx >= n and not por((idx, dados)):
                        break
                    idx += 1
            except (OSError, ValueError, motor.ErroLibras):
                pass
            finally:
                if proc and proc.poll() is None and gen != self.gen_fluxo:
                    proc.kill()
                por(FIM)
        threading.Thread(target=ler, daemon=True).start()

    def _tick(self):
        agora = time.perf_counter()
        mostrar = None
        while True:
            if self.pendente is None:
                try:
                    self.pendente = self.fila.get_nowait()
                except queue.Empty:
                    break
            if self.pendente is FIM:
                if mostrar is None:
                    self.pendente = None
                    self.pausar()
                    return
                break
            n, dados = self.pendente
            if self.t0 is None:
                self.t0, self.f0 = agora, n
            if n > self.f0 + int((agora - self.t0) * self.fonte.fps):
                break
            mostrar, self.pendente = self.pendente, None
        if mostrar:
            self.atual = mostrar[0]
            self.foto.configure(data=_ppm(mostrar[1]), format="PPM")
            self.tela.coords(self.id_img, 0, 0)
            self.tela.itemconfigure(self.id_img, state="normal")
            self._atualizar_tempo()

    def _ciclo(self):
        try:
            while True:
                gen, n, res = self.resultados.get_nowait()
                if gen == self.gen_fonte and res is not None and not self.tocando:
                    self._desenhar(*res)
        except queue.Empty:
            pass
        if self.tocando:
            self._tick()
        self.id_ciclo = self.after(8 if self.tocando else 25, self._ciclo)
