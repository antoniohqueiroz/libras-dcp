// Lançador do "Libras para DCP": abre app\libras_dcp_gui.py com o Python portátil de app\python.
#include <windows.h>
#include <wchar.h>

static int existe(const wchar_t *p) {
    DWORD a = GetFileAttributesW(p);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

int WINAPI wWinMain(HINSTANCE h, HINSTANCE hp, PWSTR args, int show) {
    static wchar_t raiz[32768], py[32768], script[32768], app[32768], cmd[32768 * 2 + 64];
    DWORD n = GetModuleFileNameW(NULL, raiz, 32767);
    if (n == 0 || n >= 32767) return 1;
    wchar_t *barra = wcsrchr(raiz, L'\\');
    if (!barra) return 1;
    *barra = 0;
    _snwprintf(app, 32767, L"%ls\\app", raiz);
    _snwprintf(py, 32767, L"%ls\\python\\pythonw.exe", app);
    _snwprintf(script, 32767, L"%ls\\libras_dcp_gui.py", app);
    if (!existe(py) || !existe(script)) {
        MessageBoxW(NULL,
            L"N\u00e3o encontrei os arquivos do programa na pasta \"app\".\n\n"
            L"Mantenha este .exe junto da pasta \"app\" (copie a pasta \"Libras para DCP\" inteira).",
            L"Libras para DCP", MB_ICONERROR | MB_OK);
        return 2;
    }
    _snwprintf(cmd, 32768 * 2 + 63, L"\"%ls\" -E -s \"%ls\"", py, script);
    STARTUPINFOW si; PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof si); si.cb = sizeof si; ZeroMemory(&pi, sizeof pi);
    if (!CreateProcessW(py, cmd, NULL, NULL, FALSE, 0, NULL, app, &si, &pi)) {
        MessageBoxW(NULL, L"N\u00e3o foi poss\u00edvel abrir o programa (falha ao iniciar o Python da pasta \"app\").",
                    L"Libras para DCP", MB_ICONERROR | MB_OK);
        return 3;
    }
    CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
    return 0;
}
