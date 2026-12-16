#pragma once
#include <charconv>
#include <cmath>
#include <cstddef>
#include <limits>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace maxwell {
constexpr double c = 299792458.0;
constexpr double longueur_x = 0.030;
constexpr double duree = 4e-9;
constexpr double pi = 3.14159265358979323846;

struct Indices {
    int x, y, z;
};

// Bornes supérieures exclues. z est contigu en mémoire.
template<class Operation>
void parcourir(Indices debut, Indices fin, Operation operation) {
#ifdef _OPENMP
    #pragma omp parallel for collapse(2) schedule(static)
#endif
    for (int i = debut.x; i < fin.x; ++i)
        for (int j = debut.y; j < fin.y; ++j)
            for (int k = debut.z; k < fin.z; ++k)
                operation(i, j, k);
}

class Champ {
public:
    Champ(int nx, int ny, int nz) : ny_(ny), nz_(nz) {
        if (static_cast<std::size_t>(nx) > valeurs_.max_size() / ny / nz)
            throw std::length_error("Maillage trop grand.");
        valeurs_.resize(static_cast<std::size_t>(nx) * ny * nz);
    }

    double& operator()(int i, int j, int k) { return valeurs_[index(i, j, k)]; }
    double operator()(int i, int j, int k) const { return valeurs_[index(i, j, k)]; }

    const double* donnees() const { return valeurs_.data(); }
    std::size_t taille() const { return valeurs_.size(); }
    int ny() const { return ny_; }
    int nz() const { return nz_; }

private:
    std::size_t index(int i, int j, int k) const {
        return (static_cast<std::size_t>(i) * ny_ + j) * nz_ + k;
    }

    int ny_, nz_;
    std::vector<double> valeurs_;
};

enum class Mode { TE101, TM111 };

struct ChampsYee {
    int nx, ny, nz;
    Champ ex, ey, ez, hx, hy, hz;

    explicit ChampsYee(int resolution)
        : nx(resolution), ny(nx / 2), nz(nx / 3 * 4),
          ex(nx, ny + 1, nz + 1), ey(nx + 1, ny, nz + 1), ez(nx + 1, ny + 1, nz),
          hx(nx + 1, ny, nz), hy(nx, ny + 1, nz), hz(nx, ny, nz + 1) {}

    void initialiser(Mode mode) {
        // Les composantes tangentielles de E sur les six parois restent à zéro.
        if (mode == Mode::TE101) {
            parcourir({1, 0, 1}, {nx, ny, nz}, [&](int i, int j, int k) {
                ey(i,j,k) = std::sin(pi*i/nx) * std::sin(pi*k/nz);
            });
            return;
        }

        // Polarisation TM111 discrète : div_h E = 0 et Hz = 0.
        const double sx = std::sin(pi/(2.0*nx));
        const double sy = std::sin(pi/(2.0*ny));
        const double sz = std::sin(pi/(2.0*nz));
        const double transverse = sx*sx + sy*sy;
        const double ax = -sx*sz/transverse;
        const double ay = -sy*sz/transverse;
        parcourir({0, 1, 1}, {nx, ny, nz}, [&](int i, int j, int k) {
            ex(i,j,k) = ax * std::cos(pi*(i+0.5)/nx) * std::sin(pi*j/ny) * std::sin(pi*k/nz);
        });
        parcourir({1, 0, 1}, {nx, ny, nz}, [&](int i, int j, int k) {
            ey(i,j,k) = ay * std::sin(pi*i/nx) * std::cos(pi*(j+0.5)/ny) * std::sin(pi*k/nz);
        });
        parcourir({1, 1, 0}, {nx, ny, nz}, [&](int i, int j, int k) {
            ez(i,j,k) = std::sin(pi*i/nx) * std::sin(pi*j/ny) * std::cos(pi*(k+0.5)/nz);
        });
    }
};

inline double pas_temporel(int nx) {
    return 0.9 * (longueur_x / nx) / (c * std::sqrt(3.0));
}

inline int entier_positif(std::string_view texte) {
    int valeur = 0;
    const auto fin = texte.data() + texte.size();
    const auto lecture = std::from_chars(texte.data(), fin, valeur);
    if (lecture.ec != std::errc{} || lecture.ptr != fin || valeur <= 0)
        throw std::invalid_argument("nx et le nombre de pas doivent être des entiers positifs.");
    return valeur;
}

inline Mode lire_mode(std::string_view nom) {
    if (nom == "TE101") return Mode::TE101;
    if (nom == "TM111") return Mode::TM111;
    throw std::invalid_argument("Les modes disponibles sont TE101 et TM111.");
}

inline int lire_resolution(std::string_view texte) {
    const int nx = entier_positif(texte);
    if (nx % 12 != 0)
        throw std::invalid_argument("nx doit être un multiple positif de 12.");
    // nz = 4*nx/3 doit aussi tenir dans un int (avec une face supplémentaire).
    if (nx/3 >= std::numeric_limits<int>::max()/4)
        throw std::length_error("Maillage trop grand.");
    return nx;
}
}  // namespace maxwell
