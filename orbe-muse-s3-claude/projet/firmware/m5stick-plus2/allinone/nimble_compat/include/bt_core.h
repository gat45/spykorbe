// One owner for the ESP32 controller and Bluedroid, shared by Muse's BLE
// (through nimble_compat) and the headset (A2DP/HFP).
//
// The first user decides the controller mode for this boot:
//  - BLE first (phone setup): dual mode. The headset may start beside it.
//  - Classic first (normal use): the BLE controller memory is released before
//    init, so the headset keeps the RAM it has without BLE. BLE then needs a
//    restart (bt_core_acquire returns ESP_ERR_INVALID_STATE).
// When the last user leaves, Bluedroid and the controller stop. After BLE
// setup, Muse calls esp_bt_mem_release(ESP_BT_MODE_BLE): the memory is
// released for the rest of the boot, and the headset starts classic only.
#pragma once
#include <stdbool.h>
#include "esp_err.h"
#include "esp_bt.h"

typedef enum { BT_CORE_BLE = 1, BT_CORE_CLASSIC = 2 } bt_core_user_t;

esp_err_t bt_core_acquire(bt_core_user_t who);
void bt_core_release(bt_core_user_t who);
bool bt_core_ble_available(void);   // false once BLE memory is gone this boot
unsigned bt_core_users(void);
// Muse's esp_bt_mem_release(ESP_BT_MODE_BLE) goes through bt_core so it
// never pulls memory from under a running headset.
esp_err_t bt_core_mem_release(esp_bt_mode_t mode);
#ifndef BT_CORE_NO_REDIRECT
#define esp_bt_mem_release(mode) bt_core_mem_release(mode)
#endif
