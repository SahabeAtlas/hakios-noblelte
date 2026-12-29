/* SPDX-License-Identifier: GPL-2.0-only */
#pragma once
#include <stdint.h>

/* S-Boot scanout buffer (uniLoader board-noblelte.c). */
#define NOBLE_FB_BASE   0xe2a00000UL
#define NOBLE_FB_WIDTH  1440U
#define NOBLE_FB_HEIGHT 2560U

/* Let CPU writes reach the panel (Exynos 7420 DECON_F HW trigger), returns old value. */
uint32_t noble_fb_enable(void);
void noble_fb_text(unsigned row, const char *s);
void noble_fb_hex(unsigned row, const char *label, uint64_t value);
