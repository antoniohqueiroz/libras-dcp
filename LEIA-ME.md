# Libras para DCP

[Read in English](README.md)

Converte um vídeo de Libras no arquivo WAV que carrega esse vídeo no canal 15 da trilha de som de um DCP, conforme o [ISDCF Doc13](https://files.isdcf.com/papers/ISDCF-Doc13-Sign-Language-Video-Encoding-for-Digital-Cinema.pdf) (Sign Language Video Encoding for Digital Cinema).

![Janela principal, aba Converter](docs/captura-converter.png)

> **Estado: versão 0.1.** Os 17 testes automáticos passam no Linux (ffmpeg 6.1.1) e no Windows 11 (ffmpeg 9.0). Num DCP de teste feito no DCP-o-matic 2.18.43, o canal 15 saiu **idêntico byte a byte** ao WAV, o DCP passou na verificação da libdcp e a CPL traz o rótulo SLVS e a extensão de Libras ([detalhes](docs/validacao-dcp-o-matic.md)). O programa já foi usado para fazer DCP de filme. Falta validar numa sala de cinema com sistema de Libras.

## No DCP-o-matic

1. DCP com **16 canais** de áudio.
2. Na matriz de áudio do WAV de Libras, **desmarque o C** e marque só o canal 15 ("Sign"). O DCP-o-matic manda todo WAV mono para o central; se ficar assim, os dados tocam como ruído alto na caixa central. Ganho em 0 dB, sem fade nem processamento: qualquer mudança nas amostras estraga o vídeo.
3. Nos metadados do DCP, preencha o idioma do vídeo de Libras (`bzs`).
4. Depois de gerar o DCP (sem criptografia), confira: `python ferramentas/conferir_dcp.py "PASTA_DO_DCP" "original.wav"`. Tem que dar **IDÊNTICO** e **APROVADO**.

## O que faz

- Codifica o vídeo em VP9, 480x640, 24 fps, em pedaços de 2 segundos, e empacota cada pedaço num bloco de 288.000 bytes dentro de um WAV mono, 48 kHz, 24 bits.
- Garante o enquadramento em 480x640. Por padrão a imagem cabe inteira, centralizada, com faixas. Na prévia do enquadramento dá para dar zoom, recortar e reposicionar arrastando com o mouse um vídeo de proporção diferente; o que aparece é exatamente o que vai para o WAV.
- Toca dentro da janela tanto a origem (já enquadrada) quanto o WAV pronto, com linha do tempo, quadro a quadro e atalhos de teclado.
- Interface em português, com opção de inglês em Configurações → Idioma / Language.
- Se um pedaço passa do tamanho do bloco, recodifica só aquele trecho com taxa menor.
- Confere o resultado: formato do WAV, cabeçalho de cada bloco, número de frames contra a origem (e contra o filme, se informado) e quadros-chave a cada 48 frames.
- Grava um relatório em texto ao lado do WAV, com um veredito.
- Confere, assiste e exporta WAVs já prontos, inclusive os gerados por outras ferramentas. Exporta em MP4 (H.264, abre em qualquer player) ou WebM (o VP9 original, sem recodificar).

## Usar no Windows

Baixe o zip em [Releases](../../releases), descompacte e abra `Libras para DCP.exe`. O Python vem dentro de `app/python`.

Se não tiver o ffmpeg, abra um terminal e rode `winget install ffmpeg`.

O `.exe` não é assinado. Na primeira vez o Windows pode avisar que o editor é desconhecido: clique em *Mais informações → Executar assim mesmo*.

O programa procura `ffmpeg`, `ffprobe` e `ffplay` nesta ordem: pasta indicada em Configurações, `app/ffmpeg/`, PATH do sistema.

## Usar pelo código

Requisitos: Python 3.9 ou mais novo com Tkinter, e ffmpeg com `libvpx-vp9`.

```
python app/libras_dcp_gui.py                      # interface
python app/libras_dcp.py converter video.mov      # gera video_SLVS_ch15.wav
python app/libras_dcp.py conferir arquivo.wav
python app/libras_dcp.py extrair arquivo.wav                  # .webm
python app/libras_dcp.py extrair arquivo.wav --formato mp4    # H.264
python app/libras_dcp.py tocar arquivo.wav
python app/libras_dcp.py converter --help   # opções: --qualidade, --taxa, --cor, --zoom, --posicao, --frames-filme
python app/libras_dcp.py --idioma en conferir arquivo.wav     # mensagens e relatório em inglês
```

Testes: `python app/teste_libras_dcp.py` (geram os vídeos de teste com o ffmpeg).

## Montar a pasta para Windows

```
python ferramentas/montar.py
```

Baixa o Python portátil ([python-build-standalone](https://github.com/astral-sh/python-build-standalone)), confere o SHA-256 e monta `dist/Libras para DCP/` e o zip. O lançador `.exe` já vem compilado em `lancador/`; veja `lancador/COMPILAR.md`.

## Estrutura

```
app/            motor (libras_dcp.py), interface (libras_dcp_gui.py), player (reprodutor.py),
                textos em inglês (idiomas.py), testes, ícone
lancador/       código em C do .exe, recursos e o .exe compilado
ferramentas/    montar.py (monta a pasta final), conferir_dcp.py (confere o canal 15 de um DCP pronto),
                fazer_icone.py (desenha o ícone), gerar_manual.py (gera o PDF do manual)
docs/           especificação, decisões, histórico, manual de uso (PDF e a fonte em docs/manual/)
```

## Origem

O formato e a lógica de empacotamento vêm do script de referência da ISDCF, [`encode-vp9-wav` / `decode-vp9-wav`](https://github.com/ISDCF/Sign-Language-Video-Encoding), de Mike Radford (2017). Este projeto é uma reescrita em Python, com interface, conferência e relatório.

O aviso de autoria original está em [NOTICE](NOTICE).

Feito pela Setup Filmes (Goiânia, GO).

## Licença

[GNU GPL v3.0](LICENSE). Pode usar, estudar, alterar e compartilhar; quem distribuir uma versão alterada tem que abrir o código dela sob a mesma licença.
