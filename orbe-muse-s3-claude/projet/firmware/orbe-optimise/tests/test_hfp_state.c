// Rejeu hote de la machine d'etat HFP Audio Gateway (pilote hfp_ag.c).
// Memes cinq scenarios que bluetooth/test_hfp_state.c, plus le chemin audio
// (entrant/sortant, CVSD/mSBC, volume) et les requetes AT.
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>

#include "mock_hfp_platform.h"

static hfp_ag_t ag;
static const uint8_t shokz[6] = {0x20, 0x74, 0xcf, 0x11, 0x22, 0x33};
static int failures;

#define CHECK(cond, what)                                                       \
    do {                                                                        \
        if (!(cond)) {                                                          \
            printf("  FAIL %s (line %d)\n", what, __LINE__);                    \
            failures++;                                                         \
            ok = 0;                                                             \
        }                                                                       \
    } while (0)

static unsigned rate_of(const hfp_ag_t *a) { return atomic_load(&a->rate); }

static void reset(void) {
    hfp_ag_route_set(&ag, HFP_ROUTE_LOCAL);
    hfp_ag_call(&ag, false);
    for (int i = 0; i < 3; i++) hfp_ag_tick(&ag);
    hfp_ag_cancel(&ag);
    mock_slc_event(&ag, shokz, HFP_SLC_DISCONNECTED);
    mock_sco_event(&ag, shokz, HFP_AUDIO_DISCONNECTED);
    hfp_ag_tick(&ag);
    mock_reset_counters();
    host_now_us += 60000000;
}

static void live_call(unsigned audio_state) {
    hfp_ag_route_set(&ag, HFP_ROUTE_HFP);
    hfp_ag_select(&ag, shokz);
    mock_slc_event(&ag, shokz, HFP_SLC_SLC_CONNECTED);
    hfp_ag_call(&ag, true);
    hfp_ag_tick(&ag);
    mock_sco_event(&ag, shokz, (hfp_audio_state_t)audio_state);
}

static void scenario_happy(void) {
    int ok = 1;
    reset();
    live_call(HFP_AUDIO_CONNECTED_MSBC);
    CHECK(hfp_ag_busy(&ag), "call active");
    CHECK(rate_of(&ag) == 16000, "mSBC 16 kHz");
    CHECK(host_sco_connects == 1, "one SCO request");
    int16_t pcm[160];
    CHECK(hfp_ag_read(&ag, pcm, 160), "read routed to headset");
    hfp_ag_call(&ag, false);
    hfp_ag_tick(&ag);
    CHECK(!hfp_ag_read(&ag, pcm, 160), "local mic after hang-up");
    CHECK(host_sco_disconnects >= 1, "SCO closed at hang-up");
    printf("%s happy path: SLC, SCO mSBC, hang-up\n", ok ? "PASS" : "FAIL");
}

static void scenario_sco_drop(void) {
    int ok = 1;
    reset();
    live_call(HFP_AUDIO_CONNECTED_MSBC);
    host_now_us += 10000000;
    mock_sco_event(&ag, shokz, HFP_AUDIO_DISCONNECTED);
    hfp_ag_tick(&ag);
    CHECK(atomic_load(&ag.enabled) && atomic_load(&ag.slc), "SLC kept after SCO loss");
    CHECK(host_sco_connects == 2, "SCO retried once");
    mock_sco_event(&ag, shokz, HFP_AUDIO_CONNECTED_MSBC);
    CHECK(rate_of(&ag) == 16000, "audio back in the same call");
    printf("%s SCO loss mid-call is retried instead of tearing down the SLC\n", ok ? "PASS" : "FAIL");
}

static void scenario_sco_exhausted(void) {
    int ok = 1;
    reset();
    live_call(HFP_AUDIO_CONNECTED_MSBC);
    for (int i = 0; i < 4; i++) {
        host_now_us += 1000000;
        mock_sco_event(&ag, shokz, HFP_AUDIO_DISCONNECTED);
        hfp_ag_tick(&ag);
        if (i < 3) mock_sco_event(&ag, shokz, HFP_AUDIO_CONNECTED_MSBC);
    }
    unsigned requests = host_sco_connects;
    host_now_us += 9000000;
    hfp_ag_tick(&ag);
    CHECK(requests <= 4, "at most 1 + 3 SCO requests");
    CHECK(!atomic_load(&ag.enabled), "gives up after the guard");
    printf("%s SCO retries bounded to 3, then the 8 s guard (requests=%u)\n", ok ? "PASS" : "FAIL", requests);
}

