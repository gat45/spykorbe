// microSD on the Waveshare S3 1.8 (SDMMC 1 line, CLK 2, CMD 1, D0 3; EXIO7 high first, as
// Waveshare's 14_LVGL_SD_Test). Mounted with the BSP; never formatted (BSP_SD_FORMAT_ON_MOUNT_FAIL n).
// - Bench (ORB_SD_BENCH=1 only, off by default): 1 MB write+read on the card (file deleted after), 1 MB read from the
//   unused ota_1 partition through the flash API and through mmap. Flash is never written.
// - The hwj lines of hw_probe.h are appended to /sdcard/hwj/<boot>.log, 8 KB at a time.
// - The Orbe's learned state (SNN readout + world model) lives in /sdcard/orbe/state.bin (gov.h),
//   restored after the mount and saved every 2 min: no NVS write, so no flash stall and no wear on
//   the partition that holds the token and the pairing. NVS stays the fallback without a card.
#pragma once
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>
#include "bsp/esp-bsp.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_partition.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"

#define SD_TAG "orbsd"
#define SD_LOGBUF 8192
#ifndef ORB_SD_BENCH
#define ORB_SD_BENCH 0   /* measured 18/12 (SD-CARTE.md); at boot it took internal RAM down to 4 KB */
#endif
static volatile int sd_ok;
static char *sd_buf;
static size_t sd_len;
static FILE *sd_log;
static SemaphoreHandle_t sd_mu;
static void sd_state_restore(void);   /* gov.h */
static void sd_state_save(void);

#if ORB_SD_BENCH
static double sd_mbps(size_t n, int64_t us) { return us > 0 ? n / (double)us : 0; }   /* bytes/us = MB/s */

