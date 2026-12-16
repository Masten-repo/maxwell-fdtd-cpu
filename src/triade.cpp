// Triade FP64 pour étalonner le chemin mémoire du benchmark de Yee.
#include "profil_linux.hpp"
#include <algorithm>
#include <charconv>
#include <csignal>
#include <chrono>
#include <cstddef>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string_view>
#include <vector>
#ifdef _OPENMP
#include <omp.h>
#endif

namespace {
volatile std::sig_atomic_t arret_demande = 0;
void demander_arret(int) { arret_demande = 1; }
}

double instant_monotone() {
    timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) != 0) throw std::runtime_error("Horloge indisponible.");
    return t.tv_sec + 1e-9 * t.tv_nsec;
}

int main(int argc, char** argv) {
    if (argc != 2) return 1;
    const std::string_view texte(argv[1]);
    const bool voisin = texte == "--voisin-cache" || texte == "--voisin-dram";
    int tours = 0;
    if (voisin) {
        if (std::signal(SIGTERM, demander_arret) == SIG_ERR) return 1;
    } else {
        const auto fin_texte = texte.data() + texte.size();
        const auto lu = std::from_chars(texte.data(), fin_texte, tours);
        if (lu.ec != std::errc{} || lu.ptr != fin_texte || tours < 1) return 1;
    }

    // À quatre cœurs : 96 Kio de tableaux par cœur pour le témoin en cache.
    const std::size_t n = texte == "--voisin-cache" ? 16 * 1024 : 8 * 1024 * 1024;
    std::unique_ptr<double[]> a(new double[n]), b(new double[n]), c(new double[n]);
    int threads = 1;
    const bool afficher_placement = std::getenv("MAXWELL_PLACEMENT") != nullptr;
#ifdef _OPENMP
    #pragma omp parallel
    {
        if (afficher_placement) relever_placement(omp_get_thread_num());
        #pragma omp single
        threads = omp_get_num_threads();
    }
#else
    if (afficher_placement) relever_placement(0);
#endif
    #pragma omp parallel for schedule(static)
    for (std::size_t i = 0; i < n; ++i) {
        a[i] = 0;
        b[i] = 1;
        c[i] = 1 + (i % 8);
    }

    auto triade = [&]() {
        #pragma omp parallel for schedule(static)
        for (std::size_t i = 0; i < n; ++i)
            a[i] = b[i] + 3.0 * c[i];
        a.swap(b);
    };
    constexpr int echauffement = 5;
    for (int j = 0; j < echauffement; ++j) triade();
    const char* trace = std::getenv("MAXWELL_TRACE_TRIADE");
    std::vector<double> bornes;
    if (trace) {
        bornes.reserve(static_cast<std::size_t>(tours) + 1);
        std::cerr << "TRIADE_PRETE\n" << std::flush;
        bornes.push_back(instant_monotone());
    }
    const double debut_voisin = voisin ? instant_monotone() : 0;
    if (voisin) std::cout << "TRIADE_PRETE\n" << std::flush;
    const auto debut = std::chrono::steady_clock::now();
    if (voisin) {
        while (!arret_demande) {
            triade();
            ++tours;
        }
    } else {
        for (int j = 0; j < tours; ++j) {
            triade();
            if (trace) bornes.push_back(instant_monotone());
        }
    }
    const auto fin = std::chrono::steady_clock::now();
    const double fin_voisin = voisin ? instant_monotone() : 0;
    const std::chrono::duration<double> temps = fin - debut;
    if (trace) {
        std::ofstream fichier(trace);
        fichier << std::setprecision(17);
        for (double t : bornes) fichier << t << '\n';
        if (!fichier) return 1;
    }

    // Les entrées entières rendent ce contrôle exact en double précision.
    for (std::size_t i = 0; i < n; ++i) {
        if (b[i] != 1.0 + 3.0 * (double(tours) + echauffement) * (1 + i % 8)) {
            std::cerr << "Échec de la validation de la triade.\n";
            return 1;
        }
    }
    std::cout << std::setprecision(17) << "threads,elements,pas,secondes";
    if (voisin) std::cout << ",debut_mono_s,fin_mono_s";
    std::cout << '\n' << threads << ',' << n << ',' << tours << ',' << temps.count();
    if (voisin) std::cout << ',' << debut_voisin << ',' << fin_voisin;
    std::cout << '\n';
}
