# Especificação e decisões

## Formato (ISDCF Doc13 v1.0, 18/07/2018)
- Vídeo: VP9, 480x640 (retrato), 24,0 fps sempre, Y'UV 4:2:0, no máximo 1,0 Mb/s. Sem áudio.
- Pedaços de 2 s (48 frames), cada um decodificável sozinho: cabeçalho EBML + segmento VP9.
- Bloco PCM por pedaço: Lb = 288.000 bytes (48.000 × 3 × 2).
- Layout do bloco: cabeçalho de 20 bytes + cabeçalho EBML (Le) + segmento VP9 (Lv) + zeros até Lb.
- Cabeçalho de 20 bytes, 5 inteiros de 32 bits sem sinal, big-endian: 0xFFFFFFFF, Lv, Lb, Le, 0xFFFFFFFF.
- Transporte: PCM 48 kHz, 24 bits, mono; vai no canal 15 da trilha de som do DCP. 96 kHz proibido.
- O Doc13 não define cor de fundo, enquadramento nem posição do intérprete.
- CPL/MXF: extensão `http://isdcf.com/2017/10/SignLanguageVideo` com idioma RFC 5646; rótulo de canal SLVS. Isso é do empacotador do DCP, não do conversor.

## Comando de referência (script ISDCF)
`ffmpeg -i IN -map 0:v:0 -pix_fmt yuv420p [-filter:v scale=w=480:h=640:force_original_aspect_ratio=decrease] -c:v libvpx-vp9 -keyint_min 48 -g 48 -speed 6 -tile-columns 4 -frame-parallel 1 -threads 8 -static-thresh 0 -max-intra-rate 300 -deadline realtime -lag-in-frames 0 -error-resilient 1 -b:v 576000 -minrate 576000 -maxrate 576000 -an -sn -f webm_chunk -header chunk.hdr -chunk_start_index 1 chunk_%05d.chk`

- O script usa 576 kb/s (metade da capacidade do canal), não 1,0 Mb/s, e aborta se um pedaço passa de 288.000 bytes.
- O README dele pede ffmpeg 3.2.4 e diz que versões posteriores não funcionam. Com o 6.1.1 funcionou.

## Decisões desta ferramenta
- Python só com biblioteca padrão; interface em Tkinter com tema escuro próprio.
- Enquadramento sempre 480x640: reduz mantendo proporção e completa com faixa (padrão preto).
- 24 e 23,976 fps entram quadro a quadro (`setpts=N/(24*TB)`); outras taxas passam por `fps=24`, com aviso.
- Qualidade padrão `-deadline good -speed 2 -row-mt 1`; modo rápido igual à referência. Taxa padrão 576 kb/s, máximo 1000.
- `-force_key_frames` a cada 48 frames; `-map 0:v:0` é obrigatório (sem ele o webm_chunk falha).
- Pedaço acima do limite: recodifica só aquele trecho (`-ss`, `-output_ts_offset`, `-fflags +bitexact`), descendo a taxa em 85/70/55/40/30/20% do valor escolhido.
- O WAV é escrito com o módulo `wave` (PCM simples, formato 1). O script de referência gera WAVE_FORMAT_EXTENSIBLE via ffmpeg; por isso a leitura usa um leitor RIFF próprio, que aceita os dois.
- Trabalho intermediário em pasta temporária com caminho ASCII; no Windows cai para `C:\Temp` se a pasta temporária do sistema tiver acento.
- A conferência decodifica o vídeo extraído inteiro para contar frames; num longa leva alguns minutos.

## Medidas (máquina de 2 núcleos, ffmpeg 6.1.1)
- Modo Boa: 31 a 37 frames/s. Modo Rápida: 60 a 140 frames/s.
- A 576 kb/s os blocos ocupam cerca de 50%. A 1000 kb/s, conteúdo limpo chega a 89–90% sem estourar; ruído pesado estoura só no bloco 1 e é corrigido a 700 kb/s.
