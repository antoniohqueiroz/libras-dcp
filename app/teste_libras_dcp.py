#!/usr/bin/env python3
"""Testes automáticos do conversor Libras para DCP. Rodar: python3 teste_libras_dcp.py"""

import glob
import os
import py_compile
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import wave

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import libras_dcp as m  # noqa: E402

FERR = m.localizar_ferramentas()
TMP = tempfile.mkdtemp(prefix="teste_libras_")


def gerar(nome, lavfi, frames=None, dur=None, codec=("-c:v", "ffv1")):
    caminho = os.path.join(TMP, nome)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    lim = ["-frames:v", str(frames)] if frames else ["-t", str(dur)]
    subprocess.run([FERR["ffmpeg"], "-v", "error", "-y", "-f", "lavfi", "-i", lavfi] + lim + list(codec) + [caminho],
                   check=True)
    return caminho


def conv(entrada, **kw):
    kw.setdefault("qualidade", "rapida")
    kw.setdefault("sobrescrever", True)
    return m.converter(entrada, **kw)


def status(rel, item):
    return [s for i, s, _ in rel["conferencia"]["verificacoes"] if i == item]


def decode_como_perl(wav):
    """Espelha o decode-vp9-wav: varre o WAV inteiro (inclusive o cabeçalho RIFF), lendo 20 bytes;
    se os marcadores batem, lê Le + Lv, pula o resto do bloco; senão volta 19 bytes e tenta de novo."""
    dados = m._ler(wav)
    pos, n, out = 0, 0, bytearray()
    while pos + 20 <= len(dados):
        m1, lv, lb, le, m2 = struct.unpack(">5I", dados[pos:pos + 20])
        pos += 20
        if m1 == 0xFFFFFFFF and m2 == 0xFFFFFFFF:
            n += 1
            hdr, seg = dados[pos:pos + le], dados[pos + le:pos + le + lv]
            pos += lb - 20
            if n == 1:
                out += hdr
            out += seg
            continue
        pos += 1 - 20
    return bytes(out), n


