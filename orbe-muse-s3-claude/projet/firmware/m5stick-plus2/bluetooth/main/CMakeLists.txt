idf_component_register(SRCS "main.c" "voice.c" "player.c"
    INCLUDE_DIRS "."
    PRIV_REQUIRES bt nvs_flash esp_driver_gpio esp_wifi esp_event esp_netif esp_timer
    EMBED_FILES "reply.pcm")
