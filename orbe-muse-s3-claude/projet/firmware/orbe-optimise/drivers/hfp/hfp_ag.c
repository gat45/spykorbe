// Passerelle HFP Audio Gateway - cote ESP32 (pilote C11 portable, M4.5).
// Logique d'etat identique a bluetooth/generated-M4.5-*/plus2_hfp.c ; seul
// l'acces au materiel passe par hfp_platform_t. Voir rea/REA-DRIVERS.md.
#include "hfp_ag.h"

#include <stdarg.h>
#include <stdio.h>
#include <string.h>

// L'API HFP AG d'ESP-IDF n'a pas de contexte pour les callbacks audio :
// un seul agent est actif par appareil (meme contrainte que l'original).
static hfp_ag_t *g_active;

static void hfp_logf(hfp_ag_t *ag, hfp_log_level_t level, const char *fmt, ...) {
    if (!ag || !ag->pf || !ag->pf->log) return;
    char msg[192];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(msg, sizeof msg, fmt, ap);
    va_end(ap);
    ag->pf->log(ag->pf->ctx, level, msg);
}

static unsigned key_ms(const hfp_ag_t *ag) {
    return (unsigned)(ag->pf->now_us(ag->pf->ctx) / 1000);
}

static bool selected_hf(const hfp_ag_t *ag, const uint8_t *addr) {
    return atomic_load(&ag->enabled) && atomic_load(&ag->slc) &&
           atomic_load(&ag->route) == HFP_ROUTE_HFP && !memcmp(addr, ag->peer, sizeof ag->peer);
}

static void incoming(const uint8_t *buf, uint32_t bytes) {
    hfp_ag_t *ag = g_active;
    if (!ag) return;
    unsigned hz = atomic_load(&ag->rate);
    if (!hz || !atomic_load(&ag->requested) || !atomic_load(&ag->enabled) || !buf || bytes % 2) return;
    if (atomic_load(&ag->capture)) {
        hfp_q_push(&ag->rx, buf, bytes / 2, hz == 8000 ? 2 : 1, 100);
        atomic_fetch_add(&ag->packets, 1);
    }
    if (ag->pf->outgoing_data_ready) ag->pf->outgoing_data_ready(ag->pf->ctx);
}

static uint32_t outgoing(uint8_t *buf, uint32_t bytes) {
    hfp_ag_t *ag = g_active;
    if (!ag || !buf || !bytes || bytes % 2) return 0;
    unsigned hz = atomic_load(&ag->rate);
    if (!hz || !atomic_load(&ag->requested) || !atomic_load(&ag->enabled) ||
        atomic_exchange(&ag->flush, false)) {
        atomic_store(&ag->tx.r, atomic_load(&ag->tx.w));
        memset(buf, 0, bytes);
    } else {
        unsigned n = hfp_q_pop(&ag->tx, buf, bytes / 2, hz == 8000 ? 2 : 1);
        // Compte les echantillons reels apres gain et decimation, ne stocke jamais la voix.
        unsigned peak = 0, nonzero = 0, loud = 0;
        for (unsigned i = 0; i < n; i++) {
            int16_t v;
            memcpy(&v, buf + 2 * i, sizeof v);
            unsigned mag = v < 0 ? (unsigned)(-(int)v) : (unsigned)v;
            if (mag > peak) peak = mag;
            nonzero += mag != 0;
            loud += mag > 256;
        }
        if (peak > atomic_load(&ag->tx_peak)) atomic_store(&ag->tx_peak, peak);
        atomic_fetch_add(&ag->tx_nonzero, nonzero);
        atomic_fetch_add(&ag->tx_loud, loud);
        atomic_fetch_add(&ag->played, n);
    }
    return bytes;
}

