/* Chat Backup.exe: starts the app with the Python that is installed next to it. */
#include <windows.h>
#include <wchar.h>
int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, PWSTR args, int show) {
    static wchar_t dir[4096], exe[4200], cmd[8600];
    DWORD n = GetModuleFileNameW(NULL, dir, 4096);
    if (n && n < 4096) {
        *wcsrchr(dir, L'\\') = 0;
        swprintf(exe, 4200, L"%ls\\python\\pythonw.exe", dir);
        swprintf(cmd, 8600, L"\"%ls\" -B \"%ls\\app\\server.py\"", exe, dir);
        STARTUPINFOW si = { .cb = sizeof si };
        PROCESS_INFORMATION pi;
        if (CreateProcessW(exe, cmd, NULL, NULL, FALSE, 0, NULL, dir, &si, &pi)) {
            CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
            return 0;
        }
    }
    MessageBoxW(NULL, L"The app could not start. Install it again.", L"Chat Backup for iPhone", MB_ICONERROR);
    return 1;
}
