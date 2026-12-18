# Libras para DCP

**Sign language video for Digital Cinema Packages.** Converts a sign language interpreter video into the WAV file that carries it on channel 15 of a DCP soundtrack, following [ISDCF Doc13](https://files.isdcf.com/papers/ISDCF-Doc13-Sign-Language-Video-Encoding-for-Digital-Cinema.pdf) — *Sign Language Video Encoding for Digital Cinema*.

The name comes from Libras, Brazilian Sign Language, but the output works for any sign language. The interface opens in Brazilian Portuguese; switch to English in *Configurações → Idioma / Language*.

[Leia em português](LEIA-ME.md)

![Main window, Convert tab](docs/captura-converter.png)

> **Status: version 0.1.** All 17 automated tests pass on Linux (ffmpeg 6.1.1) and on Windows 11 (ffmpeg 9.0). In a test DCP made with DCP-o-matic 2.18.43, channel 15 came out **bit-identical** to the WAV, the DCP passed libdcp verification, and the CPL carries the SLVS label and the sign language extension ([details, in Portuguese](docs/validacao-dcp-o-matic.md)). The tool has already been used to make a feature DCP. Not yet validated in a cinema with a sign language system.

## What it does

ISDCF Doc13 defines how to carry a sign language video inside a DCP without a separate picture track. The video is encoded as VP9, split into 2-second chunks, and each chunk is written as raw bytes into a mono PCM audio channel. A cinema server with a sign language decoder reads channel 15 and shows the interpreter on a second screen or a viewer device.

This program:

- Encodes the video as VP9, 480×640 (portrait), 24 fps, in 2-second chunks (48 frames), each one decodable on its own.
- Packs each chunk into a 288,000-byte block inside a mono, 48 kHz, 24-bit WAV, with the 20-byte header defined by Doc13.
- Fits any source into 480×640. By default the whole picture fits, centered, with bars (black or any color). A framing preview lets you zoom, crop and reposition a source with a different aspect ratio by dragging it with the mouse, and shows exactly what goes into the WAV.
- Plays both the source (with the framing applied) and the finished WAV inside the window, with a timeline, frame stepping and keyboard shortcuts.
- Takes 24 and 23.976 fps sources frame by frame. Other frame rates are converted to 24 fps, with a warning.
- Re-encodes only the chunk that does not fit its block, at a lower bit rate, instead of failing the whole job.
- Checks the result: WAV format, the header of every block, frame count against the source (and against the feature, if you give its length), and a keyframe every 48 frames.
- Writes a text report next to the WAV, ending with a verdict: approved or rejected.
- Checks, plays and exports WAV files made by other tools too, including the ISDCF reference scripts. Export as MP4 (H.264, plays anywhere) or WebM (the original VP9, not re-encoded).

## Download (Windows)

1. Download `Libras-para-DCP-…-windows-x64.zip` from [Releases](../../releases).
2. Unzip it anywhere and open `Libras para DCP.exe`. Nothing else to install: a portable Python comes inside `app/python`.
3. Install ffmpeg, if you don't have it: open a terminal and run `winget install ffmpeg`.

The `.exe` is not signed. On first launch Windows may show an "unknown publisher" warning; choose *More info → Run anyway*.

### Where it looks for ffmpeg

`ffmpeg`, `ffprobe` and `ffplay` are searched in this order:

1. the folder set in **Configurações** (Settings);
2. the `app/ffmpeg/` folder next to the program;
3. the system `PATH`.

ffmpeg must be built with `libvpx-vp9`. The common Windows builds (gyan.dev, BtbN) are.

## Using it

The window has a standard menu bar (Arquivo / Configurações / Ajuda — File / Settings / Help) and two tabs.

**Converter** (Convert)

On the left, the framing preview: the source as it will look in the 480×640 frame. Drag the picture to move it, use the mouse wheel or the Zoom field to resize it, or use the shortcuts *Caber* (fit, whole picture with bars), *Preencher* (fill, no bars, crops what spills over) and *Centralizar* (center). The timeline and buttons below move through the whole source.

On the right:

| Field | Meaning |
|---|---|
| Vídeo de entrada | Source video. Resolution, fps, frames and duration appear below it. |
| Pasta de saída / Nome do arquivo | Where the WAV goes. Default name: source name + `_SLVS_ch15.wav`. |
| Qualidade | *Boa* (good, slower: `-deadline good -speed 2`) or *Rápida* (fast, same settings as the ISDCF script). |
| Taxa de bits | VP9 bit rate in kb/s. Default 576, the same as the reference script (about half of each block). Maximum 1000, the Doc13 limit. |
| Cor das faixas | Color of the bars that fill 480×640. |
| Frames do filme | Optional. Length of the feature in frames or `HH:MM:SS:FF` at 24 fps, so the check can compare durations. |
| Manter arquivos temporários | Keep the intermediate chunks, for debugging. |
| Sobrescrever WAV existente | Overwrite a WAV with the same name. |

The log shows each step. When it finishes, **Abrir relatório** opens the report and **Abrir pasta** opens the output folder.

**Conferir e assistir** (Check and preview): open any Doc13 WAV and its video plays on the left, read straight from the WAV blocks, so even a feature-length file opens at once and you can jump anywhere. On the right, *Conferir* runs the full check and *Exportar vídeo* saves the video as MP4 (H.264) or WebM (VP9).

### Player shortcuts

| Key | Action |
|---|---|
| Space | play / pause |
| ← / → | previous / next frame |
| Shift + ← / → | back / forward 1 second |
| Home / End | start / end |

Click or drag on the timeline to go anywhere.

### Reading the report

Each line is `[OK]`, `[ATENÇÃO]` (warning) or `[ERRO]` (error), and the report ends with one of:

- `APROVADO` — the WAV follows ISDCF Doc13.
- `APROVADO COM RESSALVAS` — valid, but read the lines marked `ATENÇÃO` (for example, a source that was not 24 fps).
- `REPROVADO` — something is wrong; do not use this WAV in a DCP.

The last block is padded with zeros, so the WAV can be up to 2 seconds longer than the video. That is expected.

### Preparing the source

Export the interpreter at 480×640 or any portrait size, 24 fps, no audio. H.264 or ProRes both work. Make the sign language video the same length as the feature, starting at the first frame of the picture, so the channel stays in sync.

### In the DCP

Put the WAV on **channel 15** of a 16-channel soundtrack. Labelling the channel as SLVS and adding the `http://isdcf.com/2017/10/SignLanguageVideo` extension with the language tag to the CPL is done by the DCP mastering tool, not by this program.

In **DCP-o-matic** (tested with 2.18.43):

1. Set the DCP to 16 audio channels.
2. In the audio mapping of the sign language WAV, **untick C** (DCP-o-matic sends every mono WAV to the centre channel by default, which would play the data as loud noise) and tick only channel 15 ("Sign"). Keep the gain at 0 dB, with no fades or audio processing: any change to the samples breaks the video.
3. Set the sign language video language in the DCP metadata (Brazilian Sign Language is `bzs`).

Then check the finished, unencrypted DCP:

```
python ferramentas/conferir_dcp.py "DCP_FOLDER" "original.wav"
```

It reads the CPL labels, pulls channel 15 out of the audio MXF without conversion, compares it byte by byte with the original WAV and runs the full check. You want **IDÊNTICO** (identical) and **APROVADO** (approved).

## Command line

Requires Python 3.9 or newer (with Tkinter, for the interface) and ffmpeg with `libvpx-vp9`. Only the Python standard library is used.

```
python app/libras_dcp_gui.py                     # interface
python app/libras_dcp.py converter video.mov     # writes video_SLVS_ch15.wav
python app/libras_dcp.py conferir file.wav       # check
python app/libras_dcp.py extrair file.wav        # extract to .webm
python app/libras_dcp.py extrair file.wav --formato mp4   # export as H.264
python app/libras_dcp.py tocar file.wav          # play in ffplay
```

Options for `converter`:

```
-o, --saida FILE           output WAV
--qualidade boa|rapida     good (default) or fast
--taxa KBPS                bit rate, up to 1000 (default 576)
--cor COLOR                bar color: black, white, gray, #RRGGBB (or preto, branco, cinza)
--zoom PERCENT             picture size, 100 = whole picture fits the frame (default)
--posicao X:Y              offset from the center in pixels, e.g. 0:-40
--frames-filme N           feature length in frames or HH:MM:SS:FF, for the duration check
--manter-temporarios       keep intermediate files
--sobrescrever             overwrite the output
--ffmpeg FOLDER            (before the command) folder with ffmpeg/ffprobe/ffplay
--idioma pt|en             (before the command) language of messages and report
```

## Tests

```
python app/teste_libras_dcp.py
```

17 tests, about 90 seconds. They generate their own test videos with ffmpeg and cover packing, framing, the oversized-chunk fallback, paths with accents, corruption detection, cancellation, MP4 export, the player sources, missing translations and compatibility with the ISDCF `decode-vp9-wav` script.

## Building the Windows folder

```
python ferramentas/montar.py
```

Downloads the portable Python from [python-build-standalone](https://github.com/astral-sh/python-build-standalone), checks its SHA-256 and builds `dist/Libras para DCP/` plus a zip. The launcher `.exe` is a small C program, already compiled in `lancador/`; see [lancador/COMPILAR.md](lancador/COMPILAR.md) to rebuild it.

## Project layout

```
app/            engine (libras_dcp.py), interface (libras_dcp_gui.py), player (reprodutor.py),
                English texts (idiomas.py), tests, icon
lancador/       C source of the launcher, resources and the compiled .exe
ferramentas/    montar.py (builds the Windows folder), conferir_dcp.py (checks channel 15 of a finished DCP),
                fazer_icone.py (draws the icon), gerar_manual.py (builds the manual PDF)
docs/           format specification, design decisions and user manual (Portuguese; source in docs/manual/)
```

Format details and the reasons behind each choice are in [docs/especificacao.md](docs/especificacao.md).

## Credits and license

The chunk layout and packing logic follow the ISDCF reference scripts [`encode-vp9-wav` / `decode-vp9-wav`](https://github.com/ISDCF/Sign-Language-Video-Encoding) by Mike Radford (2017). This project is an independent rewrite in Python, with an interface, verification and reports; the original notice is kept in [NOTICE](NOTICE).

Made by Setup Filmes in Goiânia, Brazil.

Licensed under the [GNU General Public License v3.0](LICENSE). You can use, study, change and share it; if you distribute a changed version, its source must be released under the same license.