int hfp_ag_init(hfp_ag_t *ag, const hfp_platform_t *pf) {
    if (!ag || !pf) return -1;
    memset(ag, 0, sizeof *ag);
    ag->pf = pf;
    atomic_init(&ag->enabled, false);
    atomic_init(&ag->slc, false);
    atomic_init(&ag->requested, false);
    atomic_init(&ag->capture, false);
    atomic_init(&ag->flush, false);
    atomic_init(&ag->sco_lost, false);
    atomic_init(&ag->stop_key, false);
    atomic_init(&ag->route, HFP_ROUTE_LOCAL);
    atomic_init(&ag->start_ms, 0);
    atomic_init(&ag->sco_ms, 0);
    atomic_init(&ag->rate, 0);
    atomic_init(&ag->packets, 0);
    atomic_init(&ag->consumed, 0);
    atomic_init(&ag->speech, 0);
    atomic_init(&ag->played, 0);
    atomic_init(&ag->gains, 0);
    atomic_init(&ag->answers, 0);
    atomic_init(&ag->hangups, 0);
    atomic_init(&ag->assistants, 0);
    atomic_init(&ag->dials, 0);
    atomic_init(&ag->tx_nonzero, 0);
    atomic_init(&ag->tx_loud, 0);
    atomic_init(&ag->tx_peak, 0);
    ag->rx.pcm = ag->mic;
    ag->tx.pcm = ag->ear;
    atomic_init(&ag->rx.w, 0);
    atomic_init(&ag->rx.r, 0);
    atomic_init(&ag->rx.lost, 0);
    atomic_init(&ag->rx.shortfall, 0);
    atomic_init(&ag->tx.w, 0);
    atomic_init(&ag->tx.r, 0);
    atomic_init(&ag->tx.lost, 0);
    atomic_init(&ag->tx.shortfall, 0);
    g_active = ag;
    return 0;
}

int hfp_ag_attach_buffers(hfp_ag_t *ag, int16_t *mic, int16_t *ear) {
    if (!ag || !mic || !ear) return -1;
    ag->rx.pcm = mic;
    ag->tx.pcm = ear;
    atomic_store(&ag->rx.w, 0);
    atomic_store(&ag->rx.r, 0);
    atomic_store(&ag->rx.lost, 0);
    atomic_store(&ag->rx.shortfall, 0);
    atomic_store(&ag->tx.w, 0);
    atomic_store(&ag->tx.r, 0);
    atomic_store(&ag->tx.lost, 0);
    atomic_store(&ag->tx.shortfall, 0);
    return 0;
}

void hfp_ag_route_set(hfp_ag_t *ag, unsigned mode) { atomic_store(&ag->route, mode); }

unsigned hfp_ag_route_get(const hfp_ag_t *ag) { return atomic_load(&ag->route); }

void hfp_ag_fill_stats(const hfp_ag_t *ag, hfp_stats_t *out) {
    out->armed = atomic_load(&ag->enabled) ? 1u : 0u;
    out->slc = atomic_load(&ag->slc) ? 1u : 0u;
    out->call = atomic_load(&ag->requested) ? 1u : 0u;
    out->rate = atomic_load(&ag->rate);
    out->packets = atomic_load(&ag->packets);
    out->mic = atomic_load(&ag->consumed);
    out->active = atomic_load(&ag->speech);
    out->tx = atomic_load(&ag->played);
    out->rx_lost = atomic_load(&ag->rx.lost);
    out->tx_lost = atomic_load(&ag->tx.lost);
    out->rx_short = atomic_load(&ag->rx.shortfall);
    out->tx_short = atomic_load(&ag->tx.shortfall);
    out->route = atomic_load(&ag->route);
    out->gains = atomic_load(&ag->gains);
    out->answers = atomic_load(&ag->answers);
    out->hangups = atomic_load(&ag->hangups);
    out->assistants = atomic_load(&ag->assistants);
    out->dials = atomic_load(&ag->dials);
    out->out_nonzero = atomic_load(&ag->tx_nonzero);
    out->out_above256 = atomic_load(&ag->tx_loud);
    out->out_peak = atomic_load(&ag->tx_peak);
}

