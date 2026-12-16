// Diagnostic Linux optionnel. Les calculs de Yee restent communs aux deux modes.
#pragma once

#include <cstdlib>
#include <stdexcept>
#ifdef __linux__
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <fstream>
#include <poll.h>
#include <sched.h>
#include <string>
#include <unistd.h>
#endif

inline void relever_placement(int thread) {
#ifdef __linux__
    std::ifstream statut("/proc/thread-self/status");
    std::string ligne, masque = "inconnu";
    while (std::getline(statut, ligne)) {
        if (ligne.rfind("Cpus_allowed_list:", 0) == 0) {
            masque = ligne.substr(ligne.find(':') + 1);
            break;
        }
    }
    std::fprintf(stderr, "thread=%d cpu_observe=%d cpu_autorises=%s\n",
                 thread, sched_getcpu(), masque.c_str());
#else
    (void)thread;
#endif
}

// perf stat possède l'autre extrémité des deux FIFO avant de lancer le solveur.
inline void commande_perf(const char* dossier, const char* commande) {
    if (!dossier) return;
#ifdef __linux__
    const std::string base(dossier);
    const int ack = open((base + "/ack").c_str(), O_RDONLY | O_NONBLOCK);
    if (ack < 0) throw std::runtime_error("Ouverture du canal de réponse perf impossible.");
    const int ctl = open((base + "/ctl").c_str(), O_WRONLY | O_NONBLOCK);
    const auto taille = static_cast<ssize_t>(std::strlen(commande));
    const bool envoye = ctl >= 0 && write(ctl, commande, taille) == taille;
    if (ctl >= 0) close(ctl);

    pollfd attente{ack, POLLIN, 0};
    int pret = 0;
    if (envoye) {
        do { pret = poll(&attente, 1, 5000); } while (pret < 0 && errno == EINTR);
    }
    char reponse[16];
    const auto lus = pret > 0 ? read(ack, reponse, sizeof(reponse)) : 0;
    close(ack);
    if (lus < 4 || std::memcmp(reponse, "ack\n", 4) != 0)
        throw std::runtime_error("Commande perf sans acquittement valide.");
#else
    (void)commande;
    throw std::runtime_error("Le pilotage de perf requiert Linux.");
#endif
}
