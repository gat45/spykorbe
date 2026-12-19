// Mock hote de la plateforme HFP (M4.5) : aucun radio, aucun ESP-IDF.
#pragma once

#include <stdint.h>
#include "hfp_ag.h"

extern int64_t host_now_us;
extern unsigned host_slc_connects, host_slc_disconnects, host_sco_connects, host_sco_disconnects;
extern unsigned host_ciev_call, host_cind_calls, host_cops_calls, host_clcc_calls, host_unat_calls;
extern unsigned host_callback_registrations, host_outgoing_ready;
extern unsigned host_vra_calls, host_vra_last, host_nudge_calls;
extern unsigned mock_battery_pct;
extern char mock_last_at[64];
extern int mock_last_cind_battery;
// Derniere tuple CIND complete : call, call_setup, ntk, signal, roaming, battery, held.
extern int mock_last_cind[7];
// Derniere reponse CLCC : index, dir, status, mode, mpty, type ; nombre d'appels CLCC.
extern int mock_last_clcc[6];
// Sequence des reponses CLCC : [appel][champ] (4 appels max enregistres).
extern int mock_clcc_seq[4][6];
extern unsigned mock_clcc_count;
// Logs emis via la plateforme (tampon circulaire simple).
extern unsigned mock_log_count;
extern char mock_logs[16][192];

const hfp_platform_t *mock_platform(void);
void mock_reset_counters(void);
void mock_slc_event(hfp_ag_t *ag, const uint8_t addr[6], hfp_slc_state_t state);
void mock_sco_event(hfp_ag_t *ag, const uint8_t addr[6], hfp_audio_state_t state);
void mock_incoming(const uint8_t *buf, uint32_t bytes);
uint32_t mock_outgoing(uint8_t *buf, uint32_t bytes);
