// Témoin pour la mesure MBM sur l'ASUS x86. Le collecteur fixe CPU et priorité.
#include <csignal>
#include <cstdio>
#include <immintrin.h>
#include <string>
#include <sys/prctl.h>
#include <unistd.h>

int main(int argc, char** argv) {
    // Arrêter aussi la boucle si le collecteur disparaît pendant une campagne.
    if (prctl(PR_SET_PDEATHSIG, SIGTERM) != 0 || argc != 2 ||
        std::to_string(getppid()) != argv[1]) return 1;
    std::puts("pret");
    std::fflush(stdout);
    for (;;) _mm_pause();
}
