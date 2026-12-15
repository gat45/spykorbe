# Orbe/JARVIX — Port Snapdragon v1
Date : 2026-12-14. Cible : SM8850 Android ARM64, Adreno, Hexagon V81. Archive des 37 originaux : https://github.com/gat45/memellm/commit/719869248725e814241ea05fc2e87d275c663f05 (710933 octets, empreintes Git des 37 fichiers identiques). Aucun changement du dépôt public Orbe, de ses sauvegardes ni de la mémoire navigateur. Archive privée hors rappel automatique.

## Défauts et corrections
CODE_CONFIRMED : OFA annonçait NVDEC si VideoCapture ouvrait, et OFA si torchvision importait. Le calcul réel utilisait Farneback CPU. Le fallback produisait du bruit et l'audio était systématiquement synthétique. Le mouvement vertical était ignoré. TopoSNN changeait de backend après allocation, utilisait un masque inactif pendant step, forçait un biais, retournait une criticité constante, et utilisait des appels agents incompatibles avec leurs signatures. Le port est un noyau séparé, pas le remplacement de toute l'architecture.
REPRODUCED : six sources du port sont archivées exactement dans code.tar.xz (SHA-256 ff7af26a901da8402060a05b80ca1dcb48d6fa6771ba61ecf3b0a5dde51e90d9, Git blob c7b270027ba60c61fe8dfd45fc9c93b9675db674, 9072 octets). CPU NumPy et OpenCL 1.2 via ctypes. Aucune dépendance CUDA/PyTorch. Flux optique LK local, directions x+/x-/y+/y-, audio PCM mono réel, provenance et absence de données explicites. Récurrence sur spikes précédents, Dale, diagonale nulle, réfractaire et masque. Pont 100 neurones : 64 features direction/espace, 32 bandes audio et 4 zéros réservés. Aucun LLM. Le backend OpenCL réel exige un périphérique GPU, compilation et readback; auto revient au CPU en cas d'échec et le mode strict échoue. Buffers alloués/copiés à chaque dispatch, pas de performance mesurée. LK sans pyramide limité aux petits mouvements.
CognitiveSNN archivé intact : hash Python instable entre processus, fusion sémantique et éviction destructrice possibles, consolidation duplique des IDs, cache graphe invalidé après éviction, contradictions lexicales non probantes, test tautologique len>=0. Non corrigé en totalité : demande recentrée sur OFA et TopoSNN.

## Documentation primaire
- https://developer.nvidia.com/optical-flow-sdk : OFA dédié NVIDIA.
- https://docs.qualcomm.com/nav/home/QNN_general_overview.html?product=924033590759186372 : SM8850, modèle SoC 87, V81, aarch64-android.
- https://docs.qualcomm.com/bundle/publicresource/topics/80-63442-10/linux_setup.html : OpenCL pour GPU, disponibilité libOpenCL.
- https://docs.opencv.org/4.12.0/d5/d06/tutorial_building_fastcv.html : Android Snapdragon 8 Gen 1+ et OpenCV >=4.11, WITH_FASTCV=ON.
- https://docs.opencv.org/4.11.0/dc/db8/group__fastcv.html : trackOpticalFlowLK sparse.
- https://docs.opencv.org/4.x/d4/dee/tutorial_optical_flow.html : LK pyramidal.
- https://developer.android.com/media/camera/camerax/analyze : CameraX YUV et contrôle du flux.
- https://developer.android.com/media/optimize/performance/codec : MediaCodec, indicateur déclaré par le fournisseur.
- https://developer.android.com/reference/android/media/AudioRecord : PCM.
- https://developer.android.com/guide/topics/manifest/uses-native-library-element : visibilité des bibliothèques natives fournisseur.
- https://docs.pytorch.org/executorch/stable/backends-qualcomm.html : QNN HTP et GPU.
- https://github.com/termux/termux-packages/blob/master/packages/python-numpy/build.sh : paquet NumPy natif.
FastCV, MediaCodec, CameraX, AudioRecord et QAIRT ne sont pas intégrés dans le code archivé. Ce sont les voies natives suivantes. L'apprentissage en ligne reste à concevoir pour HTP. Orbe navigateur nécessite une adaptation WebGPU distincte.

## Exécution et preuves
Extraire code.tar.xz. Installer NumPy, par exemple pkg install python python-numpy sur Termux (non exécuté ici). python test_port.py. Pour imposer une vraie exécution Adreno : ORBE_REQUIRE_GPU=1 ORBE_REQUIRE_ADRENO=1 python test_port.py. ORBE_OPENCL_LIB est facultatif et désigne uniquement une bibliothèque autorisée et accessible. Pas de contournement de permissions.
REPRODUCED : x86_64, Python 3.13.5, NumPy 2.3.5. 15 tests, 14 réussis, 1 ignoré (CL_PLATFORM_NOT_FOUND_KHR -1001). Clang 17 valide kernels.cl en OpenCL 1.2. Tests : mouvement horizontal/vertical connu, statique, source invalide, rupture, audio, récurrence, réfractaire, masque, Dale, batch, erreur GPU injectée, pipeline 100 neurones. Le test Adreno compare le flux et 50 pas neuronaux si la plateforme est disponible.
OPEN : appareil SM8850, validation Adreno réelle, HTP, FastCV natif, capture Android, intégration Orbe, apprentissage et bus inter-blocs, dépendances IIT/RL/mémoire absentes, correction CognitiveSNN complète. Aucune assertion de débit ou de puissance.
Contrôle structurel local en mode archive : STRUCTURAL_CHECK_PASSED, R6/R7/R8 ouverts au moment du contrôle (appareil, publication du paquet, fonctions historiques non portées). La publication de cette archive clôt seulement la partie sauvegarde si relue. Rappel MemLLM non testé. Verdict : À RÉVISER.