static void scenario_slc_resume(void) {
    int ok = 1;
    reset();
    live_call(HFP_AUDIO_CONNECTED_MSBC);
    mock_sco_event(&ag, shokz, HFP_AUDIO_DISCONNECTED);
    mock_slc_event(&ag, shokz, HFP_SLC_DISCONNECTED);
    hfp_ag_tick(&ag);
    CHECK(hfp_ag_busy(&ag), "call still owned by the voice task");
    int16_t pcm[160] = {1};
    CHECK(hfp_ag_read(&ag, pcm, 160) && pcm[0] == 0, "silence, never the local mic");
    unsigned before = host_slc_connects;
    hfp_ag_select(&ag, shokz);
    CHECK(host_slc_connects == before + 1, "reselect accepted during the call");
    mock_slc_event(&ag, shokz, HFP_SLC_SLC_CONNECTED);
    hfp_ag_tick(&ag);
    mock_sco_event(&ag, shokz, HFP_AUDIO_CONNECTED_MSBC);
    CHECK(rate_of(&ag) == 16000, "headset audio resumed in the same call");
    printf("%s SLC loss during a call, reselect and resume (issue #2)\n", ok ? "PASS" : "FAIL");
}

static void scenario_guards(void) {
    int ok = 1;
    reset();
    hfp_ag_route_set(&ag, HFP_ROUTE_HFP);
    hfp_ag_select(&ag, shokz);
    mock_slc_event(&ag, shokz, HFP_SLC_SLC_CONNECTED);
    mock_sco_event(&ag, shokz, HFP_AUDIO_CONNECTED_MSBC);
    CHECK(rate_of(&ag) == 0 && host_sco_disconnects == 1, "SCO refused without a call");
    uint8_t foreign[6] = {0x99, 0x74, 0xcf, 0x11, 0x22, 0x33};
    mock_slc_event(&ag, foreign, HFP_SLC_SLC_CONNECTED);
    CHECK(host_slc_disconnects == 1, "foreign SLC dropped");
    hfp_ag_select(&ag, shokz);
    CHECK(host_slc_connects == 1, "no duplicate select while linked");
    printf("%s guards: no SCO outside a call, foreign peer refused, no double select\n", ok ? "PASS" : "FAIL");
}

static void scenario_audio_path(void) {
    int ok = 1;
    reset();
    live_call(HFP_AUDIO_CONNECTED_MSBC);
    int16_t in[160], pcm[160];
    uint8_t raw[320], out[320];
    for (int i = 0; i < 160; i++) in[i] = (int16_t)(1000 + i * 37);
    memcpy(raw, in, sizeof raw);

    // Lecture : le premier read arme la capture puis expire (aucune donnee).
    CHECK(hfp_ag_read(&ag, pcm, 160), "read armed");
    mock_incoming(raw, sizeof raw);
    CHECK(atomic_load(&ag.packets) == 1, "packet counted");
    CHECK(hfp_ag_read(&ag, pcm, 160), "read after incoming");
    CHECK(!memcmp(pcm, in, sizeof pcm), "incoming PCM preserved at 16 kHz");
    CHECK(atomic_load(&ag.consumed) == 160, "mic samples consumed");
    CHECK(atomic_load(&ag.speech) == 1, "speech detected");

    // Le flush pose par call(true) est consomme au premier outgoing (silence),
    // comme dans l'original ; l'ecriture suivante est ensuite emise.
    CHECK(mock_outgoing(out, sizeof out) == sizeof out, "flush outgoing length");
    int silent = 1;
    for (unsigned i = 0; i < sizeof out; i++) silent &= out[i] == 0;
    CHECK(silent, "first outgoing after call(true) is flush silence");

    CHECK(hfp_ag_write(&ag, in, 160, 100), "write accepted");
    CHECK(mock_outgoing(out, sizeof out) == sizeof out, "data outgoing length");
    int scaled_ok = 1;
    for (int i = 0; i < 160; i++) {
        int16_t got;
        memcpy(&got, out + 2 * i, 2);
        if (got != (int16_t)((int32_t)in[i] * 25 / 100)) scaled_ok = 0;
    }
    CHECK(scaled_ok, "volume/4 gain applied in tx queue");
    CHECK(atomic_load(&ag.played) == 160, "played counter");

    // Volume nul : drapeau flush, sortie silencee.
    CHECK(hfp_ag_write(&ag, in, 160, 0), "write muted still routed");
    CHECK(mock_outgoing(out, sizeof out) == sizeof out, "muted outgoing");
    int zeroed = 1;
    for (unsigned i = 0; i < sizeof out; i++) zeroed &= out[i] == 0;
    CHECK(zeroed, "volume 0 flushes to silence");

    // CVSD 8 kHz.
    reset();
    live_call(HFP_AUDIO_CONNECTED);
    CHECK(rate_of(&ag) == 8000, "CVSD 8 kHz");
    printf("%s audio path: rx/tx PCM, gain volume/4, mute, CVSD rate\n", ok ? "PASS" : "FAIL");
}

