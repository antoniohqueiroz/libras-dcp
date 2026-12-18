# Libras para DCP — contexto para continuar

Ferramenta da Setup Filmes (Antonio H. Queiroz) que converte vídeo de Libras no WAV do canal 15 do DCP (ISDCF Doc13). Substitui o programa de terceiros "Sign-Language-Video-Encoding-master" (só executável, sem fonte) que ele usava. Leia `LEIA-ME.md` e `docs/especificacao.md` antes de mexer. O `README.md` é a versão em inglês para o GitHub; mudou um, mude o outro.

## Regras do projeto
- Todo texto para o usuário (interface, log, relatório, README, manual) em português do Brasil. Tom direto, sem discurso comercial.
- Só biblioteca padrão do Python. Nada de pip no programa.
- Conferir versões de dependências e ferramentas por busca na web, não de memória.
- Vermelho da marca: #B70003, usado só no botão principal, na barra de progresso e no ícone.
- Ajustes pontuais: alterar só o que foi pedido, sem reescrever arquivos inteiros.
- Não publicar nome de cliente ou de filme em código, testes ou capturas de tela.

## Como rodar
- Testes: `python app/teste_libras_dcp.py` (17 testes, cerca de 90 s; precisa de ffmpeg com libvpx-vp9 e libx264). O teste da interface abre a janela por 3 s no Windows e usa `xvfb-run` no Linux.
- Textos: o português fica no código, dentro de `t("...")`; a tradução inglesa fica em `app/idiomas.py`. `test_traducoes` acusa texto sem tradução.
- Interface: `python app/libras_dcp_gui.py`.
- Pasta final para Windows: `python ferramentas/montar.py` → `dist/Libras para DCP/` e o zip.

## Estado em 17/12/2026
Feito:
- Motor e linha de comando (`converter`, `conferir`, `extrair`, `tocar`), interface com tema escuro, ícone (mão na configuração da letra L), lançador `.exe` em C compilado com MinGW, script de montagem com Python portátil 3.13.18 (python-build-standalone, tag 20261215, SHA-256 fixado).
- 14 testes passando em Linux (ffmpeg 6.1.1) e no Windows 11 (ffmpeg 9.0 via winget, Python 3.10 do sistema), 28 s.
- 17/12/2026, a pedido dele: menu padrão do Windows (Arquivo, Configurações, Ajuda), idioma português/inglês no menu (salvo em `libras_dcp_config.json`), barra de título escura, player dentro da janela nas duas abas (`app/reprodutor.py`: tela 360x480, linha do tempo arrastável, quadro a quadro, atalhos), prévia de enquadramento na aba Converter (arrastar, roda do mouse, Caber/Preencher/Centralizar; motor com `enquadramento={zoom, dx, dy}`), exportação MP4 H.264 além do WebM, aba renomeada para "Conferir e assistir". 17 testes passando no Windows.
- O player do WAV lê os blocos direto do arquivo (cada bloco se decodifica sozinho), sem extrair o vídeo inteiro.
- `.exe` montado e aberto no Windows: a janela abre com tema escuro, escala certa e ícone.
- Publicado em 17/12/2026: https://github.com/antoniohqueiroz/libras-dcp (público), Release v0.1.0 como pré-lançamento com `Libras-para-DCP-0.1.0-windows-x64.zip`. Commits com o email anônimo do GitHub (configurado só neste repositório). Licença GPL-3.0 (aviso BSD do script ISDCF em `NOTICE`). `README.md` em inglês, `LEIA-ME.md` em português. A pasta montada vai como arquivo de Release.

Decidido por ele:
- Repositório na conta pessoal `antoniohqueiroz` (dá para transferir para uma organização depois).
- Licença GPL-3.0.
- ffmpeg não vai junto; o programa usa o da máquina (`winget install ffmpeg`).

Não testado:
- Conversão e exportação pela interface no Windows, de ponta a ponta, feitas por ele (barra de progresso, `os.startfile` de "Abrir relatório"/"Abrir pasta").
- Player com uma origem pesada (ProRes 4K, longa inteira): pode ficar abaixo de 24 fps; ele mostra o quadro mais recente que chegar.
- Tocar num servidor de cinema com saída de Libras (ou no easyDCP Player de demonstração).
  Em 18/12/2026 ele contou que já fez um DCP de filme com o programa; só falta a validação numa sala com sistema de Libras. Notas da Release, LEIA-ME e README atualizados para dizer isso.

## Próximos passos, na ordem
1. Validação no DCP-o-matic 2.18.43: FEITA em 17/12/2026, ver `docs/validacao-dcp-o-matic.md` (canal 15 idêntico byte a byte, libdcp OK, CPL com SLVS e `bzs`; o MXF não leva rótulo MCA do canal 15, é do DCP-o-matic). Ferramenta de conferência: `ferramentas/conferir_dcp.py`. Material do teste em `U:\SITES\LIBRAS_PARA_DCP\validacao` (fora do repositório).
   Comparação com o programa antigo: FEITA em 18/12/2026 (mesmo doc). Com origem 16:9 o antigo gera VP9 480x270 (não ajusta para 480x640) e a conferência reprova; blocos, quadros e quadros-chave iguais aos deste. O WAV dele está em `U:\SITES\LIBRAS_PARA_DCP\exemplo\interprete_1080.wav`.
   Falta: tocar num servidor de cinema.
2. Manual de uso em PDF: FEITO em 18/12/2026, `docs/Manual de uso.pdf` (6 páginas; o `montar.py` copia para a raiz da pasta final e o menu Ajuda abre). A fonte é `docs/manual/manual.html` com as capturas ao lado; o PDF sai com `python ferramentas/gerar_manual.py` (Edge sem janela). As capturas foram feitas com o vídeo de exemplo (barras de cor) salvo em `U:\SITES\LIBRAS_PARA_DCP\exemplo\saida`. Mudou a interface, refazer as capturas e o PDF.
3. Depois de tocar num servidor de cinema: publicar uma Release sem a marca de pré-lançamento.

## Pequenos pendentes
- `lancador/recursos.rc` diz versão 1.0.0; o README diz 0.1. Acertar na próxima recompilação do `.exe`.

## Detalhes que poupam tempo
- O timeline de origem no Resolve é 480x640 a 24 fps; o export intermediário pode ser H.264 ou ProRes, sem áudio.
- Um longa de 77 min tem 110.720 frames a 24 fps e gera um WAV de cerca de 665 MB.
- `lancador/Libras para DCP.exe` roda `app\python\pythonw.exe -E -s app\libras_dcp_gui.py`. Não usar `-I`: tira a pasta do script do caminho de importação.
- Wine não funcionou no ambiente onde isto foi construído, por isso o `.exe` saiu sem teste.
