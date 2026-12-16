"""Essai CPU du mode TE101 dans son plan de symétrie x-z (unités SI)."""
import argparse
import csv
from pathlib import Path

import numpy as np


C = 299_792_458.0
A, B, D = 0.030, 0.015, 0.040
F_THEORIE = 0.5 * C * np.hypot(1 / A, 1 / D)


def simuler(nx, duree):
    """Intégrer les composantes Ey, Hx et Hz. On stocke Z0*H en V/m."""
    nz = 4 * nx // 3
    h = A / nx
    dt = 0.9 * h / (C * np.sqrt(3))  # Même CFL que pour le maillage 3D.
    s = C * dt / h
    x = np.linspace(0, A, nx + 1)
    z = np.linspace(0, D, nz + 1)
    ey = np.sin(np.pi * x[:, None] / A) * np.sin(np.pi * z[None, :] / D)
    ey[[0, -1], :] = 0
    ey[:, [0, -1]] = 0

    # E à t=0, H à t=-dt/2. La demi-marche arrière impose H(0)=0.
    hx = -0.5 * s * np.diff(ey, axis=1)
    hz = 0.5 * s * np.diff(ey, axis=0)
    t = np.arange(int(np.ceil(duree / dt)) + 1) * dt
    sonde = np.empty(t.size)
    sonde[0] = ey[nx // 2, nz // 2]
    for n in range(1, t.size):
        hx += s * np.diff(ey, axis=1)
        hz -= s * np.diff(ey, axis=0)
        rotationnel = np.diff(hx[1:-1, :], axis=1) - np.diff(hz[:, 1:-1], axis=0)
        ey[1:-1, 1:-1] += s * rotationnel
        sonde[n] = ey[nx // 2, nz // 2]
    return t, sonde


def frequence_sonde(t, signal):
    """Mesurer la période moyenne entre passages croissants par zéro."""
    i = np.flatnonzero((signal[:-1] < 0) & (signal[1:] >= 0))
    if len(i) < 3:
        raise ValueError("La durée doit contenir au moins trois passages croissants.")
    passages = t[i] - signal[i] * (t[i + 1] - t[i]) / (signal[i + 1] - signal[i])
    periodes = np.diff(passages)
    return 1 / periodes.mean()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sortie", type=Path, default=Path("build/reference"))
    args = parser.parse_args()
    args.sortie.mkdir(parents=True, exist_ok=True)
    with (args.sortie / "convergence.csv").open("w", newline="") as fichier:
        tableau = csv.writer(fichier)
        tableau.writerow(["nx", "nz", "h_mm", "dt_ps", "f_sonde_GHz", "erreur_pct", "ordre"])
        erreur_avant = None
        for nx in (12, 24, 48):
            t, signal = simuler(nx, 4e-9)
            f = frequence_sonde(t, signal)
            erreur = abs(f / F_THEORIE - 1)
            ordre = "" if erreur_avant is None else f"{np.log2(erreur_avant / erreur):.4f}"
            tableau.writerow([nx, 4 * nx // 3, A / nx * 1e3, t[1] * 1e12, f * 1e-9, 100 * erreur, ordre])
            np.savetxt(args.sortie / f"sonde_{nx}.csv", np.column_stack((t, signal)),
                       delimiter=",", header="t_s,Ey_V_par_m", comments="")
            erreur_avant = erreur
    print((args.sortie / "convergence.csv").read_text(), end="")


if __name__ == "__main__":
    main()
