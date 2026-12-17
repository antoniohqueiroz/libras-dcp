#!/usr/bin/env python3
"""Libras para DCP: converte um vídeo de Libras no WAV do canal 15 (ISDCF Doc13).

Motor e linha de comando. Só biblioteca padrão; depende de ffmpeg/ffprobe/ffplay.

Layout de cada bloco PCM (igual ao encode-vp9-wav da ISDCF):
  cabeçalho de 20 bytes = 5 inteiros de 32 bits big-endian:
      0xFFFFFFFF, Lv, Lb, Le, 0xFFFFFFFF
  + cabeçalho EBML (Le bytes) + segmento VP9 (Lv bytes) + zeros até Lb = 288000.
"""

import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave
from datetime import datetime
from fractions import Fraction

from idiomas import t

VERSAO = "0.1.0"

LARGURA, ALTURA, FPS = 480, 640, 24
FRAMES_BLOCO = 48                      # 2 s a 24 fps
TAXA_AMOSTRAS, BYTES_AMOSTRA = 48000, 3
LB = TAXA_AMOSTRAS * BYTES_AMOSTRA * 2  # 288000 bytes por bloco
CAB = 20
MARCADOR = 0xFFFFFFFF
TAXA_PADRAO, TAXA_MAX = 576, 1000      # kb/s
ESCADA_TAXA = (0.85, 0.7, 0.55, 0.4, 0.3, 0.2)  # fatores para recodificar um bloco que estourou
SUFIXO_SAIDA = "_SLVS_ch15"
EBML_ID = b"\x1a\x45\xdf\xa3"
CLUSTER_ID = b"\x1f\x43\xb6\x75"
CORES = {"preto": "black", "branco": "white", "cinza": "gray"}

OK, ATENCAO, ERRO = "OK", "ATENÇÃO", "ERRO"


class ErroLibras(Exception):
    """Erro com mensagem já pronta para o usuário."""


class Cancelado(ErroLibras):
    pass


# ---------------------------------------------------------------- processos

def _kw_processo():
    if os.name == "nt":
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
    return {}


def _ler(caminho):
    with open(caminho, "rb") as f:
        return f.read()


def pasta_temporaria(prefixo):
    """Pasta temporária com caminho ASCII simples (o ffmpeg recebe caminhos dela)."""
    base = None
    if not tempfile.gettempdir().isascii():
        base = os.path.join(os.environ.get("SystemDrive", "C:") + os.sep, "Temp") if os.name == "nt" else "/tmp"
        os.makedirs(base, exist_ok=True)
    return tempfile.mkdtemp(prefix=prefixo, dir=base)


def localizar_ferramentas(pasta=None):
    """Retorna {'ffmpeg', 'ffprobe', 'ffplay'} (ffplay pode ser None)."""
    ext = ".exe" if os.name == "nt" else ""
    aqui = os.path.dirname(os.path.abspath(__file__))
    achadas = {}
    for nome in ("ffmpeg", "ffprobe", "ffplay"):
        caminho = None
        locais = [pasta] if pasta else [aqui, os.path.join(aqui, "ffmpeg"), os.path.join(aqui, "ffmpeg", "bin")]
        for d in locais:
            c = os.path.join(d, nome + ext)
            if os.path.isfile(c):
                caminho = c
                break
        if caminho is None and not pasta:
            caminho = shutil.which(nome)
        achadas[nome] = caminho
    for nome in ("ffmpeg", "ffprobe"):
        if not achadas[nome]:
            if pasta:
                raise ErroLibras(t("Não encontrei o {nome} na pasta {pasta}. Instale o ffmpeg ou indique a pasta "
                                   "dele nas configurações.", nome=nome, pasta=pasta))
            raise ErroLibras(t("Não encontrei o {nome} ao lado do programa nem no PATH. Instale o ffmpeg ou indique "
                               "a pasta dele nas configurações.", nome=nome))
    return achadas


def versao_ffmpeg(ferr):
    r = subprocess.run([ferr["ffmpeg"], "-hide_banner", "-version"], capture_output=True, text=True,
                       errors="replace", **_kw_processo())
    linha = (r.stdout.splitlines() or [t("desconhecida")])[0]
    return linha.replace("ffmpeg version ", "").split(" Copyright")[0].strip()


def _ffprobe_json(ferr, args):
    r = subprocess.run([ferr["ffprobe"], "-v", "error", "-of", "json"] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", **_kw_processo())
    if r.returncode != 0:
        raise ErroLibras(t("ffprobe falhou: {msg}", msg=(r.stderr.strip().splitlines() or ["?"])[-1]))
    return json.loads(r.stdout or "{}")


class Tarefa:
    """Controle de cancelamento compartilhado entre a interface e o motor."""

    def __init__(self):
        self.evento = threading.Event()
        self.proc = None

    def cancelar(self):
        self.evento.set()
        p = self.proc
        if p and p.poll() is None:
            try:
                p.terminate()
            except OSError:
                pass

    def checar(self):
        if self.evento.is_set():
            raise Cancelado(t("Operação cancelada."))

    def rodar_ffmpeg(self, cmd, log_path, total_frames=None, ao_frame=None):
        """Roda o ffmpeg com -progress pipe:1. Retorna o último número de frame."""
        self.checar()
        cmd = cmd[:1] + ["-hide_banner", "-nostdin", "-nostats", "-progress", "pipe:1",
                         "-stats_period", "0.5"] + cmd[1:]
        frame = 0
        with open(log_path, "ab") as err:
            self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, **_kw_processo())
            try:
                for linha in self.proc.stdout:
                    if linha.startswith(b"frame="):
                        try:
                            frame = int(linha[6:].strip() or 0)
                        except ValueError:
                            continue
                        if ao_frame:
                            ao_frame(frame)
                self.proc.wait()
            finally:
                if self.proc.poll() is None:
                    self.proc.kill()
                    self.proc.wait()
                self.proc.stdout.close()
        rc, self.proc = self.proc.returncode, None
        self.checar()
        if rc != 0:
            with open(log_path, "rb") as f:
                fim = f.read().decode("utf-8", "replace").strip().splitlines()[-6:]
            raise ErroLibras(t("O ffmpeg terminou com erro (código {rc}):\n{fim}", rc=rc, fim="\n".join(fim)))
        return frame


