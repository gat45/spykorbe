#ifndef ORBE_NGRAM_LOOKUP_H
#define ORBE_NGRAM_LOOKUP_H
#include <stdint.h>
#include <stddef.h>
/* Sorted 8-byte little-endian records: 32-bit exact ngram key, token u16,
 * confidence u8, count u8. No allocation; vocabulary <=1024. */
int orbe_ngram_lookup(const uint8_t *table,size_t count,const uint16_t *history,size_t len,uint16_t *token,uint8_t *confidence);
#endif
