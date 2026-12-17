# Lançador (.exe)

`Libras para DCP.exe` é um programa pequeno em C que abre `app\libras_dcp_gui.py` com o Python portátil de `app\python`. O ícone e as informações de versão ficam em `recursos.rc`.

O `.exe` compilado está nesta pasta e é o que `ferramentas/montar.py` copia. Só recompile se mudar `lancador.c`, `recursos.rc` ou o ícone.

## Compilar com MinGW-w64

Copie `app/icone.ico` para esta pasta e rode:

```
x86_64-w64-mingw32-windres --codepage=65001 recursos.rc -O coff -o recursos.o
x86_64-w64-mingw32-gcc -O2 -s -municode -mwindows -finput-charset=UTF-8 lancador.c recursos.o -o "Libras para DCP.exe"
```

No Linux: `apt install gcc-mingw-w64-x86-64`. No Windows: MSYS2 (pacote `mingw-w64-x86_64-gcc`) ou w64devkit; nesses, os comandos são `windres` e `gcc`.

O `.exe` não é assinado. O Windows pode mostrar o aviso de editor desconhecido na primeira execução.
