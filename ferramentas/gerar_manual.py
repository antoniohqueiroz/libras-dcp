"""Gera docs/Manual de uso.pdf a partir de docs/manual/manual.html.

Usa o Microsoft Edge (ou o Google Chrome) em modo sem janela para imprimir o HTML em PDF.
Uso: python ferramentas/gerar_manual.py
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ORIGEM = RAIZ / "docs" / "manual" / "manual.html"
DESTINO = RAIZ / "docs" / "Manual de uso.pdf"

CANDIDATOS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "msedge", "microsoft-edge", "google-chrome", "chromium", "chromium-browser",
]


def navegador():
    for c in CANDIDATOS:
        if os.path.isfile(c):
            return c
        achado = shutil.which(c)
        if achado:
            return achado
    sys.exit("Não achei o Microsoft Edge nem o Google Chrome.")


def main():
    with tempfile.TemporaryDirectory() as perfil:
        cmd = [navegador(), "--headless", "--disable-gpu", "--no-first-run",
               f"--user-data-dir={perfil}", "--no-pdf-header-footer",
               f"--print-to-pdf={DESTINO}", ORIGEM.as_uri()]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    if not DESTINO.is_file():
        sys.exit("O PDF não foi gerado.")
    print(f"PDF gerado: {DESTINO} ({DESTINO.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