static void scenario_at_requests(void) {
    int ok = 1;
    reset();
    hfp_ag_select(&ag, shokz);
    mock_slc_event(&ag, shokz, HFP_SLC_SLC_CONNECTED);
    hfp_ag_cind_request(&ag, shokz);
    CHECK(host_cind_calls == 1 && mock_last_cind_battery == 4, "CIND battery 80% -> 4");
    // Tuple complet M4.5 hors appel : (0, 0, 1, 0, 0, 4, 0).
    CHECK(mock_last_cind[0] == 0 && mock_last_cind[1] == 0 && mock_last_cind[2] == 1 &&
              mock_last_cind[3] == 0 && mock_last_cind[4] == 0 && mock_last_cind[5] == 4 &&
              mock_last_cind[6] == 0,
          "CIND tuple hors appel");
    hfp_ag_cops_request(&ag, shokz);
    hfp_ag_route_set(&ag, HFP_ROUTE_HFP);
    hfp_ag_call(&ag, true);
    hfp_ag_clcc_request(&ag, shokz);
    CHECK(host_cops_calls == 1 && host_clcc_calls == 2, "COPS/CLCC answered");
    // Appel actif : index 1 (outgoing/active/voice/single/0x81) puis index 0 terminateur.
    CHECK(mock_clcc_count == 2, "CLCC two responses in call");
    CHECK(mock_clcc_seq[0][0] == 1 && mock_clcc_seq[0][1] == HFP_CALL_DIR_OUTGOING &&
              mock_clcc_seq[0][2] == HFP_CALL_STATUS_ACTIVE &&
              mock_clcc_seq[0][3] == HFP_CALL_MODE_VOICE &&
              mock_clcc_seq[0][4] == HFP_CALL_MPTY_SINGLE &&
              mock_clcc_seq[0][5] == HFP_CALL_ADDR_TYPE_UNKNOWN,
          "CLCC active entry = index 1 tuple complete");
    CHECK(mock_clcc_seq[1][0] == 0, "CLCC terminator index 0 last");
    hfp_ag_unat_request(&ag, shokz);
    CHECK(host_unat_calls == 1 && !strcmp(mock_last_at, "(null)"), "UNAT passes NULL like M4.5");
    hfp_ag_ind_update(&ag, shokz);
    CHECK(host_ciev_call == 1, "IND update reports call=1");
    hfp_ag_cind_request(&ag, shokz);
    CHECK(mock_last_cind[0] == 1, "CIND call=1 during call");
    printf("%s AT requests: CIND tuple, COPS, CLCC active, UNAT NULL, IND\n", ok ? "PASS" : "FAIL");
}

static void scenario_m45_route(void) {
    int ok = 1;
    reset();
    hfp_ag_select(&ag, shokz);
    mock_slc_event(&ag, shokz, HFP_SLC_SLC_CONNECTED);
    // Route locale par defaut : call(true) ne demande pas le casque.
    hfp_ag_call(&ag, true);
    hfp_ag_tick(&ag);
    CHECK(!hfp_ag_busy(&ag), "route LOCAL leaves requested=false");
    CHECK(host_sco_connects == 0 && host_ciev_call == 0, "no SCO/CIEV in LOCAL route");
    hfp_ag_call(&ag, false);
    for (int i = 0; i < 3; i++) hfp_ag_tick(&ag);
    // Route HFP : le casque est selectionne.
    hfp_ag_route_set(&ag, HFP_ROUTE_HFP);
    CHECK(hfp_ag_route_get(&ag) == HFP_ROUTE_HFP, "route get/set");
    hfp_ag_call(&ag, true);
    CHECK(hfp_ag_busy(&ag), "route HFP requests headset");
    hfp_ag_tick(&ag);
    CHECK(host_sco_connects == 1 && host_ciev_call == 1, "SCO requested in HFP route");
    printf("%s M4.5 route: LOCAL ignored, HFP requested\n", ok ? "PASS" : "FAIL");
}

