/* SPDX-License-Identifier: Apache-2.0 OR MIT */
#pragma once

#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

/* The themes were made for plain Qt programs. This takes out what spoils the Editor and returns the rest, which is to be
   released with free(). The two functions answer what only Qt knows: is there such a file, and is this color dark? */
char* FitTheme(const char* theme, bool (*isFile)(const char* path), bool (*isDark)(const char* color));

#ifdef __cplusplus
}
#endif
