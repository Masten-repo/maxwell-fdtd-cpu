"""Valider les traces du solveur de Yee 3D et mesurer l'ordre sur la fréquence."""
from io import StringIO
from pathlib import Path
import subprocess

import numpy as np

from essai_te101 import A, B, C, D, frequence_sonde, simuler

EXE_CPU = Path(__file__).resolve().parents[1] / "build" / "maxwell3d"


def references_modales(mode, nx):
    """Fréquence continue, pas de temps, phase de Yee par pas et amplitude à la sonde."""
    h = A / nx
    dt = 0.9 * h / (C * np.sqrt(3))
    if mode == "TE101":
        indices = np.array([1, 0, 1])
        amplitude = 1.0
    else:
        indices = np.array([1, 1, 1])
        # Moyenne de deux arêtes de part et d'autre du point (a/2,b/2,d/4).
        amplitude = np.cos(np.pi / 4) * np.cos(np.pi * h / (2 * D))

    k = np.pi * indices / np.array([A, B, D])
    f_theorie = C * np.linalg.norm(k) / (2 * np.pi)
    # Relation de dispersion de Yee sur grille cubique, avec le même pas de temps.
    sinus = (C * dt / h) * np.linalg.norm(np.sin(k * h / 2))
    return f_theorie, dt, 2 * np.arcsin(sinus), amplitude


def lire_sonde(exe, mode, nx):
    csv = subprocess.check_output([exe, mode, str(nx)], text=True)
    return np.loadtxt(StringIO(csv), delimiter=",", skiprows=1, unpack=True)


def verifier_maillage(mode, nx):
    t, sonde = lire_sonde(EXE_CPU, mode, nx)
    f_theorie, dt, phase, amplitude = references_modales(mode, nx)
    duree = 4e-9
    pas = np.arange(int(np.ceil(duree / dt)) + 1)
    np.testing.assert_allclose(t, pas * dt, rtol=3e-15, atol=0)
    if mode == "TE101":
        _, reference = simuler(nx, duree)
        np.testing.assert_allclose(sonde, reference, rtol=0, atol=3e-10)
    trace_attendue = amplitude * np.cos(phase * pas)
    np.testing.assert_allclose(sonde, trace_attendue, rtol=0, atol=3e-10)
    f_mesuree = frequence_sonde(t, sonde)
    return f_mesuree, abs(f_mesuree / f_theorie - 1)


def main():
    print("Mode     Cellules x×y×z   Fréquence (GHz)   Erreur (%)    Ordre")
    for mode in ("TE101", "TM111"):
        erreur_avant = None
        for nx in (12, 24, 48):
            frequence, erreur = verifier_maillage(mode, nx)
            ordre = "—"
            if erreur_avant is not None:
                p = np.log2(erreur_avant / erreur)
                if not 1.9 < p < 2.1:
                    raise RuntimeError(f"{mode}, nx={nx} : ordre inattendu ({p:.4f})")
                ordre = f"{p:.4f}"
            cellules = f"{nx}×{nx // 2}×{4 * nx // 3}"
            print(f"{mode:8s} {cellules:>14s} {frequence * 1e-9:17.6f} {100 * erreur:12.5f} {ordre:>8s}")
            erreur_avant = erreur


if __name__ == "__main__":
    main()
