// Couche applicative C++ (equivalent de orb_worker.h, sans dependance FreeRTOS).
// L'adaptateur ESP-IDF (orbe_idf_main.cpp) ne fait que fournir les entrees et
// planifier tick() a 10 Hz dans une tache FreeRTOS.
#pragma once

#include <cstdint>

#include "../engine/orbe_engine.hpp"
#include "../engine/orbe_forecast.hpp"

namespace orbe {

enum class Mode : unsigned {
    Boot = 0,
    Idle,
    Listening,
    Thinking,
    Speaking,
    Error,
    Off,
    Count,
};

enum class VoiceView : unsigned { None = 0, Listening, Working, Speaking };

struct Inputs {
    uint32_t now_ms;
    Mode mode;
    bool in_call;
    VoiceView call;
    float raw_level;
    float happiness;
    bool reply_waiting;
    bool wifi_busy;
    bool wifi_scanning; // muse_wifi_scanning() : prioritaire sur wifi_busy (hors appel)
};

struct Resources {
    uint32_t value[WM_DIMS]; // RAM libre, bloc DMA, PSRAM libre, bloc PSRAM, computation (us)
};

struct Snapshot {
    unsigned n;
    unsigned large;
    unsigned phase;
    unsigned pulse;
    float rates[11];
    float pred[4];
    uint32_t tick;
};

class App {
public:
    Engine engine;
    // Zero-initialise comme les statiques globales de l'original (forecast etait
    // non initialise : comportement indefini selon l'emplacement memoire).
    Forecast forecast{};
    OrbWorld world{};
    WorldPrediction prediction{};
    Snapshot view{};

    unsigned world_phase = 0;
    unsigned world_deferred = 0;
    unsigned world_since_save = 0;
    unsigned world_reports = 0;
    unsigned forecast_reports = 0;
    uint64_t steps = 0;

    // Un pas du worker : lissage du niveau, gap > 500 ms, moteur, snapshot, monde.
    const Snapshot &tick(const Inputs &in, const Resources &res) {
        if (in.mode == Mode::Off) return view;

        if (seen && in.now_ms - last_ms > 500) {
            engine.gap();
            forecast.ready = 0;
            level = 0;
        }
        last_ms = in.now_ms;
        seen = true;
        steps++;

        float raw = in.raw_level;
        if (in.call != VoiceView::None &&
            ((in.mode == Mode::Listening) != (in.call == VoiceView::Listening)))
            raw = 0;
        level += (raw - level) * (raw > level ? .6f : .2f);

        Mode mode = in.mode;
        if (mode == Mode::Speaking && in.reply_waiting) mode = Mode::Idle;

        float u[4] = {
            clip(level),
            clip(in.happiness),
            in.call == VoiceView::Working ? 1.f : 0.f,
            (float)((unsigned)mode + 1) / (float)Mode::Count,
        };
        engine.step(u);
        publish();
        // Meme ordre que orb_worker.h : observe_device() puis world_observe().
        observe_forecast(u, view.rates, res);
        observe_world(in, res);
        return view;
    }

    void publish() {
        const Orb &o = engine.orb;
        const unsigned large = o.large;
        view.n = 100 + 100 * large;
        view.large = large;
        view.phase = o.phase;
        view.pulse = o.pulse;
        std::memcpy(view.rates, o.net[large].rates, sizeof(view.rates));
        std::memcpy(view.pred, o.net[large].pred, sizeof(view.pred));
        view.tick = (uint32_t)steps;
    }

    // Equivalent de world_observe(), avec des ressources fournies par la plateforme.
    void observe_world(const Inputs &in, const Resources &res) {
        unsigned phase;
        if (in.in_call) {
            if (in.mode == Mode::Listening) phase = WM_CALL_LISTEN;
            else if (in.mode == Mode::Thinking) phase = WM_CALL_THINK;
            else if (in.mode == Mode::Speaking) phase = WM_CALL_SPEAK;
            else phase = WM_CALL_OTHER;
        } else if (in.wifi_scanning) {
            phase = WM_SCAN;
        } else if (in.mode == Mode::Idle && in.wifi_busy) {
            phase = WM_TRANSFER;
        } else {
            phase = (unsigned)in.mode; // Boot..Off = 0..6
        }
        WorldSample s = {};
        s.ms = in.now_ms;
        s.phase = phase;
        for (unsigned j = 0; j < 4; j++) s.value[j] = res.value[j];
        s.value[WM_COMPUTE] = res.value[WM_COMPUTE] > 1000000u ? 1000000u : res.value[WM_COMPUTE];
        const unsigned before = world.scored;
        prediction = world_step(&world, &s);
        world_phase = phase;
        world_since_save += world.scored - before;
        // world_observe() : rapport et remise a zero des metriques tous les 128 scores.
        if (world.scored >= 128) {
            world_reports++;
            for (unsigned j = 0; j < WM_DIMS; j++) world.model_abs[j] = world.baseline_abs[j] = 0;
            world.scored = world.hits = world.baseline_hits = world.gaps = 0;
        }
    }

    // Equivalent exact d'observe_device() (muse_pixel.c) :
    //   now = { clip(us / 100000), clip(ram_libre / 524288), clip(psram_libre / 2097152) }
    // puis forecast_step(pose, rates, now). Rapport et reset des compteurs a 128 echantillons.
    void observe_forecast(const float pose[4], const float rates[11], const Resources &res) {
        const unsigned us = res.value[WM_COMPUTE] > 1000000u ? 1000000u : res.value[WM_COMPUTE];
        float now[3] = {
            clip((float)us / 100000.f),
            clip((float)res.value[WM_RAM] / 524288.f),
            clip((float)res.value[WM_PSRAM] / 2097152.f),
        };
        forecast.step(pose, rates, now);
        if (forecast.samples == 128) {
            forecast_reports++;
            for (int j = 0; j < 3; j++) forecast.loss[j] = forecast.hold[j] = 0;
            forecast.samples = 0;
        }
    }

    bool should_save() const {
        return world_defer(world_phase, &prediction) != 0;
    }

private:
    float level = 0;
    uint32_t last_ms = 0;
    bool seen = false;
};

} // namespace orbe