static void sd_bench(void) {
    const size_t N = 1 << 20, B = 32 * 1024;
    uint8_t *buf = heap_caps_malloc(B, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    if (!buf) buf = heap_caps_malloc(B, MALLOC_CAP_SPIRAM);
    if (!buf) { ESP_LOGW(SD_TAG, "bench: no buffer"); return; }
    for (size_t i = 0; i < B; i++) buf[i] = (uint8_t)esp_random();
    const char *path = BSP_SD_MOUNT_POINT "/orbbench.bin";
    FILE *f = fopen(path, "wb");
    if (f) {
        int64_t t = esp_timer_get_time();
        size_t done = 0;
        while (done < N && fwrite(buf, 1, B, f) == B) done += B;
        fflush(f); fsync(fileno(f)); fclose(f);
        int64_t w = esp_timer_get_time() - t;
        f = fopen(path, "rb");
        t = esp_timer_get_time();
        size_t got = 0;
        if (f) { size_t r; while ((r = fread(buf, 1, B, f)) > 0) got += r; fclose(f); }
        int64_t rd = esp_timer_get_time() - t;
        unlink(path);
        ESP_LOGI(SD_TAG, "bench sd fatfs 1line write=%.3f MB/s read=%.3f MB/s (%u/%u B, 32 KB blocks)",
                 sd_mbps(done, w), sd_mbps(got, rd), (unsigned)done, (unsigned)got);
    } else ESP_LOGW(SD_TAG, "bench: can't create the test file");
    const esp_partition_t *p = esp_partition_find_first(ESP_PARTITION_TYPE_APP, ESP_PARTITION_SUBTYPE_APP_OTA_1, NULL);
    if (p && p->size >= N) {
        int64_t t = esp_timer_get_time();
        for (size_t o = 0; o < N; o += B) esp_partition_read(p, o, buf, B);
        int64_t api = esp_timer_get_time() - t;
        const void *map; esp_partition_mmap_handle_t h;
        if (esp_partition_mmap(p, 0, N, ESP_PARTITION_MMAP_DATA, &map, &h) == ESP_OK) {
            volatile uint32_t sum = 0;
            t = esp_timer_get_time();
            for (size_t o = 0; o < N; o += 4) sum += *(const volatile uint32_t *)((const uint8_t *)map + o);
            int64_t mm = esp_timer_get_time() - t;
            esp_partition_munmap(h);
            ESP_LOGI(SD_TAG, "bench flash read api=%.3f MB/s mmap=%.3f MB/s (ota_1, 1 MB, no write)",
                     sd_mbps(N, api), sd_mbps(N, mm));
        }
    }
    heap_caps_free(buf);
}

#endif

static void sd_task(void *arg) {
    (void)arg;
    vTaskDelay(pdMS_TO_TICKS(8000));   /* after Muse's boot */
    esp_io_expander_handle_t x = bsp_io_expander_init();
    if (x) {
        esp_io_expander_set_dir(x, IO_EXPANDER_PIN_NUM_7, IO_EXPANDER_OUTPUT);
        esp_io_expander_set_level(x, IO_EXPANDER_PIN_NUM_7, 1);
    }
    esp_err_t e = bsp_sdcard_mount();
    if (e != ESP_OK) { ESP_LOGW(SD_TAG, "mount failed: %s (card absent or not FAT; nothing formatted)", esp_err_to_name(e)); vTaskDeleteWithCaps(NULL); }
    ESP_LOGI(SD_TAG, "mounted: %llu MB, %d kHz, 1 line",
             (unsigned long long)bsp_sdcard->csd.capacity * bsp_sdcard->csd.sector_size / (1024 * 1024),
             bsp_sdcard->real_freq_khz);
#if ORB_SD_BENCH
    sd_bench();
#endif
    mkdir(BSP_SD_MOUNT_POINT "/hwj", 0775);
    char name[48];
    unsigned boot = 0;   /* boot counter on the card: ordered names, the oldest go first */
    FILE *cf = fopen(BSP_SD_MOUNT_POINT "/hwj/boot.txt", "r");
    if (cf) { if (fscanf(cf, "%u", &boot) != 1) boot = 0; fclose(cf); }
    boot++;
    if ((cf = fopen(BSP_SD_MOUNT_POINT "/hwj/boot.txt", "w"))) { fprintf(cf, "%u\n", boot); fclose(cf); }
    if (boot > 500) { snprintf(name, sizeof(name), BSP_SD_MOUNT_POINT "/hwj/%06u.log", boot - 500); unlink(name); }
    snprintf(name, sizeof(name), BSP_SD_MOUNT_POINT "/hwj/%06u.log", boot);
    sd_buf = heap_caps_malloc(SD_LOGBUF, MALLOC_CAP_SPIRAM);
    sd_mu = xSemaphoreCreateMutex();
    sd_log = sd_buf && sd_mu ? fopen(name, "w") : NULL;
    if (sd_log) { ESP_LOGI(SD_TAG, "hwj log on the card: %s", name + sizeof(BSP_SD_MOUNT_POINT)); sd_ok = 1; }
    mkdir(BSP_SD_MOUNT_POINT "/orbe", 0775);
    sd_state_restore();
    for (;;) {   /* flush what hw_probe.h buffered, every 5 s */
        vTaskDelay(pdMS_TO_TICKS(5000));
        if (sd_ok && sd_len) {
            char *tmp = heap_caps_malloc(SD_LOGBUF, MALLOC_CAP_SPIRAM);
            if (!tmp) continue;
            xSemaphoreTake(sd_mu, portMAX_DELAY);
            size_t n = sd_len; memcpy(tmp, sd_buf, n); sd_len = 0;
            xSemaphoreGive(sd_mu);
            if (fwrite(tmp, 1, n, sd_log) != n) { ESP_LOGW(SD_TAG, "write failed, log stopped"); sd_ok = 0; }
            fflush(sd_log); fsync(fileno(sd_log));
            heap_caps_free(tmp);
        }
        sd_state_save();
    }
}

static inline void sd_append(const char *line, size_t n) {
    if (!sd_ok || xSemaphoreTake(sd_mu, 0) != pdTRUE) return;   /* never blocks the Orbe */
    if (sd_len + n <= SD_LOGBUF) { memcpy(sd_buf + sd_len, line, n); sd_len += n; }   /* full: dropped */
    xSemaphoreGive(sd_mu);
}
