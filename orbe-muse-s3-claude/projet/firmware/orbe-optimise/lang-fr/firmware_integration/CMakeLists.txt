idf_component_register(
    SRCS "lang_model.c"
    INCLUDE_DIRS "."
    REQUIRES muse
)
# Poids Q8 : copier artifacts/c/transformer_q8.h et transformer_vectors.h ici
# avant le build (flash mmap via EMBED_FILES si besoin).