# ---------------------------------------------------------------- análise da entrada

def analisar_video(caminho, ferr):
    if not os.path.isfile(caminho):
        raise ErroLibras(t("Arquivo não encontrado: {c}", c=caminho))
    d = _ffprobe_json(ferr, ["-select_streams", "v:0", "-show_entries",
                             "stream=codec_name,width,height,pix_fmt,r_frame_rate,avg_frame_rate,nb_frames,duration"
                             ":format=duration,start_time",
                             caminho])
    if not d.get("streams"):
        raise ErroLibras(t("O arquivo não tem trilha de vídeo."))
    s = d["streams"][0]
    fps = Fraction(s.get("r_frame_rate") or "0/1")
    if fps <= 0 or fps > 120:
        fps = Fraction(s.get("avg_frame_rate") or "0/1")
    if fps <= 0:
        raise ErroLibras(t("Não consegui ler a taxa de quadros do vídeo."))
    dur = s.get("duration") or d.get("format", {}).get("duration")
    dur = float(dur) if dur not in (None, "N/A") else 0.0
    nb = s.get("nb_frames")
    if nb and str(nb).isdigit() and int(nb) > 0:
        frames, estimado = int(nb), False
    else:
        frames, estimado = int(round(dur * fps)), True
    if frames <= 0:
        raise ErroLibras(t("Não consegui determinar a duração do vídeo."))
    if not dur:
        dur = float(frames / fps)
    return {"arquivo": os.path.abspath(caminho), "codec": s.get("codec_name", "?"), "largura": int(s["width"]),
            "altura": int(s["height"]), "pix_fmt": s.get("pix_fmt", "?"), "fps": fps,
            "frames": frames, "frames_estimado": estimado, "duracao": dur,
            "inicio": float(d.get("format", {}).get("start_time") or 0.0)}


def modo_quadros(fps):
    if fps == 24:
        return "igual"
    if fps == Fraction(24000, 1001):
        return "conformar"
    return "converter"


def frames_saida(info):
    if modo_quadros(info["fps"]) == "converter":
        return int(round(info["frames"] * FPS / info["fps"]))
    return info["frames"]


def normalizar_cor(cor):
    c = (cor or "preto").strip()
    c = CORES.get(c.lower(), c)
    if c.startswith("#") and len(c) == 7:
        c = "0x" + c[1:]
    return c


ENQ_PADRAO = {"zoom": 1.0, "dx": 0, "dy": 0}
ZOOM_MIN, ZOOM_MAX = 0.1, 6.0


def _par(v):
    v = int(round(v))
    return v - v % 2


def normalizar_enquadramento(enq):
    e = dict(ENQ_PADRAO)
    e.update({k: v for k, v in (enq or {}).items() if k in e})
    e["zoom"] = min(ZOOM_MAX, max(ZOOM_MIN, float(e["zoom"])))
    e["dx"], e["dy"] = int(e["dx"]), int(e["dy"])
    return e


def zoom_preencher(largura, altura):
    """Zoom (relativo ao 'caber') que faz a imagem cobrir o quadro 480x640 inteiro, sem faixas."""
    return max(LARGURA / largura, ALTURA / altura) / min(LARGURA / largura, ALTURA / altura)


def geometria(largura, altura, enq=None):
    """Onde a imagem de origem fica no quadro 480x640: (w, h, x, y) em pixels da saída, todos pares.

    zoom 1 = cabe inteira no quadro (faixas onde sobrar); dx/dy deslocam a partir do centro.
    x/y negativos ou imagem maior que o quadro = recorte."""
    e = normalizar_enquadramento(enq)
    base = min(LARGURA / largura, ALTURA / altura) * e["zoom"]
    w, h = max(2, _par(largura * base)), max(2, _par(altura * base))
    return w, h, _par((LARGURA - w) / 2 + e["dx"]), _par((ALTURA - h) / 2 + e["dy"])


def filtro_enquadramento(info, cor, enq=None):
    """Partes do filtro que redimensionam, recortam e completam com faixas até 480x640."""
    e = normalizar_enquadramento(enq)
    lw, la = info["largura"], info["altura"]
    if (lw, la) == (LARGURA, ALTURA) and e == ENQ_PADRAO:
        return []
    w, h, x, y = geometria(lw, la, e)
    cx, cy = max(0, -x), max(0, -y)
    cw, ch = min(w - cx, LARGURA - max(x, 0)), min(h - cy, ALTURA - max(y, 0))
    if cw <= 0 or ch <= 0:
        raise ErroLibras(t("Com esse enquadramento a imagem fica toda fora do quadro. Centralize ou diminua o zoom."))
    partes = [] if (w, h) == (lw, la) else [f"scale={w}:{h}:flags=lanczos"]
    if (cx, cy, cw, ch) != (0, 0, w, h):
        partes.append(f"crop={cw}:{ch}:{cx}:{cy}")
    if (cw, ch) != (LARGURA, ALTURA):
        partes.append(f"pad={LARGURA}:{ALTURA}:{max(x, 0)}:{max(y, 0)}:color={normalizar_cor(cor)}")
    return partes


def montar_filtro(info, cor, enq=None):
    partes = []
    if modo_quadros(info["fps"]) == "converter":
        partes.append(f"fps={FPS}")
    else:  # 24 ou 23,976: quadro a quadro, timestamps refeitos a 24 fps
        partes.append(f"setpts=N/({FPS}*TB)")
    partes += filtro_enquadramento(info, cor, enq)
    partes += ["setsar=1", "format=yuv420p"]
    return ",".join(partes)


