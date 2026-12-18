# Sauvegarde du firmware d'origine

L'image complète (16 Mo, firmware Waveshare d'origine) n'est **pas** publiée dans ce dépôt.
CLAUDE.md interdit d'y importer des données étrangères au projet, et ce binaire du
fabricant en est une. Son empreinte est dans SHA256SUMS.

Copies locales (privées) :
- H:\memllm\backups\ESP32S3-16MB-COM6-20261218-164427\full-16MB.bin
- D:\memllm-sauvegardes\20261218\prive\ESP32S3-AMOLED18-COM6\full-16MB.bin

Vérification sur la puce avant le flash : `esptool verify-flash 0x0 full-16MB.bin` a répondu conforme.
