#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
bool headset_write(const int16_t *src, size_t count, int volume);
void headset_command(char key);
void headset_flush(void);
bool headset_active(void);
