"""Textos da interface, do log e do relatório. O português é o texto do próprio código;
aqui fica só a tradução para o inglês, com o texto em português como chave.

t("texto {x}", x=1) devolve o texto no idioma escolhido, já formatado.
Texto novo no código: acrescente a tradução em EN (o teste test_traducoes acusa o que faltar)."""

IDIOMAS = {"pt": "Português", "en": "English"}
IDIOMA = "pt"


def definir(idioma):
    global IDIOMA
    IDIOMA = idioma if idioma in IDIOMAS else "pt"


def t(texto, **kw):
    if IDIOMA == "en":
        texto = EN.get(texto, texto)
    return texto.format(**kw) if kw else texto


EN = {
    # ---- status, itens da conferência e vereditos (o código guarda em português; a tela traduz)
    "OK": "OK",
    "ATENÇÃO": "WARNING",
    "ERRO": "ERROR",
    "Formato do WAV": "WAV format",
    "Tamanho dos dados": "Data size",
    "Cabeçalhos dos blocos": "Block headers",
    "Maior bloco": "Largest block",
    "Duração do WAV": "WAV duration",
    "Vídeo extraído": "Extracted video",
    "Taxa de quadros": "Frame rate",
    "Frames decodificados": "Decoded frames",
    "Quadros-chave": "Keyframes",
    "Cabeçalhos EBML": "EBML headers",
    "Frames x origem": "Frames vs source",
    "Frames x filme": "Frames vs feature",
    "Último bloco": "Last block",
    "Blocos recodificados": "Re-encoded blocks",
    "Taxa de quadros da origem": "Source frame rate",
    "REPROVADO: há erros; não use este WAV no DCP.": "REJECTED: there are errors; do not use this WAV in the DCP.",
    "APROVADO COM RESSALVAS: confira os itens marcados com ATENÇÃO.":
        "APPROVED WITH WARNINGS: check the items marked WARNING.",
    "APROVADO: o WAV segue o ISDCF Doc13.": "APPROVED: the WAV follows ISDCF Doc13.",

    # ---- motor: erros e log
    "Não encontrei o {nome} na pasta {pasta}. Instale o ffmpeg ou indique a pasta dele nas configurações.":
        "Could not find {nome} in {pasta}. Install ffmpeg or set its folder in Settings.",
    "Não encontrei o {nome} ao lado do programa nem no PATH. Instale o ffmpeg ou indique a pasta dele nas configurações.":
        "Could not find {nome} next to the program or in the PATH. Install ffmpeg or set its folder in Settings.",
    "desconhecida": "unknown",
    "ffprobe falhou: {msg}": "ffprobe failed: {msg}",
    "Operação cancelada.": "Cancelled.",
    "O ffmpeg terminou com erro (código {rc}):\n{fim}": "ffmpeg ended with an error (code {rc}):\n{fim}",
    "Arquivo não encontrado: {c}": "File not found: {c}",
    "O arquivo não tem trilha de vídeo.": "The file has no video track.",
    "Não consegui ler a taxa de quadros do vídeo.": "Could not read the video frame rate.",
    "Não consegui determinar a duração do vídeo.": "Could not determine the video duration.",
    "Frames do filme inválido: '{x}'. Use um número de frames ou HH:MM:SS:FF.":
        "Invalid feature length: '{x}'. Use a number of frames or HH:MM:SS:FF.",
    "O arquivo não é um WAV (RIFF/WAVE) válido.": "The file is not a valid WAV (RIFF/WAVE).",
    "WAV sem bloco 'fmt' antes dos dados.": "WAV has no 'fmt' chunk before the data.",
    "WAV sem bloco de dados.": "WAV has no data chunk.",
    "marcadores 0xFFFFFFFF ausentes": "0xFFFFFFFF markers missing",
    "Lb = {lb}, esperado {esp}": "Lb = {lb}, expected {esp}",
    "bloco incompleto ({n} bytes)": "incomplete block ({n} bytes)",
    "comprimentos inconsistentes (Le={le}, Lv={lv})": "inconsistent lengths (Le={le}, Lv={lv})",
    "cabeçalho EBML não começa com 1A45DFA3": "EBML header does not start with 1A45DFA3",
    "segmento VP9 não começa com um Cluster": "VP9 segment does not start with a Cluster",
    "preenchimento após o segmento não é zero": "padding after the segment is not zero",
    "O arquivo já existe: {c}": "The file already exists: {c}",
    "Nenhum bloco de vídeo válido encontrado no WAV.": "No valid video block found in the WAV.",
    "Não encontrei o ffplay (vem junto com o ffmpeg completo).": "Could not find ffplay (it comes with the full ffmpeg).",
    "Com esse enquadramento a imagem fica toda fora do quadro. Centralize ou diminua o zoom.":
        "With this framing the picture is entirely outside the frame. Center it or zoom out.",
    "{tipo}, {canais} canal(is), {taxa} Hz, {bits} bits (esperado PCM mono 48000 Hz 24 bits)":
        "{tipo}, {canais} channel(s), {taxa} Hz, {bits} bits (expected PCM mono 48000 Hz 24 bits)",
    "formato {n}": "format {n}",
    "{n} bytes não é múltiplo de {lb}": "{n} bytes is not a multiple of {lb}",
    "Conferindo blocos...": "Checking blocks...",
    "bloco {i}: {erros}": "block {i}: {erros}",
    " (e mais {n})": " (and {n} more)",
    "{n} de {total} blocos com problema: {lista}{mais}": "{n} of {total} blocks with problems: {lista}{mais}",
    "{n} blocos de {lb} bytes, marcadores e comprimentos válidos": "{n} blocks of {lb} bytes, valid markers and lengths",
    "bloco {i}: {ocup} de {lb} bytes ({pct:.1f}% ocupado)": "block {i}: {ocup} of {lb} bytes ({pct:.1f}% used)",
    "{dur:.3f} s = {n} blocos x 2 s": "{dur:.3f} s = {n} blocks x 2 s",
    "nenhum bloco legível": "no readable block",
    "Decodificando o vídeo extraído para contar frames...": "Decoding the extracted video to count frames...",
    "{r} (esperado 24/1)": "{r} (expected 24/1)",
    "{f} frames ({tc}) em {n} blocos": "{f} frames ({tc}) in {n} blocks",
    "{n} quadros-chave, um a cada 48 frames (início de cada bloco)":
        "{n} keyframes, one every 48 frames (start of each block)",
    "{n} quadros-chave, fora do padrão de 48 frames": "{n} keyframes, not on the 48-frame pattern",
    "{n} variações (blocos recodificados levam o próprio cabeçalho)":
        "{n} variants (re-encoded blocks carry their own header)",
    "saída {f}, origem {o}": "output {f}, source {o}",
    " (diferença {d:+d})": " (difference {d:+d})",
    "Libras {f} ({tcf}), filme {ff} ({tcff})": "sign language {f} ({tcf}), feature {ff} ({tcff})",
    ", diferença {d:+d} frames ({s:+.2f} s)": ", difference {d:+d} frames ({s:+.2f} s)",
    "WAV {w:.3f} s, vídeo {v:.3f} s. O último bloco é completado com zeros, por isso o WAV pode ser até 2 s mais longo que o vídeo; isso é esperado.":
        "WAV {w:.3f} s, video {v:.3f} s. The last block is padded with zeros, so the WAV can be up to 2 s longer than the video; this is expected.",
    "não foi possível decodificar: {e}": "could not decode: {e}",
    "Taxa de bits {taxa} kb/s fora do limite: use até {max} kb/s (Doc13: máx. 1 Mb/s).":
        "Bit rate {taxa} kb/s out of range: use up to {max} kb/s (Doc13: max. 1 Mb/s).",
    "Qualidade deve ser 'boa' ou 'rapida'.": "Quality must be 'boa' (good) or 'rapida' (fast).",
    "O arquivo de saída já existe: {c}\nMarque a opção de sobrescrever ou escolha outro nome.":
        "The output file already exists: {c}\nTick the overwrite option or choose another name.",
    "Pasta de saída não existe: {c}": "Output folder does not exist: {c}",
    "Entrada: {l}x{a}, {fps:.3f} fps, {f} frames, {d:.2f} s": "Input: {l}x{a}, {fps:.3f} fps, {f} frames, {d:.2f} s",
    "Origem em 23,976 fps: conformada quadro a quadro para 24 fps (mesmo número de frames; duração 0,1% menor, igual ao conform do filme).":
        "Source at 23.976 fps: conformed frame by frame to 24 fps (same frame count; 0.1% shorter, like the feature's conform).",
    "ATENÇÃO: origem em {fps:.3f} fps. A conversão para 24 fps descarta ou repete frames; o ideal é exportar a Libras já em 24 fps.":
        "WARNING: source at {fps:.3f} fps. Converting to 24 fps drops or repeats frames; it is best to export the sign language video at 24 fps.",
    "O contêiner não informa o número de frames; contagem da origem estimada pela duração.":
        "The container does not report the frame count; source count estimated from the duration.",
    "Enquadramento manual: zoom {z:.0f}%, deslocamento {dx:+d}, {dy:+d} px (imagem de {l}x{a}, faixas na cor '{cor}').":
        "Manual framing: zoom {z:.0f}%, offset {dx:+d}, {dy:+d} px ({l}x{a} picture, '{cor}' bars).",
    "Enquadramento: {l}x{a} redimensionado para caber em 480x640, com faixas na cor '{cor}'.":
        "Framing: {l}x{a} scaled to fit 480x640, with '{cor}' bars.",
    "boa": "good",
    "rápida": "fast",
    "Codificando VP9 ({q}, {taxa} kb/s)...": "Encoding VP9 ({q}, {taxa} kb/s)...",
    "Codificando": "Encoding",
    "Codificação concluída: {f} frames em {dt:.1f} s ({v:.1f} frames/s).":
        "Encoding done: {f} frames in {dt:.1f} s ({v:.1f} frames/s).",
    "O ffmpeg não gerou nenhum bloco.": "ffmpeg did not produce any block.",
    "Bloco {k}: {tam} bytes não cabem em {cap}. Recodificando este trecho com taxa menor...":
        "Block {k}: {tam} bytes do not fit in {cap}. Re-encoding this part at a lower bit rate...",
    "Recodificando bloco {k}": "Re-encoding block {k}",
    "Recodificação do bloco {k} gerou {n} pedaços; esperado 1.": "Re-encoding block {k} produced {n} chunks; expected 1.",
    "  {taxa} kb/s: {b} bytes (cabem {cap})": "  {taxa} kb/s: {b} bytes ({cap} fit)",
    "O bloco {k} não coube nem com {taxa} kb/s. Tente uma taxa de bits menor.":
        "Block {k} did not fit even at {taxa} kb/s. Try a lower bit rate.",
    "Gravando o WAV...": "Writing the WAV...",
    "Gravando WAV": "Writing WAV",
    "WAV gravado: {c}": "WAV written: {c}",
    "Conferindo": "Checking",
    "Arquivos temporários mantidos em: {c}": "Temporary files kept in: {c}",
    "{n} bloco(s) não cabiam e foram recodificados com taxa menor: {lista}":
        "{n} block(s) did not fit and were re-encoded at a lower bit rate: {lista}",
    "bloco {b} ({tc}) {o} -> {f} bytes a {taxa} kb/s": "block {b} ({tc}) {o} -> {f} bytes at {taxa} kb/s",
    "{fps:.3f} fps convertido para 24 fps (frames descartados/repetidos)":
        "{fps:.3f} fps converted to 24 fps (frames dropped/repeated)",
    "%d/%m/%Y %H:%M": "%Y-%m-%d %H:%M",
    "Concluído": "Done",
    "Posição inválida: use X:Y em pixels, por exemplo 0:-40.": "Invalid position: use X:Y in pixels, for example 0:-40.",
    "Interrompido.": "Interrupted.",
    "ERRO: {e}": "ERROR: {e}",
    "ERRO de arquivo: {e}": "File ERROR: {e}",
    "Este ffmpeg não tem o codificador H.264 (libx264). Use um ffmpeg completo ou exporte em WebM.":
        "This ffmpeg has no H.264 encoder (libx264). Use a full ffmpeg build or export as WebM.",
    "{n} blocos ({f} frames) exportados para {c}": "{n} blocks ({f} frames) exported to {c}",
    " ({n} com erro)": " ({n} with errors)",

    # ---- relatório
    "24 fps, sem alteração": "24 fps, unchanged",
    "23,976 conformado quadro a quadro para 24 fps": "23.976 conformed frame by frame to 24 fps",
    "convertido para 24 fps com descarte/repetição de frames": "converted to 24 fps, dropping/repeating frames",
    "automático (cabe inteiro, centralizado)": "automatic (whole picture fits, centered)",
    "zoom {z:.0f}%, deslocamento {dx:+d}, {dy:+d} px": "zoom {z:.0f}%, offset {dx:+d}, {dy:+d} px",
    "boa (deadline good, speed 2)": "good (deadline good, speed 2)",
    "rápida (realtime, speed 6)": "fast (realtime, speed 6)",
    "não informado": "not given",
    "RELATÓRIO - LIBRAS PARA DCP (ISDCF Doc13, canal 15)": "REPORT - LIBRAS PARA DCP (ISDCF Doc13, channel 15)",
    "Data: {d}": "Date: {d}",
    "ENTRADA": "INPUT",
    "  Arquivo: {c}": "  File: {c}",
    "  Resolução: {l}x{a}": "  Resolution: {l}x{a}",
    "  Taxa de quadros: {n}/{d} ({f:.3f} fps)": "  Frame rate: {n}/{d} ({f:.3f} fps)",
    "  Frames: {f}": "  Frames: {f}",
    " (estimado)": " (estimated)",
    "  Duração: {d:.3f} s": "  Duration: {d:.3f} s",
    "AJUSTES": "SETTINGS",
    "  Qualidade: {q}": "  Quality: {q}",
    "  Taxa de bits: {b} kb/s": "  Bit rate: {b} kb/s",
    "  Cor das faixas: {c}": "  Bar color: {c}",
    "  Enquadramento: {e}": "  Framing: {e}",
    "  Taxa de quadros: {m}": "  Frame rate: {m}",
    "  Filtro: {f}": "  Filter: {f}",
    "  Frames do filme informados: {f}": "  Feature length given: {f}",
    "SAÍDA": "OUTPUT",
    "  Blocos: {b}  |  Frames: {f}  |  Duração do WAV: {d:.3f} s": "  Blocks: {b}  |  Frames: {f}  |  WAV duration: {d:.3f} s",
    "  Velocidade de codificação: {v:.1f} frames/s  |  Tempo total: {s:.0f} s":
        "  Encoding speed: {v:.1f} frames/s  |  Total time: {s:.0f} s",
    "OBSERVAÇÕES": "NOTES",
    "CONFERÊNCIA": "CHECK",
    "VEREDITO: ": "VERDICT: ",
    "Arquivo: {c}": "File: {c}",
    "Relatório: {c}": "Report: {c}",

    # ---- interface
    "Vídeo de Libras para o WAV do canal 15 (ISDCF Doc13)": "Sign language video to the channel 15 WAV (ISDCF Doc13)",
    "Converter": "Convert",
    "Conferir e assistir": "Check and preview",
    "Arquivo": "File",
    "Abrir vídeo para converter...": "Open video to convert...",
    "Abrir WAV para conferir...": "Open WAV to check...",
    "Sair": "Exit",
    "Configurações": "Settings",
    "Pasta do ffmpeg...": "ffmpeg folder...",
    "Ajuda": "Help",
    "Manual de uso": "User manual (Portuguese)",
    "Atalhos do player": "Player shortcuts",
    "Norma ISDCF Doc13 (site)": "ISDCF Doc13 specification (web)",
    "Página do projeto no GitHub": "Project page on GitHub",
    "Sobre o Libras para DCP": "About Libras para DCP",
    "Escolher...": "Browse...",
    "Vídeo de entrada": "Input video",
    "Pasta de saída": "Output folder",
    "Nome do arquivo": "File name",
    "Opções": "Options",
    "Qualidade": "Quality",
    "Boa (mais lenta)": "Good (slower)",
    "Rápida (igual ao script ISDCF)": "Fast (same as the ISDCF script)",
    "Taxa de bits": "Bit rate",
    "kb/s (padrão {p}, máx. {m})": "kb/s (default {p}, max. {m})",
    "Cor das faixas": "Bar color",
    "preto": "black",
    "branco": "white",
    "cinza": "gray",
    "Outra cor...": "Other color...",
    "Frames do filme": "Feature length",
    "opcional, para conferir a duração": "optional, to check the duration",
    "frames ou HH:MM:SS:FF a 24 fps": "frames or HH:MM:SS:FF at 24 fps",
    "opcional: frames ou HH:MM:SS:FF a 24 fps": "optional: frames or HH:MM:SS:FF at 24 fps",
    "Manter arquivos temporários": "Keep temporary files",
    "Sobrescrever WAV existente": "Overwrite existing WAV",
    "Cancelar": "Cancel",
    "Abrir pasta": "Open folder",
    "Abrir relatório": "Open report",
    "Enquadramento": "Framing",
    "Zoom": "Zoom",
    "Caber": "Fit",
    "Preencher": "Fill",
    "Centralizar": "Center",
    "Imagem inteira dentro do quadro, com faixas onde sobrar": "Whole picture inside the frame, with bars where needed",
    "Cobre o quadro todo, sem faixas (recorta o que passar)": "Covers the whole frame, no bars (crops what spills over)",
    "Volta a imagem para o centro": "Moves the picture back to the center",
    "Arraste a imagem para reposicionar. Roda do mouse: zoom.": "Drag the picture to reposition it. Mouse wheel: zoom.",
    "Zoom {z:.0f}%   Posição {dx:+d}, {dy:+d} px": "Zoom {z:.0f}%   Position {dx:+d}, {dy:+d} px",
    "Escolha o vídeo de entrada para ver a prévia do enquadramento.": "Choose the input video to preview the framing.",
    "Resolução: -    fps: -    Frames: -    Duração: -": "Resolution: -    fps: -    Frames: -    Duration: -",
    "Resolução: {l}x{a}    fps: {fps:.3f}    Frames: {f}{est}    Duração: {tc} ({d:.2f} s)":
        "Resolution: {l}x{a}    fps: {fps:.3f}    Frames: {f}{est}    Duration: {tc} ({d:.2f} s)",
    "Lendo o arquivo...": "Reading the file...",
    "Não foi possível ler: {e}": "Could not read: {e}",
    "Não foi possível ler o vídeo.": "Could not read the video.",
    "Vídeos": "Videos",
    "Todos os arquivos": "All files",
    "Vídeo de Libras": "Sign language video",
    "Arquivo WAV do canal 15": "Channel 15 WAV file",
    "WAV do canal 15": "Channel 15 WAV",
    "Escolha um WAV do canal 15 para assistir ao vídeo que está dentro dele.":
        "Choose a channel 15 WAV to watch the video inside it.",
    "Lendo o WAV...": "Reading the WAV...",
    "Não foi possível abrir o vídeo deste WAV:\n{e}": "Could not open the video in this WAV:\n{e}",
    "Conferência": "Check",
    "Conferir": "Check",
    "Confere formato, cabeçalhos, frames e quadros-chave do WAV": "Checks the WAV format, headers, frames and keyframes",
    "Exportar vídeo": "Export video",
    "MP4 (H.264): abre em qualquer player, bom para aprovação": "MP4 (H.264): plays anywhere, good for approval",
    "WebM (VP9): o vídeo original do WAV, sem recodificar": "WebM (VP9): the original video in the WAV, not re-encoded",
    "Exportar...": "Export...",
    "Salvar vídeo exportado": "Save exported video",
    "Exportando MP4 (H.264)...": "Exporting MP4 (H.264)...",
    "Escolha um arquivo WAV.": "Choose a WAV file.",
    "Escolha o vídeo de entrada.": "Choose the input video.",
    "Escolha uma pasta de saída que exista.": "Choose an output folder that exists.",
    "Informe o nome do arquivo de saída.": "Enter the output file name.",
    "A taxa de bits deve ser um número inteiro em kb/s.": "The bit rate must be a whole number in kb/s.",
    "A taxa de bits deve ficar entre 50 e {m} kb/s.": "The bit rate must be between 50 and {m} kb/s.",
    "O arquivo já existe:\n{c}\n\nSobrescrever?": "The file already exists:\n{c}\n\nOverwrite?",
    "Cancelando...": "Cancelling...",
    "Há uma tarefa em andamento. Cancelar e sair?": "A task is running. Cancel it and exit?",
    "Espere a tarefa atual terminar para trocar o idioma.": "Wait for the current task to finish before changing the language.",
    "Pasta do ffmpeg (vazio = automático: ao lado do programa ou no PATH)":
        "ffmpeg folder (empty = automatic: next to the program or in the PATH)",
    "Pasta do ffmpeg": "ffmpeg folder",
    "sim": "yes",
    "não (exportar MP4 não vai funcionar)": "no (MP4 export will not work)",
    "H.264 (libx264): {r}": "H.264 (libx264): {r}",
    "Não foi possível salvar as configurações:\n{e}": "Could not save the settings:\n{e}",
    "Testar": "Test",
    "Automático": "Automatic",
    "Salvar": "Save",
    "Fechar": "Close",
    "Atalhos do player (com o vídeo na tela):\n\nEspaço: reproduzir / pausar\n← / →: quadro anterior / próximo\nShift + ← / →: voltar / avançar 1 segundo\nHome / End: início / fim\n\nNa linha do tempo, clique ou arraste para ir a qualquer ponto.\nNa prévia do enquadramento, arraste a imagem para reposicionar e use a roda do mouse para o zoom.":
        "Player shortcuts (with the video on screen):\n\nSpace: play / pause\n← / →: previous / next frame\nShift + ← / →: back / forward 1 second\nHome / End: start / end\n\nOn the timeline, click or drag to go anywhere.\nIn the framing preview, drag the picture to reposition it and use the mouse wheel to zoom.",
    "Libras para DCP {v}\n\nConverte o vídeo de Libras no WAV do canal 15 do DCP (ISDCF Doc13).\n\nSetup Filmes, Goiânia (GO).\nLicença GNU GPL v3.0. Baseado no script de referência da ISDCF (Mike Radford, 2017).\n\n{url}":
        "Libras para DCP {v}\n\nConverts a sign language video into the DCP channel 15 WAV (ISDCF Doc13).\n\nSetup Filmes, Goiânia, Brazil.\nLicense: GNU GPL v3.0. Based on the ISDCF reference script (Mike Radford, 2017).\n\n{url}",

    # ---- player
    "Nenhum vídeo carregado.": "No video loaded.",
    "Quadro {n} de {total}": "Frame {n} of {total}",
    "Início (Home)": "Start (Home)",
    "Voltar 1 s (Shift+←)": "Back 1 s (Shift+←)",
    "Quadro anterior (←)": "Previous frame (←)",
    "Reproduzir / pausar (espaço)": "Play / pause (space)",
    "Próximo quadro (→)": "Next frame (→)",
    "Avançar 1 s (Shift+→)": "Forward 1 s (Shift+→)",
    "Fim (End)": "End (End)",
}