void hfp_ag_stats_log(hfp_ag_t *ag) {
    hfp_stats_t s;
    hfp_ag_fill_stats(ag, &s);
    hfp_logf(ag, HFP_LOG_INFO, "controls volume=%u answer=%u hangup=%u assistant=%u dial=%u",
             s.gains, s.answers, s.hangups, s.assistants, s.dials);
    hfp_logf(ag, HFP_LOG_INFO, "out_nonzero=%u out_above256=%u out_peak=%u",
             s.out_nonzero, s.out_above256, s.out_peak);
    hfp_logf(ag, HFP_LOG_INFO,
             "armed=%u slc=%u call=%u Hz=%u packets=%u mic=%u active=%u tx=%u lost=%u/%u short=%u/%u",
             s.armed, s.slc, s.call, s.rate, s.packets, s.mic, s.active, s.tx,
             s.rx_lost, s.tx_lost, s.rx_short, s.tx_short);
}

void hfp_ag_select(hfp_ag_t *ag, const uint8_t addr[6]) {
    // Un appel peut survivre a la liaison. Reselectionner seulement sans SLC.
    if (!addr || atomic_load(&ag->enabled) || atomic_load(&ag->slc)) return;
    memcpy(ag->peer, addr, 6);
    atomic_store(&ag->enabled, true);
    int e = ag->pf->slc_connect(ag->pf->ctx, ag->peer);
    if (e != 0) atomic_store(&ag->enabled, false);
    hfp_logf(ag, HFP_LOG_INFO, "control link request status=%d", e);
}

void hfp_ag_cancel(hfp_ag_t *ag) {
    if (!atomic_exchange(&ag->enabled, false)) return;
    atomic_store(&ag->capture, false);
    if (atomic_load(&ag->rate)) ag->pf->audio_disconnect(ag->pf->ctx, ag->peer);
    ag->pf->slc_disconnect(ag->pf->ctx, ag->peer);
    atomic_store(&ag->slc, false);
    atomic_store(&ag->rate, 0);
}

// Passes commandes a la tache voix. Les requetes perimees sont jetees.
bool hfp_ag_take_key(hfp_ag_t *ag, bool in_call) {
    if (in_call) return atomic_exchange(&ag->stop_key, false);
    unsigned t = atomic_exchange(&ag->start_ms, 0);
    return t && key_ms(ag) - t < HFP_KEY_WINDOW_MS && atomic_load(&ag->enabled) && atomic_load(&ag->slc) &&
           !atomic_load(&ag->requested) && atomic_load(&ag->route) == HFP_ROUTE_HFP;
}

// La tache voix possede la selection pendant tout l'appel, echecs compris.
void hfp_ag_call(hfp_ag_t *ag, bool active) {
    atomic_store(&ag->start_ms, 0);
    atomic_store(&ag->stop_key, false);
    atomic_store(&ag->capture, false);
    atomic_store(&ag->flush, true);
    if (active) {
        atomic_store(&ag->rx.r, atomic_load(&ag->rx.w));
        bool req = atomic_load(&ag->route) == HFP_ROUTE_HFP;
        atomic_store(&ag->requested, req);
        const char *input = req ? (atomic_load(&ag->enabled) && atomic_load(&ag->slc) ? "headset"
                                                                                     : "silent-no-headset")
                                : "local";
        hfp_logf(ag, HFP_LOG_INFO, "call input=%s", input);
    } else {
        atomic_store(&ag->sco_ms, 0);
        if (atomic_load(&ag->requested) && atomic_load(&ag->slc) && ag->pf->vra_control)
            ag->pf->vra_control(ag->pf->ctx, ag->peer, HFP_VR_DISABLED);
        atomic_store(&ag->requested, false);
    }
}

bool hfp_ag_busy(const hfp_ag_t *ag) { return atomic_load(&ag->requested); }

