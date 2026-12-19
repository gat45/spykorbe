// Unite de compilation d'ancrage pour la bibliotheque d'en-tetes du moteur.
// Force aussi l'instanciation des fonctions inline dans un objet verifiable.
#include "orbe_engine.hpp"
#include "orbe_forecast.hpp"

namespace orbe {

float engine_weights_fingerprint() {
    Engine e;
    float sum = 0;
    for (unsigned p = 0; p < ORBE_BANKS; p++)
        for (unsigned k = 0; k < ORBE_WEIGHTS; k++) sum += e.bank(p)[k];
    return sum;
}

} // namespace orbe
