// Windows GUI stub. Always load the adjacent private runtime by absolute path.
#include <windows.h>

int WINAPI wWinMain(HINSTANCE a, HINSTANCE b, PWSTR cmd, int show) {
    WCHAR path[32768], line[32768];
    DWORD n = GetModuleFileNameW(NULL,path,32768);
    if (!n || n >= 32680) goto error;
    while (n && path[n - 1] != L'\\') --n;
    if (!n) goto error;
    path[n] = 0;
    lstrcatW(path,L"runtime\\pythonw.exe");
    lstrcpyW(line,L"\"");
    lstrcatW(line,path);
    lstrcatW(line,L"\" -I -B -m pointerloom_start");
    STARTUPINFOW si = {0};
    PROCESS_INFORMATION pi = {0};
    si.cb = sizeof(si);
    if (!CreateProcessW(path,line,NULL,NULL,FALSE,0,NULL,NULL,&si,&pi)) goto error;
    CloseHandle(pi.hThread);
    WaitForSingleObject(pi.hProcess,INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(pi.hProcess,&code);
    CloseHandle(pi.hProcess);
    if (!code) return 0;
error:
    MessageBoxW(NULL,L"Pointerloom could not start. Extract the entire ZIP, including the runtime folder. Run Check.cmd for details.",L"Pointerloom",MB_ICONERROR|MB_OK);
    return 1;
}
