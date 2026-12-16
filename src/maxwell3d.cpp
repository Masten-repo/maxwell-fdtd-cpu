// Cavité PEC en unités SI. Les trois champs magnétiques stockent Z0*H en V/m.
#include "yee_cpu.hpp"
#include "profil_linux.hpp"
#include <chrono>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string_view>
#ifdef _OPENMP
#include <omp.h>
#endif

namespace {
using namespace maxwell;

void mesurer_debit(Cavite& cavite, Mode mode, double s, int pas) {
    int threads = 1;
    const bool afficher_placement = std::getenv("MAXWELL_PLACEMENT") != nullptr;
    const char* controle = std::getenv("MAXWELL_PERF_DIR");
#ifdef _OPENMP
    omp_set_dynamic(0);
    #pragma omp parallel
    {
        if (afficher_placement) relever_placement(omp_get_thread_num());
        #pragma omp single
        threads = omp_get_num_threads();
    }
#else
    if (afficher_placement) relever_placement(0);
#endif
    constexpr int echauffement = 5;
    for (int n = 0; n < echauffement; ++n)
        cavite.avancer_un_pas(s);

    commande_perf(controle, "enable\n");
    const auto debut = std::chrono::steady_clock::now();
    for (int n = 0; n < pas; ++n)
        cavite.avancer_un_pas(s);
    const auto fin = std::chrono::steady_clock::now();
    commande_perf(controle, "disable\n");
    const std::chrono::duration<double> temps = fin - debut;

    std::cout << "threads,echauffement,pas,secondes,sonde_finale\n"
              << threads << ',' << echauffement << ',' << pas << ','
              << temps.count() << ',' << cavite.sonde(mode) << '\n';
}

void simuler(Mode mode, int nx, int pas_bench) {
    Cavite cavite(nx);
    const double h = longueur_x / nx;
    const double dt = pas_temporel(nx);
    const double s = c*dt/h;
    const auto pas = static_cast<long long>(std::ceil(duree/dt));
    cavite.initialiser(mode);
    cavite.avancer_h(-0.5*s);  // De H(0)=0 à H(-dt/2).
    std::cout << std::setprecision(17);
    if (pas_bench > 0) {
        mesurer_debit(cavite, mode, s, pas_bench);
        return;
    }
    std::cout << (mode == Mode::TE101 ? "t_s,Ey_V_par_m\n" : "t_s,Ez_V_par_m\n");
    std::cout << 0 << ',' << cavite.sonde(mode) << '\n';
    for (long long n = 1; n <= pas; ++n) {
        cavite.avancer_un_pas(s);
        std::cout << n*dt << ',' << cavite.sonde(mode) << '\n';
    }
}

}  // namespace

int main(int argc, char** argv) {
    try {
        if (argc != 3 && !(argc == 5 && std::string_view(argv[3]) == "--bench"))
            throw std::invalid_argument("Usage : maxwell3d TE101|TM111 nx [--bench pas]");
        const auto mode = maxwell::lire_mode(argv[1]);
        const int nx = maxwell::lire_resolution(argv[2]);
        const int pas_bench = argc == 5 ? maxwell::entier_positif(argv[4]) : 0;
        simuler(mode, nx, pas_bench);
    } catch (const std::exception& erreur) {
        std::cerr << erreur.what() << '\n';
        return 1;
    }
}
