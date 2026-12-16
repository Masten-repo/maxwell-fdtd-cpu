#pragma once
#include "cavite.hpp"

namespace maxwell {
struct Cavite : ChampsYee {
    using ChampsYee::ChampsYee;

    void avancer_h(double s) {
        // Les trois lignes H partagent leurs entrées E. Les dernières faces
        // n’existent que dans la direction propre à chaque composante.
#ifdef _OPENMP
        #pragma omp parallel for collapse(2) schedule(static)
#endif
        for (int i = 0; i <= nx; ++i) {
            for (int j = 0; j <= ny; ++j) {
                if (j < ny) {
                    for (int k = 0; k < nz; ++k)
                        hx(i,j,k) += s * ((ey(i,j,k+1) - ey(i,j,k)) - (ez(i,j+1,k) - ez(i,j,k)));
                }
                if (i < nx) {
                    for (int k = 0; k < nz; ++k)
                        hy(i,j,k) += s * ((ez(i+1,j,k) - ez(i,j,k)) - (ex(i,j,k+1) - ex(i,j,k)));
                }
                if (i < nx && j < ny) {
                    for (int k = 0; k <= nz; ++k)
                        hz(i,j,k) += s * ((ex(i,j+1,k) - ex(i,j,k)) - (ey(i+1,j,k) - ey(i,j,k)));
                }
            }
        }
    }

    void avancer_e(double s) {
        // La fin du parcours de H synchronise l’équipe avant ce demi-pas.
        // Les bornes excluent les arêtes tangentielles aux parois PEC.
#ifdef _OPENMP
        #pragma omp parallel for collapse(2) schedule(static)
#endif
        for (int i = 0; i < nx; ++i) {
            for (int j = 0; j < ny; ++j) {
                if (j > 0) {
                    for (int k = 1; k < nz; ++k)
                        ex(i,j,k) += s * ((hz(i,j,k) - hz(i,j-1,k)) - (hy(i,j,k) - hy(i,j,k-1)));
                }
                if (i > 0) {
                    for (int k = 1; k < nz; ++k)
                        ey(i,j,k) += s * ((hx(i,j,k) - hx(i,j,k-1)) - (hz(i,j,k) - hz(i-1,j,k)));
                }
                if (i > 0 && j > 0) {
                    for (int k = 0; k < nz; ++k)
                        ez(i,j,k) += s * ((hy(i,j,k) - hy(i-1,j,k)) - (hx(i,j,k) - hx(i,j-1,k)));
                }
            }
        }
    }

    void avancer_un_pas(double s) {
        avancer_h(s);
        avancer_e(s);
    }

    double sonde(Mode mode) const {
        const int i = nx/2, j = ny/2;
        if (mode == Mode::TE101) {
            const int k = nz/2;
            return 0.5 * (ey(i,j-1,k) + ey(i,j,k));
        }
        // Ez est nul au centre selon z pour TM111. On observe à z=d/4.
        const int k = nz/4;
        return 0.5 * (ez(i,j,k-1) + ez(i,j,k));
    }
};
}  // namespace maxwell