def args_codificador(qualidade, taxa_kbps):
    b = str(int(taxa_kbps * 1000))
    a = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-g", str(FRAMES_BLOCO), "-keyint_min", str(FRAMES_BLOCO),
         "-force_key_frames", f"expr:eq(mod(n,{FRAMES_BLOCO}),0)",
         "-tile-columns", "4", "-frame-parallel", "1", "-threads", "8", "-static-thresh", "0",
         "-max-intra-rate", "300", "-lag-in-frames", "0", "-error-resilient", "1",
         "-b:v", b, "-minrate", b, "-maxrate", b]
    if qualidade == "rapida":
        a += ["-deadline", "realtime", "-speed", "6"]
    else:
        a += ["-deadline", "good", "-speed", "2", "-row-mt", "1"]
    return a + ["-an", "-sn", "-dn", "-fflags", "+bitexact"]


def ler_frames_filme(texto, fps=FPS):
    """Aceita '12345' (frames) ou 'HH:MM:SS:FF' (24 fps). Vazio -> None."""
    txt = (texto or "").strip()
    if not txt:
        return None
    if txt.isdigit():
        return int(txt)
    p = txt.replace(";", ":").split(":")
    if len(p) == 4 and all(x.isdigit() for x in p):
        h, m, s, f = map(int, p)
        return ((h * 60 + m) * 60 + s) * fps + f
    raise ErroLibras(t("Frames do filme inválido: '{x}'. Use um número de frames ou HH:MM:SS:FF.", x=texto))


