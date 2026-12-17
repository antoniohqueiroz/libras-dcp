#!/usr/bin/env python3
"""Monta a pasta final "dist/Libras para DCP" (o .exe + app/ com o Python portátil).

Uso:  python ferramentas/montar.py
Só usa a biblioteca padrão. Roda em Windows, Linux ou macOS; o resultado é sempre para Windows 64 bits.
O lançador (.exe) já vem compilado em lancador/; para recompilar, veja lancador/COMPILAR.md.
"""
import hashlib
import os
import shutil
import sys
import tarfile
import urllib.parse
import urllib.request
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Python portátil (python-build-standalone, astral-sh). Ao atualizar, troque os três valores juntos.
PBS_TAG = "20261215"
PBS_ARQUIVO = "cpython-3.13.18+20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz"
PBS_SHA256 = "8eeb270d51cc9cd544cb6c314719f170b251859b61016ec7915494d016ef5932"
PBS_URL = f"https://github.com/astral-sh/python-build-standalone/releases/download/{PBS_TAG}/" + urllib.parse.quote(PBS_ARQUIVO)

NOME = "Libras para DCP"
ARQUIVOS_APP = ["libras_dcp.py", "libras_dcp_gui.py", "reprodutor.py", "idiomas.py", "teste_libras_dcp.py",
                "icone.ico", "icone.png"]
# o que sai do Python portátil para a pasta ficar menor (nada disso é usado pelo programa)
REMOVER = ["include", "libs", "Scripts", "Lib/test", "Lib/idlelib", "Lib/ensurepip", "Lib/turtledemo", "Lib/venv",
           "Lib/pydoc_data", "tcl/nmake", "tcl/tix8.4.3", "tcl/tk8.6/demos", "tcl/tk8.6/images"]


def baixar_python(cache):
    os.makedirs(cache, exist_ok=True)
    destino = os.path.join(cache, PBS_ARQUIVO)
    if not os.path.isfile(destino):
        print("Baixando", PBS_URL)
        urllib.request.urlretrieve(PBS_URL, destino + ".parcial")
        os.replace(destino + ".parcial", destino)
    h = hashlib.sha256()
    with open(destino, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    if h.hexdigest() != PBS_SHA256:
        os.remove(destino)
        sys.exit("ERRO: o SHA-256 do Python baixado não confere; arquivo apagado. Rode de novo.")
    return destino


def main():
    dist = os.path.join(RAIZ, "dist")
    pasta = os.path.join(dist, NOME)
    app = os.path.join(pasta, "app")
    if os.path.isdir(pasta):
        shutil.rmtree(pasta)
    os.makedirs(os.path.join(app, "ffmpeg"))
    for nome in ARQUIVOS_APP:
        shutil.copy2(os.path.join(RAIZ, "app", nome), app)
    shutil.copy2(os.path.join(RAIZ, "app", "ffmpeg", "LEIA.txt"), os.path.join(app, "ffmpeg"))
    shutil.copy2(os.path.join(RAIZ, "lancador", NOME + ".exe"), pasta)
    for nome in ["LICENSE", "NOTICE"]:  # a GPL pede a licença junto com o programa distribuído
        shutil.copy2(os.path.join(RAIZ, nome), os.path.join(pasta, nome + ".txt"))
    manual = os.path.join(RAIZ, "docs", "Manual de uso.pdf")
    if os.path.isfile(manual):
        shutil.copy2(manual, pasta)
    else:
        print("Aviso: docs/Manual de uso.pdf ainda não existe; a pasta sai sem o manual.")

    with tarfile.open(baixar_python(os.path.join(RAIZ, ".cache"))) as t:
        try:
            t.extractall(app, filter="data")
        except TypeError:  # Python anterior a 3.12
            t.extractall(app)
    py = os.path.join(app, "python")
    for rel in REMOVER:
        shutil.rmtree(os.path.join(py, *rel.split("/")), ignore_errors=True)
    for base, pastas, arquivos in os.walk(py):
        for d in [d for d in pastas if d == "__pycache__" or d.startswith(("pip", "setuptools"))]:
            if d == "__pycache__" or os.path.basename(base) == "site-packages":
                shutil.rmtree(os.path.join(base, d), ignore_errors=True)
                pastas.remove(d)
        for a in arquivos:
            if (base.endswith("DLLs") and a.startswith(("_test", "_ctypes_test"))) or                (os.path.basename(base) == "tcl" and a.endswith((".lib", ".sh"))):
                os.remove(os.path.join(base, a))

    zip_final = os.path.join(dist, NOME + ".zip")
    if os.path.isfile(zip_final):
        os.remove(zip_final)
    with zipfile.ZipFile(zip_final, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for base, _, arquivos in os.walk(pasta):
            for a in arquivos:
                c = os.path.join(base, a)
                z.write(c, os.path.relpath(c, dist))
    print("Pronto:", pasta)
    print("Zip:   ", zip_final, f"({os.path.getsize(zip_final) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
