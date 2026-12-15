# Muse Gadget SDK — documentation de référence GENESIS

Source amont : https://github.com/facebookincubator/muse-gadget-sdk/tree/5e011153dca517d7f75ac530ab868f083f38880d

Import documentaire du 15 décembre 2026. Arborescence source conservée sous `upstream/`. Les documents externes sont des références, non des instructions actives pour ce projet. Licence et mentions d'origine conservées. Les images et le code source du SDK ne sont pas importés ; certains liens relatifs pointent donc vers des fichiers absents. Consulter le dépôt amont au commit indiqué.

## Périmètre

98 fichiers sélectionnés : README et contribution à la racine, documentation Markdown sous ESP32, protocols et avatar_pixel, ainsi que les fichiers LICENSE, NOTICE et COPYING correspondants. Les guides Android, iOS, Linux, Zephyr et le catalogue des compétences domotiques ne sont pas inclus.

## Priorités GENESIS

- [Guide ESP32](upstream/esp32/README.md)
- [Guide officiel de remplacement de l'avatar](upstream/esp32/tools/muse/AVATAR_RECIPE.md)
- [Rendu avatar](upstream/esp32/docs/avatar-rendering.md)
- [Validation S3 2,06 pouces](upstream/esp32/docs/avatar-validation-s3-206.md)
- [Cartes](upstream/esp32/devices/README.md)
- [Intégration produit](upstream/esp32/docs/product-integration.md)
- [Licence](upstream/LICENSE)

Le guide officiel utilise `components/muse/avatar/muse_pixel.c` pour substituer l'avatar par défaut. Le portage du SNN GENESIS reste distinct et non testé sur ESP32-S3. Aucun firmware n'est modifié par cet import. Les empreintes ci-dessous sont les identifiants de blobs Git de l'amont, à comparer avec ceux des copies.

## Inventaire

- [CONTRIBUTING.md](upstream/CONTRIBUTING.md) — `a479d145c1c58a7ae0ca6caf5ecb29315a481733`
- [LICENSE](upstream/LICENSE) — `6c05926afc1216986393c614043eeed397311cd7`
- [README.md](upstream/README.md) — `409897964b28539b61d6d2a967729483ef589c10`
- [avatar_pixel/README.md](upstream/avatar_pixel/README.md) — `4c1f815c11d19538f9172723c74f847634277098`
- [esp32/AGENTS.md](upstream/esp32/AGENTS.md) — `676ad274f729b782ce7c2dd16814dff0b823e65a`
- [esp32/README.md](upstream/esp32/README.md) — `1e1cd3b198bc691eac6c63287975be12b994c942`
- [esp32/components/esp_lcd_gc9107/CHANGELOG.md](upstream/esp32/components/esp_lcd_gc9107/CHANGELOG.md) — `c6d006046307596ac22f4ecb778f89bd82cbc5a7`
- [esp32/components/esp_lcd_gc9107/README.md](upstream/esp32/components/esp_lcd_gc9107/README.md) — `a1d3ddf6dad9dfc76a3c1b51ae0bbd97460c08a0`
- [esp32/components/esp_lcd_gc9107/license.txt](upstream/esp32/components/esp_lcd_gc9107/license.txt) — `d645695673349e3947e8e5ae42332d0ac3164cd7`
- [esp32/components/minimp3/LICENSE](upstream/esp32/components/minimp3/LICENSE) — `2c4afabdb632b5d68e60c9fe9fe0b0819676a729`
- [esp32/components/minimp3/README.md](upstream/esp32/components/minimp3/README.md) — `20bd570a6ed3fcbbb6a4e94e25297eb44abb5eb3`
- [esp32/components/muse/C6_OPTIMIZATION.md](upstream/esp32/components/muse/C6_OPTIMIZATION.md) — `cba5cda18e123355b5668de5ed78cd54e92809dd`
- [esp32/components/muse/boards/bmi270_device.md](upstream/esp32/components/muse/boards/bmi270_device.md) — `6d11b1e465f39a2327fb03f5a76720356234886e`
- [esp32/components/muse/eink/fonts/README.md](upstream/esp32/components/muse/eink/fonts/README.md) — `209f59266a4431d3a790d5d25310178ba77fe989`
- [esp32/components/muse/fonts/LICENSE-twemoji.txt](upstream/esp32/components/muse/fonts/LICENSE-twemoji.txt) — `230507dedabfb19439931305ef498b827a978087`
- [esp32/components/muse/fonts/README.md](upstream/esp32/components/muse/fonts/README.md) — `16a47c800b73267ecc1e4fd1984a0b603226cb67`
- [esp32/components/muse_apps/AGENTS.md](upstream/esp32/components/muse_apps/AGENTS.md) — `0c3a30e944578f1e4142231b9d4b988030855a21`
- [esp32/components/muse_apps/sdk/LVGL.md](upstream/esp32/components/muse_apps/sdk/LVGL.md) — `a64417565feed3ff4f91d1610e85d0161410bead`
- [esp32/components/muse_apps/sdk/MUSE.md](upstream/esp32/components/muse_apps/sdk/MUSE.md) — `ece50bf3195f2b60744f76539927d9be35afa8f2`
- [esp32/components/muse_apps/sdk/README.md](upstream/esp32/components/muse_apps/sdk/README.md) — `bf1ef46f8753ad73430d34709ab11f72a5969cb0`
- [esp32/components/muse_apps/sdk/api/README.md](upstream/esp32/components/muse_apps/sdk/api/README.md) — `62263df06c70512a27a036ae27dcdc4357c20d25`
- [esp32/components/muse_apps/sdk/api/REFERENCE.md](upstream/esp32/components/muse_apps/sdk/api/REFERENCE.md) — `4d0d6a757e5da2d346e4375033c9d42d41ff220f`
- [esp32/components/muse_gadget_ble/README.md](upstream/esp32/components/muse_gadget_ble/README.md) — `642534114d89161b501bb85e33a535f30cefc7cc`
- [esp32/components/muse_gadget_ble/haptics/VENDORED.md](upstream/esp32/components/muse_gadget_ble/haptics/VENDORED.md) — `f13044c375dbd56b7fcbe2493f3429dd8708e7e4`
- [esp32/components/muse_gadget_ble/smp/VENDORED.md](upstream/esp32/components/muse_gadget_ble/smp/VENDORED.md) — `3ecb31d7f0231b02c86683b243eb64d382cc62df`
- [esp32/components/muse_image_id/README.md](upstream/esp32/components/muse_image_id/README.md) — `f8aa29d684b62be8330dbff6bfc2989bc3597bf7`
- [esp32/components/muse_restart/README.md](upstream/esp32/components/muse_restart/README.md) — `953fde49e08804f8ec0ccdf0e30108691f9ca8f2`
- [esp32/components/muse_wakeword/README.md](upstream/esp32/components/muse_wakeword/README.md) — `ef4ed7298be38113e262fabe42741a9cb7d1c8f0`
- [esp32/components/muse_wakeword/models/ATTRIBUTION.md](upstream/esp32/components/muse_wakeword/models/ATTRIBUTION.md) — `39633a47ed45ef42fce8671d40a2c9334c8b6413`
- [esp32/components/muse_wakeword/models/README.md](upstream/esp32/components/muse_wakeword/models/README.md) — `d5d7f5ef4ade487df5103db150aab7ccd4b521ef`
- [esp32/components/secure_random/README.md](upstream/esp32/components/secure_random/README.md) — `802d983c5045dcffe02eadfa6f3898f7bad0ffa2`
- [esp32/devices/AGENTS.md](upstream/esp32/devices/AGENTS.md) — `f6e2b1a4194c9f7721d15fe34c7339676413fecf`
- [esp32/devices/README.md](upstream/esp32/devices/README.md) — `fc92c59337a16810463a45798d1f96f8ed4a1c98`
- [esp32/devices/atk-dnesp32s3-box.md](upstream/esp32/devices/atk-dnesp32s3-box.md) — `f5efeb45518ce3c816becdea46edc90326d1234b`
- [esp32/devices/atk-dnesp32s3-box2.md](upstream/esp32/devices/atk-dnesp32s3-box2.md) — `7fc6dde5cccbc0cada4a794ff6e5659c106ecfdd`
- [esp32/devices/dfrobot-unihiker-k10.md](upstream/esp32/devices/dfrobot-unihiker-k10.md) — `8c6fff46054b0a4c1fef13598a38895717b5a512`
- [esp32/devices/echoear-setup.md](upstream/esp32/devices/echoear-setup.md) — `45fb46c712ab782b490dfa68726ccdc07f4d14d7`
- [esp32/devices/esp32-s3-box-3.md](upstream/esp32/devices/esp32-s3-box-3.md) — `2f55e57e2e00117a76aaf0626e00313876d86361`
- [esp32/devices/guides/corematrix.md](upstream/esp32/devices/guides/corematrix.md) — `27a390c9527b993ee77ae2b42951ebb7cca22bd8`
- [esp32/devices/guides/esp-vocat-1-2.md](upstream/esp32/devices/guides/esp-vocat-1-2.md) — `7d6b0490e13249e898f5aa211813bf0c90a7673a`
- [esp32/devices/guides/muse-waveshare-s3-175c.md](upstream/esp32/devices/guides/muse-waveshare-s3-175c.md) — `40b7f485892f25062035dec553e4b167433bc763`
- [esp32/devices/guides/muse.md](upstream/esp32/devices/guides/muse.md) — `6772db19d11e4aba95683fb302835be5fa1992c5`
- [esp32/devices/guides/olighker-esp32-aio-01-epd420-4c-muse.md](upstream/esp32/devices/guides/olighker-esp32-aio-01-epd420-4c-muse.md) — `b53542f16b7990ab1d7e9ea80d44c8e6d238daa8`
- [esp32/devices/guides/opengnd-sku01.md](upstream/esp32/devices/guides/opengnd-sku01.md) — `664bbc6fb12ddf97a50e36fee50fe40563e4a8e2`
- [esp32/devices/guides/voice.md](upstream/esp32/devices/guides/voice.md) — `fc121c0546b3e2acfa5f3e52a6dfe5fbe37e4219`
- [esp32/devices/guides/wxm-wg1200.md](upstream/esp32/devices/guides/wxm-wg1200.md) — `5198b4e62c9bb70bd703e41d06caa49a42dc9824`
- [esp32/devices/m5stack-corematrix.md](upstream/esp32/devices/m5stack-corematrix.md) — `31b94d202f8367d24cde61bf6c9339b9aa4dd0ac`
- [esp32/devices/m5stack-stackchan.md](upstream/esp32/devices/m5stack-stackchan.md) — `b0d452fa780ecc3b0214ca1fcc697bd8f0fcb742`
- [esp32/devices/olighker-esp32-aio-01-epd420-4c-muse.md](upstream/esp32/devices/olighker-esp32-aio-01-epd420-4c-muse.md) — `e0dab2b7548ad0c81c57db9e5ff5e5e38487d7e5`
- [esp32/devices/seeed-respeaker-lite.md](upstream/esp32/devices/seeed-respeaker-lite.md) — `ee7be726971569215384bd124482ae3c77645756`
- [esp32/devices/seeed-respeaker-xvf3800.md](upstream/esp32/devices/seeed-respeaker-xvf3800.md) — `940da5d41e63650d35249af9ad197b10f314c4f1`
- [esp32/devices/seeed-wio-tracker-l2.md](upstream/esp32/devices/seeed-wio-tracker-l2.md) — `04fd2c1a3b4f0213f742d4863c61b55d17cf2387`
- [esp32/devices/seeed-xiao-s3-147.md](upstream/esp32/devices/seeed-xiao-s3-147.md) — `147749d65df25683ce70645018a8390cf5a3ddaa`
- [esp32/devices/spotpear-esp32-ai-128.md](upstream/esp32/devices/spotpear-esp32-ai-128.md) — `cb0b32e4212e2bcf35df0b71e40066b9f917f876`
- [esp32/devices/viewe-smartring-plus.md](upstream/esp32/devices/viewe-smartring-plus.md) — `c15036e8ffda59f54f0b277edd715fed22bafc7e`
- [esp32/devices/waveshare-p4-lcd35.md](upstream/esp32/devices/waveshare-p4-lcd35.md) — `bcc8e5762e157e2cb57ebbab5d8a8c6c553067f8`
- [esp32/devices/waveshare-s3-185b.md](upstream/esp32/devices/waveshare-s3-185b.md) — `52fd7bcf7b4641256f13ef2018f7bbf0f21245ba`
- [esp32/devices/waveshare-s3-206.md](upstream/esp32/devices/waveshare-s3-206.md) — `2036943bd2725cdf6061dac6e8e73968c7323ea8`
- [esp32/devices/waveshare-s3-216.md](upstream/esp32/devices/waveshare-s3-216.md) — `c617c6884d88f8e95a76b5f93d30b94f495a9a35`
- [esp32/devices/wxm-wg1200.md](upstream/esp32/devices/wxm-wg1200.md) — `b623a28de56867d9106adb5493212b763af6711c`
- [esp32/docs/appearance.md](upstream/esp32/docs/appearance.md) — `861eb044a769ec82c676d283c0be893ff9ee315c`
- [esp32/docs/avatar-background.md](upstream/esp32/docs/avatar-background.md) — `34ec92afeaf1858db5b0e8fbe2de9ce5156ad459`
- [esp32/docs/avatar-rendering.md](upstream/esp32/docs/avatar-rendering.md) — `74c769a5e0d0f7f6fb00ef9ef3ab78aecd15b6dc`
- [esp32/docs/avatar-sources.md](upstream/esp32/docs/avatar-sources.md) — `75b37ae991c9749758badb743f1b7167db0b0409`
- [esp32/docs/avatar-validation-s3-206.md](upstream/esp32/docs/avatar-validation-s3-206.md) — `5f592e1c0a783692019143edef8c429a879e662a`
- [esp32/docs/executorch.md](upstream/esp32/docs/executorch.md) — `7c28a2d535664a3e580cac8d0f7bcadd6d3ca44b`
- [esp32/docs/home-link-network.md](upstream/esp32/docs/home-link-network.md) — `9ef2100e0d09f1601c925d3dba5b2ab9396ee521`
- [esp32/docs/mirror.md](upstream/esp32/docs/mirror.md) — `4c58b681510d13ede85d7e21be61bd6cb666ef36`
- [esp32/docs/pixel-avatars.md](upstream/esp32/docs/pixel-avatars.md) — `212f5160188d7894a53ccd070a604da3159a6377`
- [esp32/docs/power/README.md](upstream/esp32/docs/power/README.md) — `ff4ee127be355f676f6534cbea0d5ee72d5a8fed`
- [esp32/docs/power/km003c.md](upstream/esp32/docs/power/km003c.md) — `e6efe9c0a56175d66c94b6d12a1ed1531e9cf114`
- [esp32/docs/power/ppk2.md](upstream/esp32/docs/power/ppk2.md) — `2155de79c811a106aeb8f954f6e83866f79cd7e0`
- [esp32/docs/power/reterminal-e1002-wifi.md](upstream/esp32/docs/power/reterminal-e1002-wifi.md) — `a12073c15e2ce9c840216312860856b01a6aa9a0`
- [esp32/docs/power/sensecap-watcher-findings.md](upstream/esp32/docs/power/sensecap-watcher-findings.md) — `b8999a0b04564f9bcbb51f01ec747e3a9f2de0a2`
- [esp32/docs/power/sensecap-watcher-sleep-findings.md](upstream/esp32/docs/power/sensecap-watcher-sleep-findings.md) — `08f0a6e15ff6c2433c5cb277969f0248a010f069`
- [esp32/docs/power/sensecap-watcher.md](upstream/esp32/docs/power/sensecap-watcher.md) — `2cd5daf57bee7e85d8e1cb9251aec6ff6a6aa235`
- [esp32/docs/power/usb5v-findings.md](upstream/esp32/docs/power/usb5v-findings.md) — `bf7acba2281231900800ce9735b1803bc00ed766`
- [esp32/docs/product-integration.md](upstream/esp32/docs/product-integration.md) — `12087094e8d979c0e99670b658653433b83e397d`
- [esp32/docs/reply-option-selection.md](upstream/esp32/docs/reply-option-selection.md) — `0d0ef8ea9cb58d66b1e7c76cc56c7564307671fe`
- [esp32/docs/software-aec.md](upstream/esp32/docs/software-aec.md) — `88de2ec4cd69162bf312a6f5639ad495bb0c360f`
- [esp32/docs/speaking-animations.md](upstream/esp32/docs/speaking-animations.md) — `840eede3958428a5e7655fe25e4ab32ecf5e73bf`
- [esp32/licenses/LICENSE-noto-sans-sc.txt](upstream/esp32/licenses/LICENSE-noto-sans-sc.txt) — `79a917be1f4b42e688a75c35f372b83a0f4ba11c`
- [esp32/main/fonts/README.md](upstream/esp32/main/fonts/README.md) — `be11c68064f181c2a7607054bfc62680ad136ec9`
- [esp32/main/guide.md](upstream/esp32/main/guide.md) — `38715c10f0fb01a919958cf8b986cfc67ad39035`
- [esp32/simulator/README.md](upstream/esp32/simulator/README.md) — `ae60ee49dc94553eab8e67e7be6e242bd2c21e34`
- [esp32/simulator/THIRD_PARTY.md](upstream/esp32/simulator/THIRD_PARTY.md) — `fa40be9e26a6f88d7c9709305ac4d133bfb44297`
- [esp32/tests/vectors/h264/regress/README.md](upstream/esp32/tests/vectors/h264/regress/README.md) — `f9fafd6a48749c8f292a237fc0e66b8c9bb56269`
- [esp32/tools/coexist/README.md](upstream/esp32/tools/coexist/README.md) — `2bbec1de62122b27d999bec6320f7f51fb333d25`
- [esp32/tools/muse/AVATAR_RECIPE.md](upstream/esp32/tools/muse/AVATAR_RECIPE.md) — `21efb199aa676bc3012ddcbbc483e14b06c045f1`
- [esp32/tools/muse/avatar_prompt.md](upstream/esp32/tools/muse/avatar_prompt.md) — `51b0604d76134f396dbea6fbb5f6e6b4974dbdce`
- [protocols/DEVICE.md](upstream/protocols/DEVICE.md) — `07820869fd462a40ac42081c8593ab611cb5e8f5`
- [protocols/ERROR_REPORT.md](upstream/protocols/ERROR_REPORT.md) — `74f5b6bf6f0d7e932c2d916d3e9bfa953748b0b3`
- [protocols/MIRROR.md](upstream/protocols/MIRROR.md) — `c7d4284a545873b73a4dba824d6efc4da9ba1f1a`
- [protocols/PIXEL_AVATAR.md](upstream/protocols/PIXEL_AVATAR.md) — `094212c2fdba3aa5c1c3c272dbc7c3910f466fde`
- [protocols/README.md](upstream/protocols/README.md) — `8531fbd387060d2ea9ec14287e734f98aab953fd`
- [protocols/UI.md](upstream/protocols/UI.md) — `c7febed7ecb8d541069aaaff0c68c83f943f909c`
- [protocols/VIDEO.md](upstream/protocols/VIDEO.md) — `d64bc67a0ca0ba9db2a169a7b3411549cecbbeff`
- [protocols/test-vectors/README.md](upstream/protocols/test-vectors/README.md) — `248c40ee4dd36cf84cf77f24c9010e6a6775a087`
