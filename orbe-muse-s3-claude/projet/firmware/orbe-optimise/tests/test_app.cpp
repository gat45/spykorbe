// Test hote de la couche applicative C++ (sans FreeRTOS ni LVGL).
#include <cassert>
#include <cstdio>

#include "../app/orbe_app.hpp"

int main() {
    orbe::App app;
    orbe::Resources res = {{56000, 43000, 194000, 160000, 5000}};

    orbe::Inputs in{};
    in.now_ms = 0;
    in.mode = orbe::Mode::Off;
    const orbe::Snapshot &off = app.tick(in, res);
    assert(app.steps == 0 && off.n == 0);

    in.mode = orbe::Mode::Idle;
    in.raw_level = .5f;
    in.happiness = .3f;
    const orbe::Snapshot &s1 = app.tick(in, res);
    assert(app.steps == 1 && s1.n == 100 && s1.phase == 1);
    // observe_device() : now = {us/100000, ram/524288, psram/2097152} clips.
    assert(app.forecast.prev[0] == orbe::clip(5000.f / 100000.f));
    assert(app.forecast.prev[1] == orbe::clip(56000.f / 524288.f));
    assert(app.forecast.prev[2] == orbe::clip(194000.f / 2097152.f));
    for (int i = 0; i < 11; i++) assert(s1.rates[i] >= 0 && s1.rates[i] <= 1);
    for (int i = 0; i < 4; i++) assert(s1.pred[i] >= 0 && s1.pred[i] <= 1);

    // Pause > 500 ms : gap (phase remise a zero par le pas suivant).
    in.now_ms = 2000;
    in.mode = orbe::Mode::Listening;
    in.in_call = true;
    in.call = orbe::VoiceView::Listening;
    const orbe::Snapshot &s2 = app.tick(in, res);
    assert(app.steps == 2 && s2.phase == 1 && app.forecast.ready == 1);

    // Mode Speaking avec reponse en attente -> traite comme Idle.
    in.now_ms = 2100;
    in.mode = orbe::Mode::Speaking;
    in.in_call = false;
    in.call = orbe::VoiceView::None;
    in.reply_waiting = true;
    const orbe::Snapshot &s3 = app.tick(in, res);
    assert(app.steps == 3 && s3.phase == 2);

    // Toutes les phases du monde sont couvertes par le mapping.
    for (unsigned m = 0; m < (unsigned)orbe::Mode::Count; m++) {
        in.mode = (orbe::Mode)m;
        in.now_ms += 100;
        app.tick(in, res);
        assert(app.world_phase < orbe::WM_PHASES);
    }
    // world_context() : scan prioritaire sur transfert, transfert seulement en Idle.
    in.mode = orbe::Mode::Idle;
    in.in_call = false;
    in.wifi_busy = true;
    in.wifi_scanning = false;
    in.now_ms += 100;
    app.tick(in, res);
    assert(app.world_phase == orbe::WM_TRANSFER);
    in.wifi_scanning = true;
    in.now_ms += 100;
    app.tick(in, res);
    assert(app.world_phase == orbe::WM_SCAN);
    in.wifi_scanning = false;
    in.wifi_busy = false;
    // 128 echantillons de prevision -> rapport et remise a zero (forecast.samples).
    unsigned before_reports = app.forecast_reports;
    for (int i = 0; i < 130; i++) {
        in.now_ms += 100;
        app.tick(in, res);
    }
    assert(app.forecast_reports > before_reports);
    // world_observe() remet aussi ses metriques a zero tous les 128 scores.
    assert(app.world_reports >= 1);
    std::printf("app OK: steps=%llu world_reports=%u forecast_reports=%u next=%u\n",
                (unsigned long long)app.steps, app.world_reports, app.forecast_reports,
                app.prediction.next);
    return 0;
}
