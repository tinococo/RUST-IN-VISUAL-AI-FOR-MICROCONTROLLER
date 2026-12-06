#pragma once
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Escribe en hex el SHA-256 (64 caracteres y '\0') de n bytes. */
void ny_sha256(const void *datos, size_t n, char hex[65]);

#ifdef __cplusplus
}
#endif