void hfp_ag_tick(hfp_ag_t *ag) {
    if (!atomic_load(&ag->requested) && atomic_load(&ag->sco_ms) &&
        key_ms(ag) - atomic_load(&ag->sco_ms) >= HFP_KEY_WINDOW_MS) {
        atomic_store(&ag->sco_ms, 0);
        if (atomic_load(&ag->slc) && ag->pf->vra_control)
            ag->pf->vra_control(ag->pf->ctx, ag->peer, HFP_VR_DISABLED);
        if (atomic_load(&ag->rate) && atomic_load(&ag->slc))
            ag->pf->audio_disconnect(ag->pf->ctx, ag->peer);
    }
    if (!atomic_load(&ag->requested) || !atomic_load(&ag->enabled) || !atomic_load(&ag->slc)) {
        if (ag->pending && !ag->closing) {
            ag->closing = true;
            if (atomic_load(&ag->slc)) {
                ag->pf->ciev_report(ag->pf->ctx, ag->peer, HFP_IND_TYPE_CALL, 0);
                ag->pf->audio_disconnect(ag->pf->ctx, ag->peer);
            }
            hfp_ag_stats_log(ag);
        }
        if (!atomic_load(&ag->rate)) {
            ag->pending = ag->closing = false;
            ag->sco_retries = 0;
            atomic_store(&ag->sco_lost, false);
        }
        return;
    }
    if (!ag->pending) {
        ag->pending = true;
        ag->since = ag->pf->now_us(ag->pf->ctx);
        ag->pf->ciev_report(ag->pf->ctx, ag->peer, HFP_IND_TYPE_CALL, 1);
        // IDF peut deja avoir ouvert le SCO apres BVRA=1, avant la tache voix.
        if (atomic_load(&ag->rate) ||
            (atomic_load(&ag->sco_ms) && key_ms(ag) - atomic_load(&ag->sco_ms) < HFP_KEY_WINDOW_MS))
            return;
        int e = ag->pf->audio_connect(ag->pf->ctx, ag->peer);
        hfp_logf(ag, HFP_LOG_INFO, "SCO request status=%d", e);
    } else if (!atomic_load(&ag->rate) && !ag->closing && atomic_exchange(&ag->sco_lost, false) &&
               ag->sco_retries < HFP_SCO_RETRIES_MAX) {
        ag->sco_retries++;
        ag->since = ag->pf->now_us(ag->pf->ctx);
        int r = ag->pf->audio_connect(ag->pf->ctx, ag->peer);
        hfp_logf(ag, HFP_LOG_WARN, "SCO lost, retry %u/%u status=%d", ag->sco_retries,
                 (unsigned)HFP_SCO_RETRIES_MAX, r);
    } else if (!atomic_load(&ag->rate) && atomic_load(&ag->sco_ms) &&
               key_ms(ag) - atomic_load(&ag->sco_ms) >= HFP_KEY_WINDOW_MS) {
        atomic_store(&ag->sco_ms, 0);
        ag->pf->audio_connect(ag->pf->ctx, ag->peer);
    } else if (!atomic_load(&ag->rate) && !ag->closing &&
               ag->pf->now_us(ag->pf->ctx) - ag->since > HFP_SCO_GUARD_US) {
        hfp_logf(ag, HFP_LOG_WARN, "no SCO audio; microphone muted for this call");
        hfp_ag_cancel(ag);
    }
}

void hfp_ag_slc_state(hfp_ag_t *ag, const uint8_t addr[6], hfp_slc_state_t state) {
    if (!atomic_load(&ag->enabled) || memcmp(addr, ag->peer, 6)) {
        if (state == HFP_SLC_SLC_CONNECTED) ag->pf->slc_disconnect(ag->pf->ctx, addr);
        return;
    }
    atomic_store(&ag->start_ms, 0);
    atomic_store(&ag->sco_ms, 0);
    atomic_store(&ag->slc, state == HFP_SLC_SLC_CONNECTED);
    if (state == HFP_SLC_DISCONNECTED) {
        atomic_store(&ag->capture, false);
        atomic_store(&ag->sco_lost, false);
        atomic_store(&ag->rate, 0);
        atomic_store(&ag->enabled, false);
    }
    hfp_logf(ag, HFP_LOG_INFO, "connection=%d", (int)state);
}

