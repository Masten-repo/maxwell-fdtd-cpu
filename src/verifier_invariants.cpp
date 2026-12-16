// Les champs magnétiques du solveur sont exprimés en Z0 H (V/m).
#include "yee_cpu.hpp"
#include <algorithm>
#include <iomanip>
#include <iostream>
#ifdef _OPENMP
#include <omp.h>
#endif

namespace {
using namespace maxwell;

void majorer(double& maximum, double valeur) {
    if (!std::isfinite(valeur)) throw std::runtime_error("Champ ou résidu non fini.");
    maximum = std::max(maximum, std::abs(valeur));
}

struct Residus {
    double paroi = 0, divergence_e = 0, divergence_h = 0, energie = 0;
};

void verifier_champs(const Cavite& v, Residus& r) {
    for (int i = 0; i <= v.nx; ++i)
        for (int j = 0; j <= v.ny; ++j)
            for (int k = 0; k <= v.nz; ++k) {
                const bool face_x = i == 0 || i == v.nx;
                const bool face_y = j == 0 || j == v.ny;
                const bool face_z = k == 0 || k == v.nz;
                if (i < v.nx && (face_y || face_z)) majorer(r.paroi, v.ex(i,j,k));
                if (j < v.ny && (face_x || face_z)) majorer(r.paroi, v.ey(i,j,k));
                if (k < v.nz && (face_x || face_y)) majorer(r.paroi, v.ez(i,j,k));

                // h·div(E) aux sommets intérieurs ; les parois peuvent porter une charge.
                if (!face_x && !face_y && !face_z)
                    majorer(r.divergence_e, (v.ex(i,j,k) - v.ex(i-1,j,k))
                          + (v.ey(i,j,k) - v.ey(i,j-1,k)) + (v.ez(i,j,k) - v.ez(i,j,k-1)));
                // h·div(Z0 H) au centre de chaque cellule.
                if (i < v.nx && j < v.ny && k < v.nz)
                    majorer(r.divergence_h, (v.hx(i+1,j,k) - v.hx(i,j,k))
                          + (v.hy(i,j+1,k) - v.hy(i,j,k)) + (v.hz(i,j,k+1) - v.hz(i,j,k)));
            }
}

long double produit(const Champ& a, const Champ& b) {
    long double somme = 0;
    for (std::size_t n = 0; n < a.taille(); ++n)
        somme += static_cast<long double>(a.donnees()[n]) * b.donnees()[n];
    return somme;
}

Residus verifier(Mode mode, int nx) {
    Cavite v(nx);
    v.initialiser(mode);
    const double s = c * pas_temporel(nx) / (longueur_x / nx);
    v.avancer_h(-0.5 * s);
    long double initiale = 0;
    Residus r;
    for (int n = 0; n <= 256; ++n) {
        if (n % 16 == 0) {
            verifier_champs(v, r);
            const Champ hx_avant = v.hx, hy_avant = v.hy, hz_avant = v.hz;
            v.avancer_h(s);
            // Énergie de Yee à l'instant entier, au facteur constant epsilon0·h³/2 près.
            const long double energie = produit(v.ex, v.ex) + produit(v.ey, v.ey) + produit(v.ez, v.ez)
                 + produit(hx_avant, v.hx) + produit(hy_avant, v.hy) + produit(hz_avant, v.hz);
            if (!std::isfinite(energie) || energie <= 0) throw std::runtime_error("Énergie invalide.");
            if (n == 0) initiale = energie;
            majorer(r.energie, static_cast<double>(energie / initiale - 1));
        } else {
            v.avancer_h(s);
        }
        if (n < 256) v.avancer_e(s);
    }
    return r;
}
}  // namespace

int main() {
    try {
        int threads = 1;
#ifdef _OPENMP
        #pragma omp parallel
        {
            #pragma omp single
            threads = omp_get_num_threads();
        }
#endif
        std::cout << "mode,nx,threads,max_E_tangent_V_m,max_h_div_E_V_m,max_h_div_Z0H_V_m,derive_energie_relative\n"
                  << std::scientific << std::setprecision(8);
        for (const auto mode : {Mode::TE101, Mode::TM111})
            for (const int nx : {12, 24, 48}) {
                const auto r = verifier(mode, nx);
                std::cout << (mode == Mode::TE101 ? "TE101" : "TM111") << ',' << nx << ',' << threads
                          << ',' << r.paroi << ',' << r.divergence_e << ',' << r.divergence_h << ',' << r.energie << '\n';
                if (r.paroi != 0 || r.divergence_e > 1e-11 || r.divergence_h > 1e-11 || r.energie > 1e-11)
                    throw std::runtime_error("Critère physique dépassé (voir la dernière ligne).");
            }
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
