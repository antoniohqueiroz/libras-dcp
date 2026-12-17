#!/usr/bin/env python3
"""Confere o canal 15 (Libras) de um DCP pronto.

Uso:  python ferramentas/conferir_dcp.py PASTA_DO_DCP [WAV_ORIGINAL]

1. Acha o MXF de áudio do DCP e lê o canal 15 sem nenhuma conversão (ffmpeg -c:a copy, em pedaços,
   então serve para um longa).
2. Se o WAV original for informado, compara byte a byte: o empacotador do DCP não pode ter mexido
   em nenhum bit (ganho, dither, reamostragem estragam o vídeo).
3. Grava o canal 15 como WAV ao lado (canal15_do_dcp.wav) e roda a conferência do Libras para DCP nele.
4. Mostra o que a CPL diz sobre o canal (MainSoundConfiguration e extensão SignLanguageVideo).

Só biblioteca padrão; precisa do ffmpeg. DCP criptografado não funciona (o áudio precisa estar aberto).
"""
import glob
import os
import re
import subprocess
import sys
import wave

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "app"))
import libras_dcp as motor  # noqa: E402

CANAL = 15


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    pasta = sys.argv[1]
    original = sys.argv[2] if len(sys.argv) > 2 else None
    ferr = motor.localizar_ferramentas()

    for cpl in glob.glob(os.path.join(pasta, "*.xml")):
        texto = open(cpl, encoding="utf-8", errors="replace").read()
        if "CompositionPlaylist" not in texto:
            continue
        print("CPL:", os.path.basename(cpl))
        for m in re.findall(r"<(?:\w+:)?MainSoundConfiguration>(.*?)</", texto):
            canais = m.split("/", 1)[-1].split(",")
            rotulo = canais[CANAL - 1] if len(canais) >= CANAL else "(não existe)"
            print(f"  MainSoundConfiguration: {m}\n  canal {CANAL}: {rotulo}"
                  + ("" if rotulo == "SLVS" else "  <-- esperado SLVS"))
        if "isdcf.com/2017/10/SignLanguageVideo" in texto:
            idioma = re.search(r"SignLanguageVideo.*?<(?:\w+:)?Value>(.*?)</", texto, re.S)
            print("  extensão SignLanguageVideo: sim, idioma", idioma.group(1) if idioma else "?")
        else:
            print("  extensão SignLanguageVideo: NÃO (o Doc13 pede, com o idioma; ex.: bzs para Libras)")

    mxfs = []
    for arq in glob.glob(os.path.join(pasta, "*.mxf")):
        try:
            d = motor._ffprobe_json(ferr, ["-select_streams", "a:0", "-show_entries", "stream=channels,codec_name", arq])
        except motor.ErroLibras:
            continue
        if d.get("streams"):
            mxfs.append((arq, d["streams"][0]))
    if not mxfs:
        sys.exit("Nenhum MXF de áudio legível na pasta (DCP criptografado?).")
    for arq, s in mxfs:
        print(f"\nÁudio: {os.path.basename(arq)} ({s['codec_name']}, {s['channels']} canais)")
        if s["channels"] < CANAL:
            print(f"  só {s['channels']} canais: não há canal {CANAL}")
            continue
        n = int(s["channels"])
        quadro = n * 3
        off = (CANAL - 1) * 3
        saida = os.path.join(pasta, "canal15_do_dcp.wav") if len(mxfs) == 1 else \
            os.path.splitext(arq)[0] + "_canal15.wav"
        p = subprocess.Popen([ferr["ffmpeg"], "-v", "error", "-i", arq, "-map", "0:a:0", "-c:a", "copy", "-f", "s24le",
                              "pipe:1"], stdout=subprocess.PIPE, **motor._kw_processo())
        ref = None
        if original:
            fmt = motor.ler_formato_wav(original)
            ref = open(original, "rb")
            ref.seek(fmt["data_ini"])
            resta_ref = fmt["data_len"]
        iguais, total, primeira_dif = True, 0, None
        sobra = b""
        with wave.open(saida, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(3)
            w.setframerate(48000)
            while True:
                bloco = p.stdout.read(quadro * 48000)
                if not bloco:
                    break
                bloco = sobra + bloco
                util = len(bloco) - len(bloco) % quadro
                bloco, sobra = bloco[:util], bloco[util:]
                c = bytearray(util // n)
                c[0::3], c[1::3], c[2::3] = bloco[off::quadro], bloco[off + 1::quadro], bloco[off + 2::quadro]
                w.writeframesraw(c)
                if ref:
                    r = ref.read(min(len(c), max(resta_ref, 0)))
                    resta_ref -= len(r)
                    if r != bytes(c[:len(r)]) or len(r) < len(c) and any(c[len(r):]):
                        if iguais:
                            primeira_dif = total + next((i for i in range(len(r)) if r[i] != c[i]), len(r))
                        iguais = False
                total += len(c)
        p.wait()
        print(f"  canal {CANAL}: {total // 3} amostras ({total / 144000:.3f} s) gravadas em {saida}")
        if ref:
            ref.close()
            if resta_ref > 0:
                iguais = False
                print(f"  o WAV original tem {resta_ref} bytes a mais que o canal do DCP")
            print("  COMPARAÇÃO BYTE A BYTE COM O ORIGINAL:", "IDÊNTICO" if iguais else
                  f"DIFERENTE (primeira diferença no byte {primeira_dif})")
        r = motor.conferir(saida, ferr)
        print("\n" + motor.texto_conferencia(r))


if __name__ == "__main__":
    main()
