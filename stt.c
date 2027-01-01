// stt: raw 16 kHz mono f32le on stdin -> Uzbek text on stdout
#include <stdio.h>
#include <string.h>
#include "tinyasr.h"
int main(int argc, char **argv) {
    char err[512] = "";
    tinyasr_models *m = tinyasr_load_file(argv[1], argv[2], err, sizeof err);
    tinyasr_set_threads(m, 4);
    tinyasr_file *f = tinyasr_file_new(m, argc > 3 ? argv[3] : "uz", 0, err, sizeof err);
    if (!f) { fprintf(stderr, "%s\n", err); return 1; }
    static float pcm[16000];
    size_t n; const char *j;
    int done = 0;
    for (;;) {
        n = fread(pcm, sizeof(float), 16000, stdin);
        if (n) tinyasr_file_push(f, pcm, n); else if (!done) { tinyasr_file_finish(f); done = 1; }
        while ((j = tinyasr_file_next(f))) puts(j);   // JSON arrays of {"text","start","end"}; stt.sh joins them
        if (!n) break;
    }
    return 0;
}
