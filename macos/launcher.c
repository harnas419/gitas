/*
 * Program startowy aplikacji Gitas.app.
 *
 * Uruchamia Pythona WEWNĄTRZ własnego procesu (zamiast osobnego „python3"), dzięki czemu:
 *   - w Docku i na pasku menu widać „Gitas" z ikoną aplikacji,
 *   - macOS pyta o mikrofon dla aplikacji „Gitas" (a nie dla Terminala).
 *
 * Ścieżki są wpisywane przy budowaniu (skrypt zbuduj_aplikacje.sh):
 *   PROJECT_DIR  – folder projektu
 *   PY_HOME      – instalacja Pythona (uv)
 *   VENV_SITE    – site-packages środowiska .venv projektu
 *   VENV_PY      – python z .venv (dla bibliotek, które pytają o sys.executable)
 */
#include <Python.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#ifndef PROJECT_DIR
#error "PROJECT_DIR not set"
#endif

static void show_error(const char *log_path) {
    char cmd[2048];
    snprintf(cmd, sizeof cmd,
             "osascript -e 'display dialog \"Gitas zakończył się błędem.\\n\\n"
             "Szczegóły są w pliku:\\n%s\" buttons {\"OK\"} default button 1 "
             "with title \"Gitas\" with icon caution' >/dev/null 2>&1",
             log_path);
    system(cmd);
}

int main(int argc, char **argv) {
    (void)argc;
    (void)argv;
    const char *home = getenv("HOME");
    char log_dir[1024], log_path[1100];
    snprintf(log_dir, sizeof log_dir, "%s/Library/Logs", home ? home : "/tmp");
    snprintf(log_path, sizeof log_path, "%s/Gitas.log", log_dir);

    /* wszystko, co program wypisuje, trafia do pliku z logiem */
    freopen(log_path, "w", stdout);
    freopen(log_path, "a", stderr);
    setvbuf(stdout, NULL, _IOLBF, 0);

    if (chdir(PROJECT_DIR) != 0) {
        fprintf(stderr, "Nie znaleziono folderu projektu: %s\n"
                        "Jeśli przeniosłeś folder gitara, uruchom ponownie zbuduj_aplikacje.sh\n",
                PROJECT_DIR);
        show_error(log_path);
        return 1;
    }

    setenv("PYTHONHOME", PY_HOME, 1);
    setenv("PYTHONNOUSERSITE", "1", 1);
    setenv("PYTHONUNBUFFERED", "1", 1);
    setenv("GLOG_minloglevel", "2", 1);

    const char *code =
        "import site, sys\n"
        "site.addsitedir('" VENV_SITE "')\n"
        "sys.executable = '" VENV_PY "'\n"
        "sys._base_executable = '" VENV_PY "'\n"
        "sys.argv = ['gitara']\n"
        "from gitara.learn_app import main\n"
        "sys.exit(main())\n";

    char *py_argv[] = {"Gitas", "-c", (char *)code, NULL};
    int rc = Py_BytesMain(3, py_argv);
    if (rc != 0) {
        show_error(log_path);
    }
    return rc;
}
