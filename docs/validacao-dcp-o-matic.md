# Validação no DCP-o-matic

Teste feito em 17/12/2026 no Windows 11, com DCP-o-matic 2.18.43, ffmpeg 9.0 e Libras para DCP 0.1.0.

## Resultado

| Item | Resultado |
|---|---|
| Canal 15 do DCP comparado byte a byte com o WAV original | **idêntico** (1.440.000 amostras, 30 s) |
| Conferência do Libras para DCP no canal 15 tirado do DCP | **APROVADO** (15 blocos, 720 frames, quadros-chave a cada 48) |
| Verificador da libdcp (`dcpomatic2_verify_cli`) | **DCP verified OK**, sem erros nem avisos |
| CPL: `MainSoundConfiguration` | `51/L,R,-,-,-,-,-,-,-,-,-,-,-,-,SLVS,-` (canal 15 = SLVS) |
| CPL: extensão `http://isdcf.com/2017/10/SignLanguageVideo` | presente, idioma `bzs` |
| MXF de áudio: rótulo MCA do canal 15 | **ausente**: o DCP-o-matic grava rótulos MCA só dos canais de som (L, R, C…). Não depende deste programa |

Conclusão: o DCP-o-matic transporta o WAV sem alterar nenhum bit, e o DCP sai com a identificação de Libras que o Doc13 pede na CPL. Falta tocar num servidor de cinema com decodificador de Libras, ou no player de demonstração do easyDCP, que toca alguns segundos da trilha de Libras.

O WAV deste programa é PCM simples (formato 1), e o do programa antigo é WAVE_FORMAT_EXTENSIBLE. O DCP-o-matic aceitou o PCM simples sem problema.

## Como fazer no DCP-o-matic

1. **Conteúdo:** adicione o WAV `..._SLVS_ch15.wav` junto com a imagem e o som do filme.
2. **Canais do DCP:** na aba DCP, deixe o áudio com **16 canais**. Com menos, não existe canal 15.
3. **Matriz de áudio do WAV de Libras (o passo mais importante):** o DCP-o-matic manda todo WAV mono para o **canal central (C)**.
   - Desmarque o C.
   - Marque só a coluna do canal 15, chamada **"Sign"** ou SL.
   - Deixe o **ganho em 0 dB**, sem fade, atraso nem processamento de áudio.

   Se o WAV ficar no central, os dados do vídeo tocam como ruído alto na caixa central do cinema. Qualquer ganho diferente de 0 dB estraga o vídeo.
4. **Idioma da Libras:** nos metadados do DCP, preencha o idioma do vídeo de Libras com **Libras (`bzs`)**. É o que gera a extensão SignLanguageVideo na CPL.
5. **Início:** o WAV de Libras começa no primeiro quadro da imagem, na posição 0 da timeline do DCP-o-matic.
6. **Depois de gerar o DCP**, confira:

   ```
   python ferramentas/conferir_dcp.py "PASTA_DO_DCP" "caminho/do/WAV_ORIGINAL.wav"
   ```

   A ferramenta lê a CPL, tira o canal 15 do MXF sem conversão, compara byte a byte com o WAV original e roda a conferência. O resultado tem que ser **IDÊNTICO** e **APROVADO**. Só funciona em DCP sem criptografia.

## Como o teste foi montado

- Conteúdos de 30 s: imagem de teste 1998x1080 a 24 fps, tom de 440 Hz em estéreo e o WAV de Libras convertido do `exemplo/interprete_1080.mp4` (1920x1080 enquadrado em 480x640).
- O projeto foi criado com `dcpomatic2_create`: 16 canais, sem criptografia, tipo TST, flat.
- Ajustes no `metadata.xml`, que a linha de comando não oferece:
  - mapeamento do WAV de Libras do canal 3 (C) para o canal 15;
  - `<SignLanguageVideoLanguage>bzs</SignLanguageVideoLanguage>`.
- O DCP foi gerado com `dcpomatic2_cli`, SMPTE, 2K.
- O canal 15 foi extraído do MXF com `ffmpeg -c:a copy -f s24le` (sem decodificar nem converter) e separado em Python.

## Comparação com o programa antigo (18/12/2026)

O mesmo vídeo de teste (1920x1080, 16:9, 30 s) foi convertido no programa antigo (Sign-Language-Video-Encoding-master) e conferido com `libras_dcp.py conferir`.

| Item | Programa antigo | Este programa |
| --- | --- | --- |
| WAV | PCM 48 kHz 24 bits mono, cabeçalho WAVE_FORMAT_EXTENSIBLE com bloco LIST (ffmpeg 3.4) | PCM 48 kHz 24 bits mono, cabeçalho PCM simples |
| Blocos | 15 blocos de 288000 bytes, cabeçalhos válidos | igual |
| Quadros | 720 a 24 fps, quadro-chave a cada 48 | igual |
| Vídeo VP9 | **480x270** (manteve o 16:9, só reduziu a largura) | 480x640 (16:9 encaixado com barras pretas) |
| Veredito da conferência | REPROVADO (tamanho fora do Doc13) | APROVADO |

O programa antigo não ajusta a imagem para 480x640: ele espera que o vídeo de entrada já venha nesse formato. Com uma origem em outra proporção, o resultado fica fora da norma, e o comportamento de um servidor de cinema com um vídeo de 480x270 é incerto. Com origem já em 480x640, que é o fluxo usual (timeline 480x640 no Resolve), os dois devem dar o mesmo tamanho.

## Ainda falta

- Tocar o DCP num servidor de cinema com saída de Libras, ou no easyDCP Player de demonstração.
- Opcional: converter no programa antigo um vídeo que já esteja em 480x640 e comparar de novo.
