/*
 * Program startowy SAMODZIELNEJ Gitas.app (wersja do wysłania komuś).
 *
 * W odróżnieniu od launcher.c nie ma żadnych ścieżek z tego komputera: wszystko znajduje
 * względem siebie, wewnątrz paczki:
 *   Gitas.app/Contents/MacOS/Gitas                 – ten program
 *   Gitas.app/Contents/Resources/python            – Python (wersja przenośna)
 *   Gitas.app/Contents/Resources/site-packages     – biblioteki (numpy, librosa, opencv…)
 *   Gitas.app/Contents/Resources/app/src           – kod Gitas
 * Postępy i teksty zapisują się w ~/Library/Application Support/Gitas
 * (w środku aplikacji nie wolno nic zapisywać), log: ~/Library/Logs/Gitas.log.
 */
#include <Python.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static void show_error(const char *log_path) {
    char cmd[2048];
    snprintf(cmd, sizeof cmd,
             "osascript -e 'display dialog \"Gitas zakończył się błędem.\\n\\n"
             "Szczegóły są w pliku:\\n%s\" buttons {\"OK\"} default button 1 "
             "with title \"Gitas\" with icon caution' >/dev/null 2>&1",
             log_path);
    system(cmd);
}

static void mkdirs(const char *path) {
    char tmp[PATH_MAX];
    snprintf(tmp, sizeof tmp, "%s", path);
    for (char *p = tmp + 1; *p; p++) {
        if (*p == '/') {
            *p = '\0';
            mkdir(tmp, 0755);
            *p = '/';
        }
    }
    mkdir(tmp, 0755);
}

int main(int argc, char **argv) {
    const char *home = getenv("HOME");
    if (!home) home = "/tmp";
    char log_dir[PATH_MAX], log_path[PATH_MAX], data_dir[PATH_MAX], cache_dir[PATH_MAX];
    snprintf(log_dir, sizeof log_dir, "%s/Library/Logs", home);
    snprintf(log_path, sizeof log_path, "%s/Gitas.log", log_dir);
    snprintf(data_dir, sizeof data_dir, "%s/Library/Application Support/Gitas", home);
    snprintf(cache_dir, sizeof cache_dir, "%s/Library/Caches/Gitas/numba", home);
    mkdirs(log_dir);
    mkdirs(data_dir);
    mkdirs(cache_dir);

    freopen(log_path, "w", stdout);
    freopen(log_path, "a", stderr);
    setvbuf(stdout, NULL, _IOLBF, 0);

    /* gdzie leży ta aplikacja? …/Gitas.app/Contents/MacOS/Gitas → …/Contents/Resources */
    char exe[PATH_MAX], real[PATH_MAX], res[PATH_MAX];
    uint32_t size = sizeof exe;
    if (_NSGetExecutablePath(exe, &size) != 0 || !realpath(exe, real)) {
        fprintf(stderr, "Nie mogę ustalić położenia aplikacji\n");
        show_error(log_path);
        return 1;
    }
    char *slash = strrchr(real, '/');           /* …/Contents/MacOS */
    if (slash) *slash = '\0';
    slash = strrchr(real, '/');                 /* …/Contents */
    if (slash) *slash = '\0';
    snprintf(res, sizeof res, "%s/Resources", real);

    char py_home[PATH_MAX];
    snprintf(py_home, sizeof py_home, "%s/python", res);
    setenv("PYTHONHOME", py_home, 1);
    setenv("GITAS_RES", res, 1);
    setenv("GITAS_DATA_DIR", data_dir, 1);
    setenv("NUMBA_CACHE_DIR", cache_dir, 1);
    setenv("PYTHONNOUSERSITE", "1", 1);
    setenv("PYTHONDONTWRITEBYTECODE", "1", 1);  /* nic nie zapisujemy w środku aplikacji */
    setenv("PYTHONUNBUFFERED", "1", 1);
    if (chdir(data_dir) != 0) chdir(home);

    const char *code =
        "import os, site, sys\n"
        "res = os.environ['GITAS_RES']\n"
        "site.addsitedir(os.path.join(res, 'site-packages'))\n"
        "sys.path.insert(0, os.path.join(res, 'app', 'src'))\n"
        "sys.executable = os.path.join(res, 'python', 'bin', 'python3.12')\n"
        "sys._base_executable = sys.executable\n"
        "sys.argv = ['gitara'] + sys.argv[1:]\n"
        "from gitara.learn_app import main\n"
        "sys.exit(main())\n";

    /* argumenty po nazwie programu przekazujemy dalej (np. --seconds w testach) */
    char **py_argv = calloc((size_t)argc + 3, sizeof(char *));
    py_argv[0] = "Gitas";
    py_argv[1] = "-c";
    py_argv[2] = (char *)code;
    int n = 3;
    for (int i = 1; i < argc; i++) {
        if (strncmp(argv[i], "-psn", 4) == 0) continue;   /* stary argument od Findera */
        py_argv[n++] = argv[i];
    }
    int rc = Py_BytesMain(n, py_argv);
    if (rc != 0) show_error(log_path);
    return rc;
}