static void scenario_m45_keys(void) {
    int ok = 1;
    reset();
    hfp_ag_route_set(&ag, HFP_ROUTE_HFP);
    hfp_ag_select(&ag, shokz);
    mock_slc_event(&ag, shokz, HFP_SLC_SLC_CONNECTED);
    int16_t pcm[160];
    // Hors appel, BVRA=1 : fenetre 1500 ms + nudge vers l'UI.
    hfp_ag_bvra_response(&ag, shokz, HFP_VR_ENABLED);
    CHECK(host_nudge_calls == 1, "BVRA enabled nudges UI");
    CHECK(hfp_ag_take_key(&ag, false), "key accepted within 1500 ms");
    CHECK(!hfp_ag_take_key(&ag, false), "key consumed once");
    // Fenetre expiree : la touche est ignoree.
    host_now_us += 2000000;
    hfp_ag_bvra_response(&ag, shokz, HFP_VR_ENABLED);
    host_now_us += 1600000;
    CHECK(!hfp_ag_take_key(&ag, false), "stale key dropped");
    // Sans appel, apres 1500 ms le tick coupe le VR (aucun audio connecte).
    unsigned vra_before = host_vra_calls;
    hfp_ag_tick(&ag);
    CHECK(host_vra_calls == vra_before + 1 && host_vra_last == HFP_VR_DISABLED,
          "tick disables VR after 1500 ms");
    // Pendant l'appel : BVRA/CHUP posent stop_key, consomme par take_key(true).
    hfp_ag_bvra_response(&ag, shokz, HFP_VR_ENABLED);
    hfp_ag_call(&ag, true);
    hfp_ag_tick(&ag);
    mock_sco_event(&ag, shokz, HFP_AUDIO_CONNECTED_MSBC);
    hfp_ag_chup_response(&ag, shokz);
    CHECK(hfp_ag_take_key(&ag, true), "CHUP stop key in call");
    CHECK(!hfp_ag_take_key(&ag, true), "stop key consumed once");
    // Fin d'appel avec SLC : VR desactive.
    vra_before = host_vra_calls;
    hfp_ag_call(&ag, false);
    CHECK(host_vra_calls == vra_before + 1 && host_vra_last == HFP_VR_DISABLED,
          "call(false) disables VR");
    hfp_ag_tick(&ag);
    CHECK(host_sco_disconnects >= 1, "SCO closed");
    (void)pcm;
    printf("%s M4.5 keys: BVRA window + nudge, expiry tick, CHUP stop, VR off\n", ok ? "PASS" : "FAIL");
}

static void scenario_m45_quiet(void) {
    int ok = 1;
    reset();
    hfp_stats_t base;
    hfp_ag_fill_stats(&ag, &base);
    unsigned base_logs = mock_log_count;
    live_call(HFP_AUDIO_CONNECTED_MSBC);
    int16_t in[160], pcm[160];
    uint8_t raw[320], out[320];
    for (int i = 0; i < 160; i++) in[i] = (int16_t)(i < 10 ? 100 : 10000);
    memcpy(raw, in, sizeof raw);
    CHECK(hfp_ag_read(&ag, pcm, 160), "read armed");
    mock_incoming(raw, sizeof raw);
    CHECK(hfp_ag_read(&ag, pcm, 160), "read after incoming");
    CHECK(mock_outgoing(out, sizeof out) == sizeof out, "flush outgoing");
    CHECK(hfp_ag_write(&ag, in, 160, 100), "write");
    CHECK(mock_outgoing(out, sizeof out) == sizeof out, "data outgoing");
    hfp_stats_t s;
    hfp_ag_fill_stats(&ag, &s);
    // Apres gain volume/4 = 25 : 10 echantillons a 25 (<=256, non nuls) + 150 a 2500 (>256).
    // Les compteurs sont cumulatifs depuis l'init (comme l'original) : on compare au delta ;
    // out_peak est un maximum, 2500 depasse le pic des scenarios precedents.
    CHECK(s.out_nonzero - base.out_nonzero == 160, "out_nonzero counts real samples");
    CHECK(s.out_above256 - base.out_above256 == 150, "out_above256 counts loud samples");
    CHECK(s.out_peak == 2500, "out_peak");
    hfp_ag_stats_log(&ag);
    CHECK(mock_log_count - base_logs >= 3, "stats logs 3 lines (controls, out_*, armed)");
    printf("%s M4.5 quiet: tx_nonzero/tx_loud/tx_peak counters and 3 stats lines\n",
           ok ? "PASS" : "FAIL");
}

int main(void) {
    if (hfp_ag_init(&ag, mock_platform()) != 0) {
        printf("hfp_ag_init failed\n");
        return 1;
    }
    scenario_happy();
    scenario_sco_drop();
    scenario_sco_exhausted();
    scenario_slc_resume();
    scenario_guards();
    scenario_audio_path();
    scenario_at_requests();
    scenario_m45_route();
    scenario_m45_keys();
    scenario_m45_quiet();
    hfp_stats_t s;
    hfp_ag_fill_stats(&ag, &s);
    printf("stats: armed=%u slc=%u call=%u Hz=%u tx=%u\n", s.armed, s.slc, s.call, s.rate, s.tx);
    printf("%d failure(s)\n", failures);
    return failures ? 1 : 0;
}