void hfp_ag_audio_state(hfp_ag_t *ag, const uint8_t addr[6], hfp_audio_state_t state) {
    unsigned s = (unsigned)state;
    if (s == HFP_AUDIO_DISCONNECTED) {
        // Appel en cours ayant perdu le SCO mais garde le SLC : la tache voix retente.
        if (atomic_load(&ag->rate) && atomic_load(&ag->requested) &&
            atomic_load(&ag->slc) && atomic_load(&ag->enabled))
            atomic_store(&ag->sco_lost, true);
        atomic_store(&ag->rate, 0);
        atomic_store(&ag->capture, false);
    }
    if (s == HFP_AUDIO_CONNECTED || s == HFP_AUDIO_CONNECTED_MSBC) {
        unsigned sc = atomic_load(&ag->sco_ms);
        bool unclaimed = !atomic_load(&ag->requested) &&
                         (!sc || key_ms(ag) - sc >= HFP_KEY_WINDOW_MS);
        if (unclaimed || !atomic_load(&ag->slc) || !atomic_load(&ag->enabled) ||
            memcmp(addr, ag->peer, 6) ||
            ag->pf->register_data_callback(ag->pf->ctx, incoming, outgoing) != 0) {
            ag->pf->audio_disconnect(ag->pf->ctx, addr);
            return;
        }
        atomic_store(&ag->rate, s == HFP_AUDIO_CONNECTED_MSBC ? 16000u : 8000u);
    }
    hfp_logf(ag, HFP_LOG_INFO, "audio=%u Hz=%u", s, atomic_load(&ag->rate));
}

void hfp_ag_volume_control(hfp_ag_t *ag, int type, int volume) {
    atomic_fetch_add(&ag->gains, 1);
    hfp_logf(ag, HFP_LOG_INFO, "control gain=%s level=%d", type == 0 ? "speaker" : "mic", volume);
}

void hfp_ag_ata_response(hfp_ag_t *ag) {
    atomic_fetch_add(&ag->answers, 1);
    hfp_logf(ag, HFP_LOG_INFO, "control answer");
}

void hfp_ag_chup_response(hfp_ag_t *ag, const uint8_t addr[6]) {
    atomic_fetch_add(&ag->hangups, 1);
    if (selected_hf(ag, addr) && atomic_load(&ag->requested)) atomic_store(&ag->stop_key, true);
    hfp_logf(ag, HFP_LOG_INFO, "control hangup");
}

void hfp_ag_bvra_response(hfp_ag_t *ag, const uint8_t addr[6], int value) {
    atomic_fetch_add(&ag->assistants, 1);
    if (selected_hf(ag, addr)) {
        if (atomic_load(&ag->requested)) {
            atomic_store(&ag->stop_key, true);
        } else if (value == HFP_VR_ENABLED) {
            unsigned now = key_ms(ag);
            atomic_store(&ag->sco_ms, now);
            atomic_store(&ag->start_ms, now);
            if (ag->pf->nudge) ag->pf->nudge(ag->pf->ctx);
        } else {
            atomic_store(&ag->start_ms, 0);
        }
    }
    hfp_logf(ag, HFP_LOG_INFO, "control assistant=%d", value);
}

void hfp_ag_dial_event(hfp_ag_t *ag) {
    atomic_fetch_add(&ag->dials, 1);
    hfp_logf(ag, HFP_LOG_INFO, "control dial ignored");
}