class TesteLibras(unittest.TestCase):

    def test_01_480x640_24fps_10s(self):
        e = gerar("t1.mov", "testsrc2=s=480x640:r=24", dur=10, codec=("-c:v", "prores", "-pix_fmt", "yuv422p10le"))
        rel = conv(e, qualidade="boa")
        wav = rel["saida"]
        self.assertTrue(os.path.isfile(rel["relatorio"]))
        c = rel["conferencia"]
        self.assertEqual(c["blocos"], 5)
        self.assertEqual(c["frames"], 240)
        with wave.open(wav, "rb") as w:
            self.assertEqual((w.getnchannels(), w.getframerate(), w.getsampwidth()), (1, 48000, 3))
            self.assertAlmostEqual(w.getnframes() / 48000, 10.0)
        blocos = list(m.iterar_blocos(wav))
        self.assertEqual(len(blocos), 5)
        for b in blocos:
            self.assertEqual(b["erros"], [])
            self.assertEqual(b["lb"], 288000)
        self.assertTrue(rel["veredito"].startswith("APROVADO:"), rel["veredito"])
        print(f"\n  [info] modo boa: {rel['velocidade_fps']:.1f} frames/s")
        # CLI: sem --sobrescrever deve recusar e sair com código != 0
        self.assertNotEqual(m.main(["converter", e, "-o", wav]), 0)
        self.assertEqual(m.main(["conferir", wav]), 0)

    def test_02_paisagem_1080(self):
        e = gerar("t2.mov", "testsrc2=s=1920x1080:r=24", frames=100)
        rel = conv(e)
        self.assertEqual(rel["conferencia"]["frames"], 100)
        self.assertEqual(status(rel, "Vídeo extraído"), ["OK"])
        webm = os.path.join(TMP, "t2.webm")
        m.extrair(rel["saida"], webm, sobrescrever=True)
        px = subprocess.run([FERR["ffmpeg"], "-v", "error", "-i", webm, "-frames:v", "1", "-vf", "format=gray",
                             "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        self.assertEqual(len(px), 480 * 640)
        self.assertLess(px[0], 24, "faixa superior deveria ser preta")
        self.assertGreater(max(px[480 * 320:480 * 321]), 60, "meio da imagem deveria ter conteúdo")

    def test_03_23976_conformado(self):
        e = gerar("t3.mov", "testsrc2=s=480x640:r=24000/1001", frames=173)
        rel = conv(e)
        self.assertEqual(rel["modo_quadros"], "conformar")
        self.assertEqual(rel["conferencia"]["frames"], 173)
        self.assertEqual(status(rel, "Taxa de quadros"), ["OK"])
        self.assertTrue(any("23,976" in a for a in rel["avisos"]))

    def test_04_30fps_convertido(self):
        e = gerar("t4.mov", "testsrc2=s=480x640:r=30", dur=6)
        rel = conv(e)
        self.assertEqual(rel["modo_quadros"], "converter")
        self.assertEqual(rel["conferencia"]["frames"], 144)
        self.assertTrue(any(a.startswith("ATENÇÃO") for a in rel["avisos"]))
        self.assertEqual(status(rel, "Taxa de quadros da origem"), ["ATENÇÃO"])

    def test_05_duracao_nao_multipla(self):
        e = gerar("t5.mov", "testsrc2=s=480x640:r=24", dur=7)
        rel = conv(e, frames_filme=170)
        c = rel["conferencia"]
        self.assertEqual((c["blocos"], c["frames"]), (4, 168))
        ult = list(m.iterar_blocos(rel["saida"]))[-1]
        prim = list(m.iterar_blocos(rel["saida"]))[0]
        self.assertLess(ult["lv"], prim["lv"])
        self.assertEqual(status(rel, "Último bloco"), ["OK"])
        self.assertEqual(status(rel, "Frames x filme"), ["ATENÇÃO"])  # 168 x 170

    def test_06a_estouro_natural(self):
        e = gerar("t6.mkv", "testsrc2=s=480x640:r=24,noise=alls=40:allf=t", dur=8)
        rel = conv(e, taxa=1000)
        print(f"\n  [info] estouro natural a 1000 kb/s com ruído: {rel['estouros']}")
        if rel["estouros"]:
            self.assertEqual(status(rel, "Blocos recodificados"), ["ATENÇÃO"])
        self.assertEqual(rel["conferencia"]["frames"], 192)
        self.assertFalse(rel["veredito"].startswith("REPROVADO"))

    def test_06b_estouro_forcado_no_meio(self):
        e = gerar("t6b.mov", "testsrc2=s=480x640:r=24", dur=8)
        normal = conv(e, saida=os.path.join(TMP, "t6b_normal.wav"))
        tamanhos = [b["lv"] for b in m.iterar_blocos(normal["saida"])]
        cap = sorted(tamanhos)[-2] - 1  # força pelo menos os 2 maiores a recodificar
        rel = conv(e, capacidade_teste=cap)
        self.assertGreaterEqual(len(rel["estouros"]), 2)
        for b in m.iterar_blocos(rel["saida"]):
            self.assertLessEqual(b["lv"], cap)
        self.assertEqual(rel["conferencia"]["frames"], 192)
        self.assertEqual(status(rel, "Quadros-chave"), ["OK"])
        # o trecho recodificado tem que mostrar os mesmos frames (PSNR alto contra a versão normal)
        a, b = os.path.join(TMP, "6a.webm"), os.path.join(TMP, "6b.webm")
        m.extrair(normal["saida"], a, True)
        m.extrair(rel["saida"], b, True)
        r = subprocess.run([FERR["ffmpeg"], "-i", b, "-i", a, "-lavfi", "[0][1]psnr", "-f", "null", "-"],
                           capture_output=True, text=True)
        psnr_min = float(r.stderr.split("min:")[1].split()[0])
        self.assertGreater(psnr_min, 25, "frames recodificados desalinhados")

    def test_07_caminho_com_acentos(self):
        e = gerar(os.path.join("02 - EDIÇÃO", "ACESSIBILIDADES", "[Libras] Filme de Teste.mov"),
                  "testsrc2=s=480x640:r=24", dur=4)
        rel = conv(e)
        self.assertTrue(rel["saida"].endswith("[Libras] Filme de Teste_SLVS_ch15.wav"))
        self.assertTrue(os.path.isfile(rel["saida"]))
        self.assertTrue(os.path.isfile(m.caminho_relatorio(rel["saida"])))
        self.assertEqual(rel["conferencia"]["frames"], 96)

    def test_08_detecta_corrupcao(self):
        e = gerar("t8.mov", "testsrc2=s=480x640:r=24", dur=6)
        rel = conv(e)
        ruim = os.path.join(TMP, "t8_ruim.wav")
        shutil.copy(rel["saida"], ruim)
        ini = m.ler_formato_wav(ruim)["data_ini"]
        with open(ruim, "r+b") as f:
            f.seek(ini + 288000 + 2)  # marcador do bloco 2
            f.write(b"\x00\x13")
        c = m.conferir(ruim, FERR)
        st = {i: s for i, s, _ in c["verificacoes"]}
        self.assertEqual(st["Cabeçalhos dos blocos"], "ERRO")
        self.assertTrue(c["veredito"].startswith("REPROVADO"))
        self.assertNotEqual(m.main(["conferir", ruim]), 0)

    def test_09_compatibilidade_com_decode_perl(self):
        e = gerar("t9.mov", "testsrc2=s=480x640:r=24", dur=5)
        rel = conv(e)
        meu = os.path.join(TMP, "t9.webm")
        m.extrair(rel["saida"], meu, True)
        stream, n = decode_como_perl(rel["saida"])
        self.assertEqual(n, 3)
        self.assertEqual(m._ler(meu), stream)
        # WAV embrulhado pelo ffmpeg como no encode-vp9-wav (WAVE_FORMAT_EXTENSIBLE) também tem que ser aceito
        pcm, ref = os.path.join(TMP, "t9.pcm"), os.path.join(TMP, "t9_ref.wav")
        f = m.ler_formato_wav(rel["saida"])
        with open(pcm, "wb") as out:
            out.write(m._ler(rel["saida"])[f["data_ini"]:f["data_ini"] + f["data_len"]])
        subprocess.run([FERR["ffmpeg"], "-v", "error", "-y", "-ac", "1", "-ar", "48000", "-f", "s24le",
                        "-acodec", "pcm_s24le", "-i", pcm, "-codec:a", "copy", ref], check=True)
        c = m.conferir(ref, FERR)
        self.assertTrue(c["veredito"].startswith("APROVADO:"), c["verificacoes"])

    def test_10_cancelamento(self):
        e = gerar("t10.mov", "testsrc2=s=480x640:r=24", dur=30)
        saida = os.path.join(TMP, "t10.wav")
        antes = set(glob.glob(os.path.join(tempfile.gettempdir(), "libras_dcp_*")))
        t = m.Tarefa()
        res = {}

        def prog(p, etapa):
            if p > 10 and not t.evento.is_set():
                threading.Thread(target=t.cancelar).start()

        def rodar():
            try:
                m.converter(e, saida, qualidade="boa", tarefa=t, progresso=prog)
                res["r"] = "terminou"
            except m.Cancelado:
                res["r"] = "cancelado"
        th = threading.Thread(target=rodar)
        inicio = time.time()
        th.start()
        th.join(120)
        self.assertEqual(res.get("r"), "cancelado")
        self.assertLess(time.time() - inicio, 60)
        self.assertFalse(os.path.exists(saida))
        self.assertFalse(os.path.exists(saida + ".parcial"))
        self.assertFalse(os.path.exists(m.caminho_relatorio(saida)))
        depois = set(glob.glob(os.path.join(tempfile.gettempdir(), "libras_dcp_*")))
        self.assertEqual(depois - antes, set(), "pasta temporária não foi apagada")

    def test_12_enquadramento(self):
        # 1920x1080 em "preencher": cobre o quadro todo, sem faixa preta em cima
        e = gerar("t12.mov", "testsrc2=s=1920x1080:r=24", frames=48)
        info = m.analisar_video(e, FERR)
        z = m.zoom_preencher(1920, 1080)
        self.assertAlmostEqual(z, (640 / 1080) / (480 / 1920))
        rel = conv(e, enquadramento={"zoom": z, "dx": 0, "dy": 0})
        self.assertTrue(rel["veredito"].startswith("APROVADO"), rel["veredito"])
        webm = os.path.join(TMP, "t12.webm")
        m.extrair(rel["saida"], webm, sobrescrever=True)
        px = subprocess.run([FERR["ffmpeg"], "-v", "error", "-i", webm, "-frames:v", "1", "-vf", "format=gray",
                             "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        self.assertGreater(max(px[:480 * 4]), 40, "com 'preencher' não deveria haver faixa em cima")
        # deslocado para a direita: a faixa aparece à esquerda
        f = m.filtro_enquadramento(info, "preto", {"zoom": 1.0, "dx": 0, "dy": 100})
        self.assertTrue(any(p.startswith("pad=") for p in f))
        with self.assertRaises(m.ErroLibras):
            m.filtro_enquadramento(info, "preto", {"zoom": 1.0, "dx": 2000, "dy": 0})
        self.assertEqual(m.filtro_enquadramento({"largura": 480, "altura": 640}, "preto"), [])

    def test_13_exportar_mp4_e_player(self):
        e = gerar("t13.mov", "testsrc2=s=480x640:r=24", dur=5)
        rel = conv(e)
        if not m.tem_codificador(FERR, "libx264"):
            self.skipTest("ffmpeg sem libx264")
        mp4 = os.path.join(TMP, "t13.mp4")
        r = m.exportar_mp4(rel["saida"], mp4, FERR, sobrescrever=True)
        d = m._ffprobe_json(FERR, ["-count_frames", "-select_streams", "v:0", "-show_entries",
                                   "stream=codec_name,width,height,nb_read_frames,r_frame_rate", mp4])["streams"][0]
        self.assertEqual((d["codec_name"], d["width"], d["height"], d["r_frame_rate"]), ("h264", 480, 640, "24/1"))
        self.assertEqual(int(d["nb_read_frames"]), 120)
        self.assertEqual(r["blocos"], 3)
        # fonte do player: total exato de frames e quadro avulso no fim do vídeo
        import reprodutor
        f = reprodutor.FonteWav(rel["saida"], FERR)
        self.assertEqual(f.total, 120)
        q, _ = f.quadro(119)
        self.assertEqual(len(q), reprodutor.TAM_QUADRO)
        proc, primeiro = f.fluxo(50)
        self.assertEqual(primeiro, 48)
        n = 0
        while proc.stdout.read(reprodutor.TAM_QUADRO):
            n += 1
        proc.wait()
        proc.stdout.close()
        self.assertEqual(n, 120 - 48)
        fv = reprodutor.FonteVideo(e, m.analisar_video(e, FERR), FERR, None, "preto")
        q, enq = fv.quadro(60)
        self.assertEqual(len(q), reprodutor.TAM_QUADRO)

    def test_traducoes(self):
        import ast
        import idiomas
        faltam = []
        for nome in ("libras_dcp.py", "libras_dcp_gui.py", "reprodutor.py"):
            with open(os.path.join(AQUI, nome), encoding="utf-8") as arq:
                arvore = ast.parse(arq.read())
            for n in ast.walk(arvore):
                if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "t" and n.args \
                        and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str) \
                        and n.args[0].value not in idiomas.EN:
                    faltam.append(f"{nome}:{n.lineno}: {n.args[0].value!r}")
        self.assertEqual(faltam, [], "textos sem tradução em idiomas.EN")
        idiomas.definir("en")
        try:
            self.assertEqual(idiomas.t("Quadro {n} de {total}", n=1, total=2), "Frame 1 of 2")
        finally:
            idiomas.definir("pt")

    def test_11_validacoes(self):
        e = gerar("t11.mov", "testsrc2=s=480x640:r=24", dur=2)
        with self.assertRaises(m.ErroLibras):
            m.converter(e, taxa=1001)
        self.assertEqual(m.ler_frames_filme("00:01:00:12"), 1452)
        self.assertEqual(m.ler_frames_filme("1500"), 1500)
        self.assertIsNone(m.ler_frames_filme(""))
        with self.assertRaises(m.ErroLibras):
            m.localizar_ferramentas("/pasta/que/nao/existe")


class TesteArquivos(unittest.TestCase):

    def test_compilacao(self):
        for nome in ("libras_dcp.py", "libras_dcp_gui.py", "teste_libras_dcp.py", "reprodutor.py", "idiomas.py"):
            py_compile.compile(os.path.join(AQUI, nome), doraise=True)

    def test_interface(self):
        # precisa de um Python com tkinter; usa o atual ou procura outro
        candidatos = [sys.executable] + [p for p in ("/usr/bin/python3.12", "/usr/bin/python3") if os.path.exists(p)]
        py = next((p for p in candidatos if subprocess.run([p, "-c", "import tkinter"], capture_output=True).returncode == 0), None)
        if not py:
            self.skipTest("nenhum Python com tkinter")
        r = subprocess.run([py, "-c", "import libras_dcp_gui"], cwd=AQUI, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)  # importa sem display
        if os.name == "nt":
            r = subprocess.run([py, "-c", "import libras_dcp_gui as g; g.main(fechar_apos_ms=3000)"],
                               cwd=AQUI, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
        elif shutil.which("xvfb-run"):
            r = subprocess.run(["xvfb-run", "-a", py, "-c", "import libras_dcp_gui as g; g.main(fechar_apos_ms=3000)"],
                               cwd=AQUI, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