def tc(frames, fps=FPS):
    f = int(frames)
    return "%02d:%02d:%02d:%02d" % (f // (3600 * fps), f // (60 * fps) % 60, f // fps % 60, f % fps)


# ---------------------------------------------------------------- WAV

def ler_formato_wav(caminho):
    """Lê o cabeçalho RIFF (aceita PCM e WAVE_FORMAT_EXTENSIBLE). Retorna dict com data_ini/data_len."""
    with open(caminho, "rb") as f:
        riff = f.read(12)
        if len(riff) < 12 or riff[:4] != b"RIFF" or riff[8:12] != b"WAVE":
            raise ErroLibras(t("O arquivo não é um WAV (RIFF/WAVE) válido."))
        fmt = None
        while True:
            cab = f.read(8)
            if len(cab) < 8:
                break
            cid, tam = cab[:4], struct.unpack("<I", cab[4:])[0]
            if cid == b"fmt ":
                corpo = f.read(tam)
                tag, canais, taxa, _, _, bits = struct.unpack("<HHIIHH", corpo[:16])
                if tag == 0xFFFE and len(corpo) >= 26:
                    tag = struct.unpack("<H", corpo[24:26])[0]
                fmt = {"tag": tag, "canais": canais, "taxa": taxa, "bits": bits}
                if tam % 2:
                    f.seek(1, 1)
            elif cid == b"data":
                if fmt is None:
                    raise ErroLibras(t("WAV sem bloco 'fmt' antes dos dados."))
                fmt["data_ini"] = f.tell()
                real = os.path.getsize(caminho) - f.tell()
                fmt["data_len"] = min(tam, real) if tam not in (0, 0xFFFFFFFF) else real
                return fmt
            else:
                f.seek(tam + (tam % 2), 1)
    raise ErroLibras(t("WAV sem bloco de dados."))


def iterar_blocos(caminho, fmt=None):
    """Percorre o WAV bloco a bloco (passo Lb). Gera dicts com os campos do bloco e erros encontrados."""
    fmt = fmt or ler_formato_wav(caminho)
    with open(caminho, "rb") as f:
        f.seek(fmt["data_ini"])
        restante, idx = fmt["data_len"], 0
        while restante >= CAB:
            idx += 1
            bloco = f.read(min(LB, restante))
            restante -= len(bloco)
            m1, lv, lb, le, m2 = struct.unpack(">5I", bloco[:CAB])
            b = {"indice": idx, "lv": lv, "lb": lb, "le": le, "erros": []}
            if m1 != MARCADOR or m2 != MARCADOR:
                b["erros"].append(t("marcadores 0xFFFFFFFF ausentes"))
            elif lb != LB:
                b["erros"].append(t("Lb = {lb}, esperado {esp}", lb=lb, esp=LB))
            elif len(bloco) < LB:
                b["erros"].append(t("bloco incompleto ({n} bytes)", n=len(bloco)))
            elif le == 0 or lv == 0 or CAB + le + lv > LB:
                b["erros"].append(t("comprimentos inconsistentes (Le={le}, Lv={lv})", le=le, lv=lv))
            else:
                b["hdr"] = bloco[CAB:CAB + le]
                b["seg"] = bloco[CAB + le:CAB + le + lv]
                if not b["hdr"].startswith(EBML_ID):
                    b["erros"].append(t("cabeçalho EBML não começa com 1A45DFA3"))
                if not b["seg"].startswith(CLUSTER_ID):
                    b["erros"].append(t("segmento VP9 não começa com um Cluster"))
                if bloco[CAB + le + lv:].strip(b"\0"):
                    b["erros"].append(t("preenchimento após o segmento não é zero"))
            yield b


def extrair(wav, destino, sobrescrever=False):
    """WAV -> .webm (cabeçalho do primeiro bloco válido + todos os segmentos, como o decode-vp9-wav)."""
    if os.path.exists(destino) and not sobrescrever:
        raise ErroLibras(t("O arquivo já existe: {c}", c=destino))
    n = ruins = 0
    tmp = destino + ".parcial"
    try:
        with open(tmp, "wb") as out:
            for b in iterar_blocos(wav):
                if "seg" not in b or b["erros"]:
                    ruins += 1
                    if "seg" not in b:
                        continue
                if n == 0:
                    out.write(b["hdr"])
                out.write(b["seg"])
                n += 1
        if n == 0:
            raise ErroLibras(t("Nenhum bloco de vídeo válido encontrado no WAV."))
        os.replace(tmp, destino)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return {"blocos": n, "blocos_com_erro": ruins, "destino": destino}


def tocar(wav, ferr, esperar=True):
    if not ferr.get("ffplay"):
        raise ErroLibras(t("Não encontrei o ffplay (vem junto com o ffmpeg completo)."))
    pasta = pasta_temporaria("libras_play_")
    webm = os.path.join(pasta, "libras.webm")
    try:
        extrair(wav, webm)
        p = subprocess.Popen([ferr["ffplay"], "-loglevel", "error", "-window_title",
                              "Libras - " + os.path.basename(wav), webm], **_kw_processo())
    except Exception:
        shutil.rmtree(pasta, ignore_errors=True)
        raise

    def esperar_e_limpar():
        p.wait()
        shutil.rmtree(pasta, ignore_errors=True)

    if esperar:
        esperar_e_limpar()
    else:
        threading.Thread(target=esperar_e_limpar, daemon=True).start()
    return p


# ---------------------------------------------------------------- conferência

def conferir(wav, ferr, frames_esperados=None, tolerancia=0, frames_filme=None, log=None):
    """Confere um WAV pronto. Retorna dict com 'verificacoes' [(item, status, detalhe)] e dados."""
    log = log or (lambda m: None)
    v = []
    r = {"wav": wav, "verificacoes": v}
    fmt = ler_formato_wav(wav)
    ok_fmt = fmt["tag"] == 1 and fmt["canais"] == 1 and fmt["taxa"] == TAXA_AMOSTRAS and fmt["bits"] == 24
    v.append(("Formato do WAV", OK if ok_fmt else ERRO,
              t("{tipo}, {canais} canal(is), {taxa} Hz, {bits} bits (esperado PCM mono 48000 Hz 24 bits)",
                tipo="PCM" if fmt["tag"] == 1 else t("formato {n}", n=fmt["tag"]), canais=fmt["canais"],
                taxa=fmt["taxa"], bits=fmt["bits"])))
    if fmt["data_len"] % LB:
        v.append(("Tamanho dos dados", ERRO, t("{n} bytes não é múltiplo de {lb}", n=fmt["data_len"], lb=LB)))

    log(t("Conferindo blocos..."))
    pasta = pasta_temporaria("libras_conf_")
    webm = os.path.join(pasta, "conferencia.webm")
    n = maior = maior_idx = 0
    erros, hdrs = [], set()
    with open(webm, "wb") as out:
        for b in iterar_blocos(wav, fmt):
            n += 1
            if b["erros"]:
                erros.append(t("bloco {i}: {erros}", i=b["indice"], erros="; ".join(b["erros"])))
            if "seg" in b:
                if not hdrs:
                    out.write(b["hdr"])
                hdrs.add(b["hdr"])
                out.write(b["seg"])
                ocup = CAB + b["le"] + b["lv"]
                if ocup > maior:
                    maior, maior_idx = ocup, b["indice"]
    r.update(blocos=n, maior_bloco=maior_idx, maior_ocupacao=maior)
    if erros:
        mais = t(" (e mais {n})", n=len(erros) - 10) if len(erros) > 10 else ""
        v.append(("Cabeçalhos dos blocos", ERRO, t("{n} de {total} blocos com problema: {lista}{mais}", n=len(erros),
                                                   total=n, lista=" | ".join(erros[:10]), mais=mais)))
    else:
        v.append(("Cabeçalhos dos blocos", OK if n else ERRO,
                  t("{n} blocos de {lb} bytes, marcadores e comprimentos válidos", n=n, lb=LB)))
    if maior:
        v.append(("Maior bloco", OK, t("bloco {i}: {ocup} de {lb} bytes ({pct:.1f}% ocupado)", i=maior_idx, ocup=maior,
                                       lb=LB, pct=100.0 * maior / LB)))

    dur_wav = fmt["data_len"] / (TAXA_AMOSTRAS * BYTES_AMOSTRA)
    r["duracao_wav"] = dur_wav
    v.append(("Duração do WAV", OK if abs(dur_wav - 2 * n) < 1e-6 else ERRO,
              t("{dur:.3f} s = {n} blocos x 2 s", dur=dur_wav, n=n)))

    try:
        if not hdrs:
            raise ErroLibras(t("nenhum bloco legível"))
        log(t("Decodificando o vídeo extraído para contar frames..."))
        d = _ffprobe_json(ferr, ["-count_frames", "-select_streams", "v:0", "-show_entries",
                                 "stream=codec_name,width,height,pix_fmt,r_frame_rate,nb_read_frames:packet=flags", webm])
        s = d["streams"][0]
        frames = int(s.get("nb_read_frames") or 0)
        chaves = [i for i, p in enumerate(d.get("packets", [])) if "K" in p.get("flags", "")]
        r["frames"] = frames
        v.append(("Vídeo extraído", OK if (s.get("codec_name"), s.get("width"), s.get("height"), s.get("pix_fmt")) ==
                  ("vp9", LARGURA, ALTURA, "yuv420p") else ERRO,
                  f"{s.get('codec_name')} {s.get('width')}x{s.get('height')} {s.get('pix_fmt')}"))
        v.append(("Taxa de quadros", OK if Fraction(s.get("r_frame_rate", "0/1")) == FPS else ERRO,
                  t("{r} (esperado 24/1)", r=s.get("r_frame_rate"))))
        v.append(("Frames decodificados", OK if frames and math.ceil(frames / FRAMES_BLOCO) == n else ERRO,
                  t("{f} frames ({tc}) em {n} blocos", f=frames, tc=tc(frames), n=n)))
        chaves_ok = chaves == list(range(0, frames, FRAMES_BLOCO))
        v.append(("Quadros-chave", OK if chaves_ok else ERRO,
                  t("{n} quadros-chave, um a cada 48 frames (início de cada bloco)", n=len(chaves)) if chaves_ok
                  else t("{n} quadros-chave, fora do padrão de 48 frames", n=len(chaves))))
        if len(hdrs) > 1:
            v.append(("Cabeçalhos EBML", OK, t("{n} variações (blocos recodificados levam o próprio cabeçalho)",
                                               n=len(hdrs))))
        if frames_esperados is not None:
            dif = frames - frames_esperados
            st = OK if dif == 0 else (ATENCAO if abs(dif) <= tolerancia else ERRO)
            v.append(("Frames x origem", st, t("saída {f}, origem {o}", f=frames, o=frames_esperados)
                      + ("" if dif == 0 else t(" (diferença {d:+d})", d=dif))))
        if frames_filme is not None:
            dif = frames - frames_filme
            v.append(("Frames x filme", OK if dif == 0 else ATENCAO,
                      t("Libras {f} ({tcf}), filme {ff} ({tcff})", f=frames, tcf=tc(frames), ff=frames_filme,
                        tcff=tc(frames_filme))
                      + ("" if dif == 0 else t(", diferença {d:+d} frames ({s:+.2f} s)", d=dif, s=dif / FPS))))
        sobra = dur_wav - frames / FPS
        v.append(("Último bloco", OK if 0 <= sobra < 2 + 1e-6 else ERRO,
                  t("WAV {w:.3f} s, vídeo {v:.3f} s. O último bloco é completado com zeros, por isso o WAV pode ser "
                    "até 2 s mais longo que o vídeo; isso é esperado.", w=dur_wav, v=frames / FPS)))
    except ErroLibras as e:
        v.append(("Vídeo extraído", ERRO, t("não foi possível decodificar: {e}", e=e)))
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    r["veredito"] = veredito(v)
    return r


def veredito(v):
    st = {s for _, s, _ in v}
    if ERRO in st:
        return "REPROVADO: há erros; não use este WAV no DCP."
    if ATENCAO in st:
        return "APROVADO COM RESSALVAS: confira os itens marcados com ATENÇÃO."
    return "APROVADO: o WAV segue o ISDCF Doc13."


# ---------------------------------------------------------------- conversão

def nome_saida_padrao(entrada, pasta=None):
    base = os.path.splitext(os.path.basename(entrada))[0] + SUFIXO_SAIDA + ".wav"
    return os.path.join(pasta or os.path.dirname(os.path.abspath(entrada)), base)


def caminho_relatorio(wav):
    return os.path.splitext(wav)[0] + "_relatorio.txt"


def converter(entrada, saida=None, qualidade="boa", taxa=TAXA_PADRAO, cor="preto", frames_filme=None,
              manter_temporarios=False, sobrescrever=False, pasta_ffmpeg=None, progresso=None, log=None,
              tarefa=None, capacidade_teste=None, enquadramento=None):
    """Converte o vídeo e grava WAV + relatório. Retorna o dict do relatório.

    progresso(percentual, etapa) e log(texto) são chamados da thread de trabalho.
    capacidade_teste: só para testes, reduz a capacidade útil do bloco para forçar estouro.
    """
    log = log or (lambda m: None)
    progresso = progresso or (lambda p, e: None)
    tarefa = tarefa or Tarefa()
    inicio = time.time()
    if not 0 < taxa <= TAXA_MAX:
        raise ErroLibras(t("Taxa de bits {taxa} kb/s fora do limite: use até {max} kb/s (Doc13: máx. 1 Mb/s).",
                           taxa=taxa, max=TAXA_MAX))
    if qualidade not in ("boa", "rapida"):
        raise ErroLibras(t("Qualidade deve ser 'boa' ou 'rapida'."))
    saida = os.path.abspath(saida or nome_saida_padrao(entrada))
    if not saida.lower().endswith(".wav"):
        saida += ".wav"
    if os.path.exists(saida) and not sobrescrever:
        raise ErroLibras(t("O arquivo de saída já existe: {c}\nMarque a opção de sobrescrever ou escolha outro nome.",
                           c=saida))
    if not os.path.isdir(os.path.dirname(saida)):
        raise ErroLibras(t("Pasta de saída não existe: {c}", c=os.path.dirname(saida)))

    ferr = localizar_ferramentas(pasta_ffmpeg)
    versao = versao_ffmpeg(ferr)
    log(f"ffmpeg {versao}")
    info = analisar_video(entrada, ferr)
    modo = modo_quadros(info["fps"])
    total = frames_saida(info)
    avisos = []
    log(t("Entrada: {l}x{a}, {fps:.3f} fps, {f} frames, {d:.2f} s", l=info["largura"], a=info["altura"],
          fps=float(info["fps"]), f=info["frames"], d=info["duracao"]))
    if modo == "conformar":
        avisos.append(t("Origem em 23,976 fps: conformada quadro a quadro para 24 fps (mesmo número de frames; "
                        "duração 0,1% menor, igual ao conform do filme)."))
    elif modo == "converter":
        avisos.append(t("ATENÇÃO: origem em {fps:.3f} fps. A conversão para 24 fps descarta ou repete frames; o ideal "
                        "é exportar a Libras já em 24 fps.", fps=float(info["fps"])))
    if info["frames_estimado"]:
        avisos.append(t("O contêiner não informa o número de frames; contagem da origem estimada pela duração."))
    enq = normalizar_enquadramento(enquadramento)
    if enq != ENQ_PADRAO:
        avisos.append(t("Enquadramento manual: zoom {z:.0f}%, deslocamento {dx:+d}, {dy:+d} px (imagem de {l}x{a}, "
                        "faixas na cor '{cor}').", z=enq["zoom"] * 100, dx=enq["dx"], dy=enq["dy"],
                        l=info["largura"], a=info["altura"], cor=cor))
    elif (info["largura"], info["altura"]) != (LARGURA, ALTURA):
        avisos.append(t("Enquadramento: {l}x{a} redimensionado para caber em 480x640, com faixas na cor '{cor}'.",
                        l=info["largura"], a=info["altura"], cor=cor))
    for a in avisos:
        log(a)

    filtro = montar_filtro(info, cor, enq)
    tmp = pasta_temporaria("libras_dcp_")
    log_ff = os.path.join(tmp, "ffmpeg.log")
    wav_tmp = saida + ".parcial"
    estouros = []
    try:
        # 1) codificação em blocos de 2 s
        log(t("Codificando VP9 ({q}, {taxa} kb/s)...", q=t("boa") if qualidade == "boa" else t("rápida"), taxa=taxa))
        t0 = time.time()
        cmd = [ferr["ffmpeg"], "-i", entrada, "-map", "0:v:0", "-vf", filtro] + args_codificador(qualidade, taxa) + \
              ["-f", "webm_chunk", "-header", os.path.join(tmp, "chunk.hdr"), "-chunk_start_index", "1",
               os.path.join(tmp, "chunk_%05d.chk")]
        feitos = tarefa.rodar_ffmpeg(cmd, log_ff, total,
                                     lambda fr: progresso(min(85.0, 85.0 * fr / max(total, 1)), t("Codificando")))
        dt = time.time() - t0
        velocidade = feitos / dt if dt > 0 else 0
        log(t("Codificação concluída: {f} frames em {dt:.1f} s ({v:.1f} frames/s).", f=feitos, dt=dt, v=velocidade))
        hdr = _ler(os.path.join(tmp, "chunk.hdr"))
        pedacos = sorted(x for x in os.listdir(tmp) if x.startswith("chunk_") and x.endswith(".chk"))
        if not pedacos:
            raise ErroLibras(t("O ffmpeg não gerou nenhum bloco."))
        blocos = [[hdr, os.path.join(tmp, p)] for p in pedacos]

        # 2) blocos que não cabem: recodifica só aquele trecho de 2 s com taxa menor
        for k, (h, arq) in enumerate(blocos, 1):
            tam = os.path.getsize(arq)
            cap = capacidade_teste or (LB - CAB - len(h))
            if tam <= cap:
                continue
            tarefa.checar()
            log(t("Bloco {k}: {tam} bytes não cabem em {cap}. Recodificando este trecho com taxa menor...",
                  k=k, tam=tam, cap=cap))
            progresso(85.0, t("Recodificando bloco {k}", k=k))
            achou = None
            for fator in ESCADA_TAXA:
                t_ = max(50, int(taxa * fator))
                d = os.path.join(tmp, f"re_{k:05d}_{t_}")
                os.mkdir(d)
                n_fr = min(FRAMES_BLOCO, feitos - (k - 1) * FRAMES_BLOCO)
                ini = (k - 1) * FRAMES_BLOCO
                if modo == "converter":
                    # mantém os timestamps originais para o fps=24 escolher os mesmos frames da passada inteira
                    t_out = ini / FPS
                    entrada_args = ["-ss", "%.6f" % max(0.0, t_out - 1.0), "-copyts", "-i", entrada]
                    filtro_k = (f"setpts=PTS-{info['inicio']:.6f}/TB,fps={FPS},trim=start={t_out - 0.5 / FPS:.6f},"
                                f"setpts=PTS-STARTPTS," + filtro.split(",", 1)[1])
                else:
                    # 24/23,976: frame de saída i = frame de origem i
                    ss = max(0.0, float(ini / info["fps"]) - 0.5 / float(info["fps"]))
                    entrada_args = ["-ss", "%.6f" % ss, "-i", entrada]
                    filtro_k = filtro
                cmd = [ferr["ffmpeg"]] + entrada_args + ["-map", "0:v:0", "-vf", filtro_k,
                       "-frames:v", str(n_fr)] + args_codificador(qualidade, t_) + \
                      ["-output_ts_offset", "%.6f" % (2.0 * (k - 1)), "-f", "webm_chunk",
                       "-header", os.path.join(d, "chunk.hdr"), "-chunk_start_index", "1",
                       os.path.join(d, "chunk_%05d.chk")]
                tarefa.rodar_ffmpeg(cmd, log_ff)
                novos = sorted(x for x in os.listdir(d) if x.endswith(".chk"))
                if len(novos) != 1:
                    raise ErroLibras(t("Recodificação do bloco {k} gerou {n} pedaços; esperado 1.", k=k, n=len(novos)))
                nh = _ler(os.path.join(d, "chunk.hdr"))
                na = os.path.join(d, novos[0])
                ncap = capacidade_teste or (LB - CAB - len(nh))
                log(t("  {taxa} kb/s: {b} bytes (cabem {cap})", taxa=t_, b=os.path.getsize(na), cap=ncap))
                if os.path.getsize(na) <= ncap:
                    achou = (nh, na, t_)
                    break
            if not achou:
                raise ErroLibras(t("O bloco {k} não coube nem com {taxa} kb/s. Tente uma taxa de bits menor.",
                                   k=k, taxa=max(50, int(taxa * ESCADA_TAXA[-1]))))
            blocos[k - 1] = [achou[0], achou[1]]
            estouros.append({"bloco": k, "tc": tc((k - 1) * FRAMES_BLOCO), "bytes_original": tam,
                             "taxa": achou[2], "bytes_final": os.path.getsize(achou[1])})

        # 3) empacota e grava o WAV (arquivo .parcial até terminar)
        log(t("Gravando o WAV..."))
        w = wave.open(wav_tmp, "wb")
        try:
            w.setnchannels(1)
            w.setsampwidth(BYTES_AMOSTRA)
            w.setframerate(TAXA_AMOSTRAS)
            for i, (h, arq) in enumerate(blocos):
                tarefa.checar()
                seg = _ler(arq)
                bloco = struct.pack(">5I", MARCADOR, len(seg), LB, len(h), MARCADOR) + h + seg
                w.writeframesraw(bloco + b"\0" * (LB - len(bloco)))
                progresso(85.0 + 5.0 * (i + 1) / len(blocos), t("Gravando WAV"))
        finally:
            w.close()
        os.replace(wav_tmp, saida)
        log(t("WAV gravado: {c}", c=saida))

        # 4) conferência
        progresso(90.0, t("Conferindo"))
        conf = conferir(saida, ferr, frames_esperados=total, tolerancia=2 if modo == "converter" else 0,
                        frames_filme=frames_filme, log=log)
    except BaseException:
        if os.path.exists(wav_tmp):
            os.remove(wav_tmp)
        raise
    finally:
        if manter_temporarios:
            log(t("Arquivos temporários mantidos em: {c}", c=tmp))
        else:
            shutil.rmtree(tmp, ignore_errors=True)

    v = conf["verificacoes"]
    if estouros:
        v.insert(0, ("Blocos recodificados", ATENCAO,
                     t("{n} bloco(s) não cabiam e foram recodificados com taxa menor: {lista}", n=len(estouros),
                       lista="; ".join(t("bloco {b} ({tc}) {o} -> {f} bytes a {taxa} kb/s", b=e["bloco"], tc=e["tc"],
                                         o=e["bytes_original"], f=e["bytes_final"], taxa=e["taxa"])
                                       for e in estouros))))
    if modo == "converter":
        v.insert(0, ("Taxa de quadros da origem", ATENCAO,
                     t("{fps:.3f} fps convertido para 24 fps (frames descartados/repetidos)", fps=float(info["fps"]))))
    rel = {
        "data": datetime.now().strftime(t("%d/%m/%Y %H:%M")),
        "entrada": info, "saida": saida, "relatorio": caminho_relatorio(saida),
        "ajustes": {"qualidade": qualidade, "taxa_kbps": taxa, "cor": cor, "filtro": filtro, "enquadramento": enq,
                    "frames_filme": frames_filme},
        "ffmpeg": versao, "modo_quadros": modo, "frames_esperados": total, "avisos": avisos,
        "estouros": estouros, "velocidade_fps": velocidade, "tempo_total": time.time() - inicio,
        "conferencia": conf, "veredito": veredito(v),
    }
    escrever_relatorio(rel)
    progresso(100.0, t("Concluído"))
    log(t(rel["veredito"]))
    return rel


def _linhas_verificacoes(v):
    return [f"  [{t(s)}] {t(item)}: {det}" for item, s, det in v]


def escrever_relatorio(rel):
    e, a, c = rel["entrada"], rel["ajustes"], rel["conferencia"]
    modo_txt = {"igual": t("24 fps, sem alteração"),
                "conformar": t("23,976 conformado quadro a quadro para 24 fps"),
                "converter": t("convertido para 24 fps com descarte/repetição de frames")}[rel["modo_quadros"]]
    enq = a.get("enquadramento") or ENQ_PADRAO
    enq_txt = t("automático (cabe inteiro, centralizado)") if enq == ENQ_PADRAO else \
        t("zoom {z:.0f}%, deslocamento {dx:+d}, {dy:+d} px", z=enq["zoom"] * 100, dx=enq["dx"], dy=enq["dy"])
    qual = t("boa (deadline good, speed 2)") if a["qualidade"] == "boa" else t("rápida (realtime, speed 6)")
    ff = a["frames_filme"] if a["frames_filme"] is not None else t("não informado")
    L = [t("RELATÓRIO - LIBRAS PARA DCP (ISDCF Doc13, canal 15)"), "=" * 52, t("Data: {d}", d=rel["data"]), "",
         t("ENTRADA"), t("  Arquivo: {c}", c=e["arquivo"]), f"  Codec: {e['codec']} ({e['pix_fmt']})",
         t("  Resolução: {l}x{a}", l=e["largura"], a=e["altura"]),
         t("  Taxa de quadros: {n}/{d} ({f:.3f} fps)", n=e["fps"].numerator, d=e["fps"].denominator, f=float(e["fps"])),
         t("  Frames: {f}", f=e["frames"]) + (t(" (estimado)") if e["frames_estimado"] else ""),
         t("  Duração: {d:.3f} s", d=e["duracao"]), "",
         t("AJUSTES"), t("  Qualidade: {q}", q=qual), t("  Taxa de bits: {b} kb/s", b=a["taxa_kbps"]),
         t("  Cor das faixas: {c}", c=a["cor"]), t("  Enquadramento: {e}", e=enq_txt),
         t("  Taxa de quadros: {m}", m=modo_txt), t("  Filtro: {f}", f=a["filtro"]),
         t("  Frames do filme informados: {f}", f=ff), f"  ffmpeg: {rel['ffmpeg']}", "",
         t("SAÍDA"), f"  WAV: {rel['saida']}",
         t("  Blocos: {b}  |  Frames: {f}  |  Duração do WAV: {d:.3f} s", b=c.get("blocos"), f=c.get("frames"),
           d=c.get("duracao_wav", 0)),
         t("  Velocidade de codificação: {v:.1f} frames/s  |  Tempo total: {s:.0f} s", v=rel["velocidade_fps"],
           s=rel["tempo_total"])]
    if rel["avisos"]:
        L += ["", t("OBSERVAÇÕES")] + [f"  - {x}" for x in rel["avisos"]]
    L += ["", t("CONFERÊNCIA")] + _linhas_verificacoes(c["verificacoes"]) + ["", t("VEREDITO: ") + t(rel["veredito"]), ""]
    with open(rel["relatorio"], "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return rel["relatorio"]


def texto_conferencia(c, veredito_final=None):
    L = [t("Arquivo: {c}", c=c["wav"])] + _linhas_verificacoes(c["verificacoes"]) + \
        [t("VEREDITO: ") + t(veredito_final or c["veredito"])]
    return "\n".join(L)


# ---------------------------------------------------------------- vídeo dentro do WAV (player e exportação)

def indice_blocos(caminho):
    """Lê só os 20 bytes de cada bloco. Devolve (fmt, lista) com (início do cabeçalho EBML, Le, Lv) por bloco,
    ou None no lugar de um bloco ilegível. Rápido mesmo num longa (não lê o vídeo)."""
    fmt = ler_formato_wav(caminho)
    lista = []
    with open(caminho, "rb") as f:
        for k in range(fmt["data_len"] // LB):
            pos = fmt["data_ini"] + k * LB
            f.seek(pos)
            m1, lv, lb, le, m2 = struct.unpack(">5I", f.read(CAB))
            ok = m1 == MARCADOR and m2 == MARCADOR and lb == LB and le and lv and CAB + le + lv <= LB
            lista.append((pos + CAB, le, lv) if ok else None)
    return fmt, lista


def tem_codificador(ferr, nome):
    r = subprocess.run([ferr["ffmpeg"], "-hide_banner", "-encoders"], capture_output=True, text=True,
                       errors="replace", **_kw_processo())
    return any(linha.split()[1:2] == [nome] for linha in r.stdout.splitlines())


def exportar_mp4(wav, destino, ferr, sobrescrever=False, tarefa=None, progresso=None):
    """WAV -> .mp4 H.264 (recodifica o VP9). Para assistir em qualquer player ou mandar para aprovação."""
    if os.path.exists(destino) and not sobrescrever:
        raise ErroLibras(t("O arquivo já existe: {c}", c=destino))
    if not tem_codificador(ferr, "libx264"):
        raise ErroLibras(t("Este ffmpeg não tem o codificador H.264 (libx264). Use um ffmpeg completo ou exporte em WebM."))
    tarefa = tarefa or Tarefa()
    progresso = progresso or (lambda p: None)
    pasta = pasta_temporaria("libras_mp4_")
    try:
        webm = os.path.join(pasta, "libras.webm")
        r = extrair(wav, webm)
        total = r["blocos"] * FRAMES_BLOCO
        tmp = os.path.join(pasta, "saida.mp4")
        cmd = [ferr["ffmpeg"], "-i", webm, "-map", "0:v:0", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
               "-pix_fmt", "yuv420p", "-r", str(FPS), "-movflags", "+faststart", "-an", tmp]
        feitos = tarefa.rodar_ffmpeg(cmd, os.path.join(pasta, "ffmpeg.log"), total,
                                     lambda fr: progresso(min(100.0, 100.0 * fr / max(total, 1))))
        if os.path.exists(destino):
            os.remove(destino)
        shutil.move(tmp, destino)
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    return {"blocos": r["blocos"], "blocos_com_erro": r["blocos_com_erro"], "frames": feitos, "destino": destino}


def texto_exportacao(r):
    return t("{n} blocos ({f} frames) exportados para {c}", n=r["blocos"], f=r.get("frames", "?"), c=r["destino"]) + \
        (t(" ({n} com erro)", n=r["blocos_com_erro"]) if r["blocos_com_erro"] else "")


# ---------------------------------------------------------------- linha de comando

def main(argv=None):
    try:
        sys.stdout.reconfigure(errors="replace")
        sys.stderr.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(prog="libras_dcp", description="Converte vídeo de Libras no WAV do canal 15 do DCP (ISDCF Doc13).")
    ap.add_argument("--ffmpeg", metavar="PASTA", help="pasta com ffmpeg/ffprobe/ffplay (padrão: automático)")
    ap.add_argument("--idioma", choices=["pt", "en"], default="pt", help="idioma das mensagens e do relatório")
    sub = ap.add_subparsers(dest="comando", required=True)
    c = sub.add_parser("converter", help="converte um vídeo em WAV")
    c.add_argument("entrada")
    c.add_argument("-o", "--saida", help=f"WAV de saída (padrão: nome da entrada + {SUFIXO_SAIDA}.wav)")
    c.add_argument("--qualidade", choices=["boa", "rapida"], default="boa")
    c.add_argument("--taxa", type=int, default=TAXA_PADRAO, help="kb/s, até 1000 (padrão 576)")
    c.add_argument("--cor", default="preto", help="cor das faixas: preto, branco, cinza ou #RRGGBB")
    c.add_argument("--frames-filme", help="frames do filme ou HH:MM:SS:FF a 24 fps, para comparar a duração")
    c.add_argument("--zoom", type=float, default=100.0, help="tamanho da imagem em %% (100 = cabe inteira no quadro)")
    c.add_argument("--posicao", default="0:0", metavar="X:Y", help="deslocamento em pixels a partir do centro")
    c.add_argument("--manter-temporarios", action="store_true")
    c.add_argument("--sobrescrever", action="store_true")
    c.add_argument("--capacidade-teste", type=int, help=argparse.SUPPRESS)
    f = sub.add_parser("conferir", help="confere um WAV já gerado")
    f.add_argument("wav")
    f.add_argument("--frames-filme")
    x = sub.add_parser("extrair", help="extrai o vídeo de um WAV: .webm (VP9 original) ou .mp4 (H.264)")
    x.add_argument("wav")
    x.add_argument("-o", "--saida")
    x.add_argument("--formato", choices=["webm", "mp4"], help="padrão: pela extensão de --saida, senão webm")
    x.add_argument("--sobrescrever", action="store_true")
    tp = sub.add_parser("tocar", help="toca o vídeo de um WAV no ffplay")
    tp.add_argument("wav")
    a = ap.parse_args(argv)
    import idiomas
    idiomas.definir(a.idioma)

    try:
        if a.comando == "converter":
            ultimo = [-10.0]

            def prog(p, etapa):
                if p - ultimo[0] >= 5 or p >= 100:
                    ultimo[0] = p
                    print(f"  {p:5.1f}%  {etapa}", flush=True)

            try:
                dx, dy = (int(v) for v in a.posicao.replace(",", ":").split(":"))
            except ValueError:
                raise ErroLibras(t("Posição inválida: use X:Y em pixels, por exemplo 0:-40."))
            rel = converter(a.entrada, a.saida, a.qualidade, a.taxa, a.cor, ler_frames_filme(a.frames_filme),
                            a.manter_temporarios, a.sobrescrever, a.ffmpeg, prog, lambda m: print(m, flush=True),
                            capacidade_teste=a.capacidade_teste,
                            enquadramento={"zoom": a.zoom / 100.0, "dx": dx, "dy": dy})
            print("\n" + texto_conferencia(rel["conferencia"], rel["veredito"]))
            print(t("Relatório: {c}", c=rel["relatorio"]))
            return 1 if rel["veredito"].startswith("REPROVADO") else 0
        ferr = localizar_ferramentas(a.ffmpeg)
        if a.comando == "conferir":
            r = conferir(a.wav, ferr, frames_filme=ler_frames_filme(a.frames_filme), log=print)
            print(texto_conferencia(r))
            return 1 if r["veredito"].startswith("REPROVADO") else 0
        if a.comando == "extrair":
            formato = a.formato or ("mp4" if (a.saida or "").lower().endswith(".mp4") else "webm")
            destino = a.saida or os.path.splitext(a.wav)[0] + "." + formato
            if formato == "mp4":
                r = exportar_mp4(a.wav, destino, ferr, a.sobrescrever)
            else:
                r = extrair(a.wav, destino, a.sobrescrever)
            print(texto_exportacao(r))
            return 0
        if a.comando == "tocar":
            tocar(a.wav, ferr, esperar=True)
            return 0
    except KeyboardInterrupt:
        print(t("Interrompido."), file=sys.stderr)
        return 130
    except ErroLibras as e:
        print(t("ERRO: {e}", e=e), file=sys.stderr)
        return 1
    except OSError as e:
        print(t("ERRO de arquivo: {e}", e=e), file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