void hfp_ag_cind_request(hfp_ag_t *ag, const uint8_t addr[6]) {
    int battery = ag->pf->battery_pct ? (int)ag->pf->battery_pct(ag->pf->ctx) : 0;
    // Meme tuple que l'original M4.5 : (requested, 0, 1, 0, 0, batterie, 0).
    int batt = battery > 0 ? (battery > 100 ? 5 : battery / 20) : 0;
    ag->pf->cind_response(ag->pf->ctx, addr, atomic_load(&ag->requested) ? 1 : 0, 0, 1, 0, 0, batt, 0);
}

void hfp_ag_ind_update(hfp_ag_t *ag, const uint8_t addr[6]) {
    ag->pf->ciev_report(ag->pf->ctx, addr, HFP_IND_TYPE_CALL, atomic_load(&ag->requested) ? 1 : 0);
}

void hfp_ag_cops_request(hfp_ag_t *ag, const uint8_t addr[6]) {
    ag->pf->cops_response(ag->pf->ctx, addr, "Muse");
}

void hfp_ag_clcc_request(hfp_ag_t *ag, const uint8_t addr[6]) {
    if (atomic_load(&ag->requested)) {
        ag->pf->clcc_response(ag->pf->ctx, addr, 1, HFP_CALL_DIR_OUTGOING, HFP_CALL_STATUS_ACTIVE,
                              HFP_CALL_MODE_VOICE, HFP_CALL_MPTY_SINGLE, "", HFP_CALL_ADDR_TYPE_UNKNOWN);
    }
    ag->pf->clcc_response(ag->pf->ctx, addr, 0, 0, 0, 0, 0, "", HFP_CALL_ADDR_TYPE_UNKNOWN);
}

void hfp_ag_unat_request(hfp_ag_t *ag, const uint8_t addr[6]) {
    // L'original repond "ERROR" par defaut (unat = NULL).
    ag->pf->unknown_at(ag->pf->ctx, addr, NULL);
}

bool hfp_ag_read(hfp_ag_t *ag, int16_t *samples, size_t frames) {
    if (!atomic_load(&ag->requested)) return false;
    // Le codec local reste disponible ; ne jamais melanger les sources.
    if (!atomic_load(&ag->enabled) || !atomic_load(&ag->rate)) {
        memset(samples, 0, frames * 2);
        if (ag->pf->delay_ms)
            ag->pf->delay_ms(ag->pf->ctx, (unsigned)(frames * 1000 / 16000) + 1);
        return true;
    }
    atomic_store(&ag->capture, true);
    int64_t end = ag->pf->now_us(ag->pf->ctx) + 25000;
    while (HFP_SAMPLES - hfp_q_space(&ag->rx) < frames && atomic_load(&ag->rate) &&
           ag->pf->now_us(ag->pf->ctx) < end)
        ag->pf->delay_ms(ag->pf->ctx, 1);
    unsigned n = hfp_q_pop(&ag->rx, samples, (unsigned)frames, 1);
    if (!atomic_load(&ag->rate) || !atomic_load(&ag->enabled)) {
        memset(samples, 0, frames * 2);
        return true;
    }
    atomic_fetch_add(&ag->consumed, n);
    for (unsigned i = 0; i < n; i++)
        if (samples[i] > 256 || samples[i] < -256) {
            atomic_fetch_add(&ag->speech, 1);
            break;
        }
    return true;
}

bool hfp_ag_write(hfp_ag_t *ag, const int16_t *samples, size_t frames, int volume) {
    if (!atomic_load(&ag->requested)) return false;
    if (!atomic_load(&ag->enabled) || !atomic_load(&ag->rate) || volume <= 0) {
        atomic_store(&ag->flush, true);
        return true;
    }
    hfp_q_push(&ag->tx, samples, (unsigned)frames, 1, (volume > 100 ? 100 : volume) / 4);
    return true;
}

void hfp_ag_flush(hfp_ag_t *ag) { atomic_store(&ag->flush, true); }
