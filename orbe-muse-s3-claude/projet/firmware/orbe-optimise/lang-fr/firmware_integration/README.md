# Integration firmware du LLM (Transformer C, Q8)

Ce dossier est un **squelette d'integration** pour le firmware ESP32-S3 (Muse SDK).
Il ne modifie aucun depot d'origine ; a copier dans `firmware/esp32s3/components/lang_model/`.

## Fichiers
- `CMakeLists.txt` : declare le composant ESP-IDF, depend de `muse`.
- `lang_model.h` : API publique (init, generate, reset).
- `lang_model.c` : charge les poids Q8 depuis la flash (mmap), infere avec cache KV,
  genere de facon autoregressive. Reutilise `transformer_q8.h` + `transformer_vectors.h`.
- `weights/` : copier ici `artifacts/c/transformer_q8.h` et `transformer_vectors.h`.

## API
```c
esp_err_t lang_model_init(void);          // mmap poids, init cache KV
int lang_model_generate(const char* prompt, char* out, size_t out_sz, int max_new);
void lang_model_reset(void);              // vide le cache KV
```

## Contraintes respectees
- Aucune allocation dans les callbacks audio.
- Poids en flash (mmap), pas en RAM (sauf cache KV ~ 6 x 64 x 96 x 4 = 147 Ko).
- Inference declenchee uniquement si world model indique repos + blocs suffisants.
- Sortie courte (max_new <= 32) pour eviter les debordements.

## Integration avec le world model
```c
if (world_defer(world_phase, &prediction) == 0) {
    // repos + blocs suffisants -> inference LLM
    lang_model_generate(prompt, out, sizeof(out), 24);
}
```

## Limites
- Tokenizer BPE non porte en C (a implementer ou pre-tokeniser cote PC).
- Pas de build ESP-IDF ni flash realises ici.
- Latence a mesurer sur cible (objectif < 200 ms/token).