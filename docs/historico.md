# Conversor de Libras para DCP (VP9 em WAV, canal 15) — especificação

Criado em 17/12/2026. Base para substituir o programa de terceiros "Sign-Language-Video-Encoding-master" (v1.0.0.5, fev/2024, só executável, sem fonte) por uma ferramenta própria com interface.

Fontes: ISDCF Doc13 v1.0 (18/07/2018) e script de referência `encode-vp9-wav` / `decode-vp9-wav` (github.com/ISDCF/Sign-Language-Video-Encoding).

## Especificação (Doc13)
- Vídeo: VP9, 480x640 (retrato), 24,0 fps sempre, Y'UV 4:2:0, no máximo 1,0 Mb/s. Sem áudio.
- Pedaços de 2 s (48 frames), cada um decodificável sozinho: cabeçalho EBML + segmento VP9.
- Bloco PCM por pedaço: Lb = 288.000 bytes (48.000 × 3 × 2).
- Layout do bloco: cabeçalho de 20 bytes + cabeçalho EBML (Le) + segmento VP9 (Lv) + zeros até Lb.
- Cabeçalho de 20 bytes, 5 inteiros de 32 bits sem sinal, big-endian: 0xFFFFFFFF, Lv, Lb, Le, 0xFFFFFFFF.
- Transporte: PCM 48 kHz, 24 bits, mono; vai no canal 15 da trilha de som do DCP. 96 kHz proibido.
- Doc13 não define cor de fundo, enquadramento nem posição do intérprete.
- CPL/MXF: extensão `http://isdcf.com/2017/10/SignLanguageVideo` com idioma RFC 5646; rótulo de canal SLVS. Isso é do empacotador do DCP, não do conversor.

## Comando de referência (script ISDCF)
`ffmpeg -i IN -map 0:v:0 -pix_fmt yuv420p [-filter:v scale=w=480:h=640:force_original_aspect_ratio=decrease] -c:v libvpx-vp9 -keyint_min 48 -g 48 -speed 6 -tile-columns 4 -frame-parallel 1 -threads 8 -static-thresh 0 -max-intra-rate 300 -deadline realtime -lag-in-frames 0 -error-resilient 1 -b:v 576000 -minrate 576000 -maxrate 576000 -an -sn -f webm_chunk -header chunk.hdr -chunk_start_index 1 chunk_%05d.chk`

Depois: monta os blocos e embrulha com `ffmpeg -f s24le -ar 48000 -ac 1 -i raw.pcm -c:a copy out.wav`.

- O script usa 576 kb/s (metade da capacidade do canal), não 1,0 Mb/s.
- O script aborta se algum pedaço passar de 288.000 bytes.
- O programa de terceiros acrescenta `-r 24` (opção force24) e alterna `-deadline realtime` / `good`.

## Teste feito em 17/12/2026
ffmpeg 6.1.1 (Linux), vídeo de teste 480x640, 10 s: `webm_chunk` gerou 5 pedaços válidos, keyframes em 0/2/4/6/8 s, WAV 48 kHz 24 bits mono de 10 s, e a extração de volta devolveu VP9 480x640 com 240 frames. O aviso do README ("versões posteriores à 3.2.4 não funcionam") não se confirmou nessa versão. Falta repetir no ffmpeg da ILHA01 (9.0, instalado via winget).

## Decisões para a ferramenta
- Python + Tkinter, aplicativo separado, organizado para poder virar aba do Setup QC depois.
- Enquadramento sempre 480x640: reduz mantendo proporção e completa com faixa (cor configurável, padrão preto).
- Sempre 24 fps na saída; avisa se a origem não for 24.
- Qualidade padrão `-deadline good`; taxa padrão 576 kb/s (igual à referência), com opção de taxa maior até 1,0 Mb/s.
- Pedaço acima do limite: recodifica com taxa menor em vez de abortar.
- Conferência no fim: duração e número de frames contra a origem (e contra o filme, se informado), número de blocos, maior pedaço, releitura do WAV extraindo o VP9 de volta.
- Relatório em texto ao lado do WAV; log na interface; extração e reprodução a partir do WAV.

## Etapas
1. Especificação — feita (este documento).
2. Motor de codificação e empacotamento + interface — feita em 17/12/2026 (entregue como `libras_dcp.zip`).
3. Validação na ILHA01: comparar com o WAV do programa atual e testar no DCP-o-matic — pendente.
4. Em 17/12/2026 também: tema escuro e ícone, lançador `.exe` com Python portátil 3.13.18 embutido em `app/python` (pasta "Libras para DCP", sem instalação), e o projeto organizado como repositório (`libras-dcp.zip`, com `CLAUDE.md` de passagem). O trabalho continua no Claude Code.
5. Pendentes: primeiro teste do `.exe` no Windows, testes com ffmpeg 9.0, manual em PDF na raiz da pasta, publicação aberta no GitHub (sugestão `setupfilmes/libras-dcp`, licença a decidir).

## O que foi construído (etapa 2)
- Arquivos: `libras_dcp.py` (motor + linha de comando: `converter`, `conferir`, `extrair`, `tocar`), `libras_dcp_gui.py` (Tkinter), `abrir.bat`, `README.md`, `teste_libras_dcp.py`. Só biblioteca padrão do Python.
- 14 testes automáticos passando com ffmpeg 6.1.1 no Linux. Não testado ainda no Windows nem no ffmpeg 9.0.
- Diferenças em relação às decisões acima:
  - Pedaço acima do limite é recodificado sozinho, descendo a taxa em 85/70/55/40/30/20% do valor escolhido; não há recodificação do filme inteiro.
  - 24 e 23,976 fps entram quadro a quadro; outras taxas passam por conversão para 24 com aviso.
  - O WAV sai como PCM simples (formato 1). O programa antigo gera WAVE_FORMAT_EXTENSIBLE. Conferir uma vez se o empacotador do DCP aceita.
  - A conferência decodifica o vídeo inteiro para contar frames; num longa leva alguns minutos.
- Medidas no teste (2 núcleos): modo Boa 31–37 frames/s; a 576 kb/s os blocos ocupam cerca de 50%; a 1000 kb/s, conteúdo limpo chega a 89–90% sem estourar.
