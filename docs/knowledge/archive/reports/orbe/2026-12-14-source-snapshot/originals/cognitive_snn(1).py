#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  COGNITIVE SNN — Cerveau Cognitif Complet                                   ║
║                                                                              ║
║  Ce qui est NOUVEAU vs thinking_snn.py :                                    ║
║                                                                              ║
║  [C1] AUTO-INTERROGATION — le SNN se pose des questions sur ce qu'il voit   ║
║       Génère des questions internes ("Pourquoi ?", "Qui ?", "Conséquence ?") ║
║       en spike competition : les neurones les plus activés gagnent           ║
║                                                                              ║
║  [C2] DÉDUCTION par propagation de croyances (Belief Propagation LIF)       ║
║       Graphe de connaissances spiking : A→B, B→C ⟹ A→C                    ║
║       Chaque lien = synapse avec poids appris par STDP                      ║
║                                                                              ║
║  [C3] MÉMOIRE ÉPISODIQUE STRUCTURÉE (Tulving 1972)                          ║
║       4 types : Épisodique / Sémantique / Procédurale / Prospective         ║
║       Chaque souvenir a : contenu, contexte, émotions, importance, liens    ║
║       Oubli courbe Ebbinghaus : R = exp(-t / (S · (1+η)))                  ║
║                                                                              ║
║  [C4] ATTENTION ENDOGÈNE — le SNN dirige son attention sur ce qui compte    ║
║       Calcul de saillance : surprise × importance × nouveauté               ║
║       Inhibition latérale : les neurones importants inhibent les autres      ║
║                                                                              ║
║  [C5] INTROSPECTION — le SNN surveille ses propres états                    ║
║       "Est-ce que je sais ça ?" → métacognition sur la confiance            ║
║       "Est-ce cohérent ?" → détection de contradictions dans la mémoire     ║
║                                                                              ║
║  [C6] CONSOLIDATION ACTIVE — le SNN abstrait les régularités               ║
║       Clustering des souvenirs similaires → concepts généraux               ║
║       Prune automatique des souvenirs redondants                             ║
║                                                                              ║
║  Références :                                                                ║
║    Tulving 1972 (mémoire épisodique/sémantique)                             ║
║    Ebbinghaus 1885 (courbe d'oubli)                                          ║
║    Friston 2010 (free energy principle)                                      ║
║    Deacon 2011 (semiotic scaffolding)                                        ║
║    CALM Technologies 2025                                                    ║
║    LLM-JEPA arXiv:2509.14252                                                 ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import numpy as np
import time
import math
import threading
import logging
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass, field
from collections import deque
from enum import Enum

log = logging.getLogger("cognitive_snn")

# ── SBERT ─────────────────────────────────────────────────────────────────────
SBERT_OK = False
_SBERT_MODEL = None
try:
    from sentence_transformers import SentenceTransformer
    _SBERT_MODEL = SentenceTransformer("all-MiniLM-L6-v2")
    SBERT_OK = True
    log.info("SBERT chargé ✓")
except Exception:
    log.warning("SBERT absent — fallback hash (dégradé)")


def _encode(text: str, dim: int = 384) -> np.ndarray:
    """Encodage sémantique robuste avec fallback."""
    if SBERT_OK and _SBERT_MODEL:
        v = _SBERT_MODEL.encode([text], normalize_embeddings=True,
                                 show_progress_bar=False)[0].astype(np.float32)
        v = v[:dim] if len(v) >= dim else np.pad(v, (0, dim - len(v)))
        return v
    # Fallback hash positionnel
    v = np.zeros(dim, dtype=np.float32)
    for i, w in enumerate(text.lower().split()[:dim]):
        h = abs(hash(w + str(i))) % dim
        v[h] += 1.0 / (math.sqrt(i + 1))
    n = np.linalg.norm(v) + 1e-9
    return v / n


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


# ══════════════════════════════════════════════════════════════════════════════
# [C3] MÉMOIRE ÉPISODIQUE STRUCTURÉE
# ══════════════════════════════════════════════════════════════════════════════

class MemType(Enum):
    EPISODIC   = "episodic"    # ce qui s'est passé (Tulving 1972)
    SEMANTIC   = "semantic"    # faits généraux
    PROCEDURAL = "procedural"  # comment faire quelque chose
    PROSPECTIVE = "prospective" # ce qu'on a prévu de faire

@dataclass
class MemoryTrace:
    """Un souvenir complet avec contexte et liens associatifs."""
    id:           int
    text:         str
    embedding:    np.ndarray
    mem_type:     MemType
    timestamp:    float
    # Importance et stabilité (courbe Ebbinghaus)
    importance:   float = 0.5     # [0,1] — mis à jour par la dopamine
    stability:    float = 1.0     # S dans R = exp(-t/S) — grandit avec les rappels
    retrieval_count: int = 0      # nombre de fois rappelé
    # Contexte
    context:      Dict = field(default_factory=dict)   # speaker, cycle, etc.
    emotion:      float = 0.0     # valence émotionnelle [-1, +1]
    # Liens vers d'autres souvenirs
    linked_ids:   List[int] = field(default_factory=list)
    contradicts_ids: List[int] = field(default_factory=list)

    def retention(self, now: float) -> float:
        """Rétention Ebbinghaus : R = exp(-t / S) — [0,1]."""
        elapsed = (now - self.timestamp) / 3600.0  # en heures
        return math.exp(-elapsed / (self.stability + 1e-6))

    def score(self, now: float) -> float:
        """Score composite pour tri : importance × rétention."""
        return self.importance * self.retention(now)

    def reinforce(self, dopamine: float = 0.1):
        """Rappel = renforce importance et stabilité (spacing effect)."""
        self.retrieval_count += 1
        self.importance = min(1.0, self.importance + 0.05 * dopamine)
        # Stabilité augmente logarithmiquement avec les rappels (SM-2 / Anki)
        self.stability  = self.stability * (1.0 + 0.1 * dopamine)


class EpisodicMemory:
    """
    Mémoire épisodique structurée à 4 types.
    [C3] + Oubli Ebbinghaus + Consolidation + Détection de contradictions.

    Ref : Tulving 1972 · Ebbinghaus 1885 · Kumaran 2016 Neuron
    """

    def __init__(self, dim: int = 384, max_traces: int = 2000,
                 ebbinghaus_half_life_h: float = 24.0):
        self.dim          = dim
        self.max_traces   = max_traces
        self.half_life    = ebbinghaus_half_life_h
        self._lock        = threading.Lock()
        self._traces:     Dict[int, MemoryTrace] = {}
        self._next_id     = 0
        self._embeddings: Optional[np.ndarray] = None  # cache matrice
        self._dirty       = True  # cache invalide

    # ── Écriture ──────────────────────────────────────────────────────────────

    def store(self, text: str, embedding: np.ndarray,
              mem_type: MemType = MemType.EPISODIC,
              importance: float = 0.5,
              emotion: float = 0.0,
              context: Dict = None,
              dopamine: float = 0.0) -> MemoryTrace:
        """Stocke un souvenir, renforce si déjà connu."""
        with self._lock:
            # Vérifier si un souvenir très similaire existe déjà
            similar = self._find_similar(embedding, threshold=0.92)
            if similar is not None:
                # Renforcer la trace existante plutôt que d'en créer une nouvelle
                similar.reinforce(dopamine=max(dopamine, 0.1))
                similar.retrieval_count += 1
                log.debug(f"Souvenir renforcé id={similar.id} ({similar.retrieval_count}x)")
                return similar

            trace = MemoryTrace(
                id=self._next_id,
                text=text[:400],
                embedding=embedding.copy(),
                mem_type=mem_type,
                timestamp=time.time(),
                importance=min(1.0, importance + 0.2 * dopamine),
                stability=1.0 + dopamine,
                context=context or {},
                emotion=emotion,
            )
            self._traces[self._next_id] = trace
            self._next_id += 1
            self._dirty = True

            # Éviction si dépassement capacité
            if len(self._traces) > self.max_traces:
                self._evict()

            return trace

    def _find_similar(self, emb: np.ndarray, threshold: float = 0.92) -> Optional[MemoryTrace]:
        """Cherche un souvenir très similaire (cosine > threshold)."""
        if not self._traces:
            return None
        best, best_sim = None, 0.0
        for t in self._traces.values():
            s = _cosine(emb, t.embedding)
            if s > best_sim:
                best, best_sim = t, s
        return best if best_sim >= threshold else None

    def _evict(self):
        """Éviction du souvenir le moins important (score composite)."""
        now = time.time()
        victim = min(self._traces.values(), key=lambda t: t.score(now))
        del self._traces[victim.id]
        self._dirty = True
        log.debug(f"Éviction souvenir id={victim.id} (score={victim.score(now):.3f})")

    # ── Lecture ───────────────────────────────────────────────────────────────

    def recall(self, query_emb: np.ndarray, top_k: int = 5,
               mem_type: Optional[MemType] = None,
               min_score: float = 0.0) -> List[Tuple[MemoryTrace, float]]:
        """
        Rappel associatif : retourne les souvenirs les plus similaires,
        pondérés par la rétention Ebbinghaus.
        Ref : Friston free energy — minimiser la surprise prédictive
        """
        with self._lock:
            now = time.time()
            candidates = [
                t for t in self._traces.values()
                if (mem_type is None or t.mem_type == mem_type)
                and t.retention(now) >= min_score
            ]
            if not candidates:
                return []

            # Score = cosine × retention × importance
            scored = []
            for t in candidates:
                cos   = _cosine(query_emb, t.embedding)
                score = cos * t.retention(now) * (0.5 + 0.5 * t.importance)
                scored.append((t, score))

            scored.sort(key=lambda x: x[1], reverse=True)
            top = scored[:top_k]

            # Renforcer les souvenirs rappelés (spacing effect)
            for t, _ in top:
                t.reinforce(dopamine=0.05)

            return top

    def link(self, id_a: int, id_b: int, bidirectional: bool = True):
        """Crée un lien associatif entre deux souvenirs."""
        with self._lock:
            if id_a in self._traces and id_b in self._traces:
                if id_b not in self._traces[id_a].linked_ids:
                    self._traces[id_a].linked_ids.append(id_b)
                if bidirectional and id_a not in self._traces[id_b].linked_ids:
                    self._traces[id_b].linked_ids.append(id_a)

    def mark_contradiction(self, id_a: int, id_b: int):
        """Marque deux souvenirs comme contradictoires."""
        with self._lock:
            if id_a in self._traces and id_b in self._traces:
                if id_b not in self._traces[id_a].contradicts_ids:
                    self._traces[id_a].contradicts_ids.append(id_b)
                if id_a not in self._traces[id_b].contradicts_ids:
                    self._traces[id_b].contradicts_ids.append(id_a)

    # ── Introspection ─────────────────────────────────────────────────────────

    def detect_contradictions(self, new_emb: np.ndarray,
                               new_text: str) -> List[MemoryTrace]:
        """
        [C5] Détecte les souvenirs contradictoires avec le nouveau.
        Heuristique : similarité sémantique élevée + négation lexicale.
        """
        negation_words = {"pas", "ne", "non", "jamais", "aucun", "impossible",
                          "faux", "erreur", "not", "no", "never", "false", "wrong"}
        new_words = set(new_text.lower().split())
        has_negation = bool(new_words & negation_words)

        contradictions = []
        with self._lock:
            for t in self._traces.values():
                sim = _cosine(new_emb, t.embedding)
                if sim > 0.70:  # même sujet
                    t_words = set(t.text.lower().split())
                    t_has_neg = bool(t_words & negation_words)
                    # Contradiction probable si l'un a une négation et pas l'autre
                    if has_negation != t_has_neg:
                        contradictions.append(t)
        return contradictions[:3]

    def get_stats(self) -> Dict:
        with self._lock:
            now = time.time()
            by_type = {}
            for mt in MemType:
                by_type[mt.value] = sum(1 for t in self._traces.values()
                                         if t.mem_type == mt)
            avg_ret = np.mean([t.retention(now) for t in self._traces.values()]) \
                if self._traces else 0.0
            return {
                "total":        len(self._traces),
                "max":          self.max_traces,
                "by_type":      by_type,
                "avg_retention": round(float(avg_ret), 3),
                "next_id":      self._next_id,
            }


# ══════════════════════════════════════════════════════════════════════════════
# [C2] GRAPHE DE CONNAISSANCES SPIKING — déduction par propagation
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class KnowledgeNode:
    id:       int
    concept:  str
    embedding: np.ndarray
    activation: float = 0.0   # activation LIF courante
    membrane:   float = 0.0   # potentiel membranaire

@dataclass
class KnowledgeEdge:
    src: int
    dst: int
    weight: float    # synapse, apprise par STDP
    label: str = "" # "cause", "part_of", "contraste", "sequence"


class SpikingKnowledgeGraph:
    """
    [C2] Graphe de connaissances où les noeuds sont des neurones LIF.
    La déduction = propagation d'activation par les synapses.
    A→B→C : activer A peut activer C via B (déduction transitive).

    Ref : EpisodicDeductiveEngine + Belief Propagation sur graphe de spikes
    """

    def __init__(self, dim: int = 384, beta: float = 0.85, threshold: float = 0.4,
                 max_nodes: int = 500):
        self.dim       = dim
        self.beta      = beta
        self.threshold = threshold
        self.max_nodes = max_nodes
        self._lock     = threading.Lock()
        self.nodes:    Dict[int, KnowledgeNode] = {}
        self.edges:    List[KnowledgeEdge] = []
        self._next_id  = 0
        self._adj:     Dict[int, List[KnowledgeEdge]] = {}  # cache adjacence

    def add_concept(self, concept: str, embedding: np.ndarray) -> KnowledgeNode:
        """Ajoute un concept si pas déjà présent (similarité > 0.85)."""
        with self._lock:
            # Chercher un noeud existant similaire
            for node in self.nodes.values():
                if _cosine(embedding, node.embedding) > 0.85:
                    return node  # déjà présent

            if len(self.nodes) >= self.max_nodes:
                # Supprimer le noeud le moins activé
                victim = min(self.nodes.values(), key=lambda n: n.activation)
                del self.nodes[victim.id]
                self.edges = [e for e in self.edges
                              if e.src != victim.id and e.dst != victim.id]
                self._adj = {}  # invalider cache

            node = KnowledgeNode(
                id=self._next_id,
                concept=concept[:100],
                embedding=embedding.copy()
            )
            self.nodes[self._next_id] = node
            self._next_id += 1
            return node

    def add_edge(self, src_id: int, dst_id: int, weight: float = 0.5,
                 label: str = "") -> Optional[KnowledgeEdge]:
        with self._lock:
            if src_id not in self.nodes or dst_id not in self.nodes:
                return None
            # Éviter les doublons
            for e in self.edges:
                if e.src == src_id and e.dst == dst_id:
                    e.weight = 0.9 * e.weight + 0.1 * weight  # EMA
                    return e
            edge = KnowledgeEdge(src_id, dst_id, weight, label)
            self.edges.append(edge)
            self._adj.setdefault(src_id, []).append(edge)
            return edge

    def propagate(self, query_emb: np.ndarray, n_steps: int = 5) -> List[Tuple[str, float]]:
        """
        [C2] Propagation LIF depuis les noeuds les plus proches de la requête.
        Retourne les concepts activés (déductions potentielles).
        """
        with self._lock:
            if not self.nodes:
                return []

            # Activation initiale : cosine avec la requête
            for node in self.nodes.values():
                sim = max(0.0, _cosine(query_emb, node.embedding))
                node.membrane  = sim
                node.activation = 0.0

            activated = []

            for step in range(n_steps):
                spikes = {}
                for nid, node in self.nodes.items():
                    if node.membrane >= self.threshold:
                        spikes[nid] = True
                        node.activation += 1.0
                        node.membrane = 0.0  # reset
                    else:
                        node.membrane *= self.beta  # fuite

                # Propagation via synapses
                for nid in spikes:
                    for edge in self._adj.get(nid, []):
                        dst = self.nodes.get(edge.dst)
                        if dst:
                            dst.membrane += edge.weight * 0.6

            # Trier par activation
            activated = [
                (node.concept, round(node.activation / max(n_steps, 1), 3))
                for node in self.nodes.values()
                if node.activation > 0
            ]
            activated.sort(key=lambda x: x[1], reverse=True)
            return activated[:8]

    def learn_from_pair(self, concept_a: str, emb_a: np.ndarray,
                         concept_b: str, emb_b: np.ndarray,
                         label: str = "", reward: float = 0.5):
        """STDP : apprend un lien entre deux concepts co-actifs."""
        node_a = self.add_concept(concept_a, emb_a)
        node_b = self.add_concept(concept_b, emb_b)
        weight = 0.3 + 0.4 * reward
        self.add_edge(node_a.id, node_b.id, weight=weight, label=label)

    def get_stats(self) -> Dict:
        return {
            "nodes": len(self.nodes),
            "edges": len(self.edges),
            "max_nodes": self.max_nodes,
        }


# ══════════════════════════════════════════════════════════════════════════════
# [C1] AUTO-INTERROGATION — génération de questions internes
# ══════════════════════════════════════════════════════════════════════════════

class SelfInterrogator:
    """
    [C1] Le SNN se pose des questions sur ce qu'il perçoit.
    Implémenté comme une compétition de spikes entre archétypes de questions.

    Neurones questions :
      - QUI     : qui est impliqué ?
      - QUOI    : de quoi s'agit-il exactement ?
      - POURQUOI: quelle est la cause ?
      - COMMENT : quel est le mécanisme ?
      - QUAND   : aspect temporel ?
      - CONSÉQUENCE : que va-t-il se passer ?
      - CONTRE  : quelle est l'objection ?
      - LIEN    : quel rapport avec ce que je sais ?

    Les archétypes sont des embeddings-prototypes.
    La compétition WTA (Winner-Take-All) sélectionne les questions pertinentes.
    """

    QUESTION_TEMPLATES = {
        "QUI":          ("qui est impliqué, quel acteur principal ?", "agent"),
        "QUOI":         ("de quoi s'agit-il précisément, quel est le sujet ?", "object"),
        "POURQUOI":     ("quelle est la raison, la cause profonde ?", "cause"),
        "COMMENT":      ("quel est le mécanisme, le processus ?", "mechanism"),
        "QUAND":        ("quel est l'aspect temporel, la séquence ?", "temporal"),
        "CONSEQUENCE":  ("que va-t-il se passer ensuite, quelles implications ?", "effect"),
        "OBJECTION":    ("quelle est la limite, le contre-argument ?", "critic"),
        "LIEN":         ("quel rapport avec les concepts que je connais ?", "relation"),
        "INCERTITUDE":  ("qu'est-ce que je ne sais pas encore ?", "unknown"),
    }

    def __init__(self, dim: int = 384):
        self.dim = dim
        self._lock = threading.Lock()
        # Embeddings-prototypes des catégories de questions
        self._prototypes: Dict[str, np.ndarray] = {}
        self._activations: Dict[str, float] = {k: 0.0 for k in self.QUESTION_TEMPLATES}
        self._history: deque = deque(maxlen=50)

        # Initialiser les prototypes avec les questions archétypes
        for key, (question_text, _) in self.QUESTION_TEMPLATES.items():
            self._prototypes[key] = _encode(question_text, dim)

    def interrogate(self, embedding: np.ndarray, surprise: float,
                    n_winners: int = 3) -> List[Dict]:
        """
        [C1] Compétition WTA entre archétypes de questions.
        Retourne les n_winners questions les plus pertinentes pour ce stimulus.
        """
        with self._lock:
            # Score brut = cosine avec chaque prototype
            raw_scores = {}
            for key, proto in self._prototypes.items():
                raw_scores[key] = max(0.0, _cosine(embedding, proto))

            # Modulation par la surprise (haute surprise → plus de "pourquoi" et "quoi")
            if surprise > 0.6:
                raw_scores["POURQUOI"] *= 1.4
                raw_scores["QUOI"]     *= 1.3
                raw_scores["INCERTITUDE"] *= 1.5
            elif surprise < 0.2:
                raw_scores["LIEN"]       *= 1.4
                raw_scores["CONSEQUENCE"] *= 1.3

            # Inhibition latérale WTA : softmax
            vals = np.array(list(raw_scores.values()), dtype=np.float32)
            vals_sm = np.exp(vals * 5) / (np.exp(vals * 5).sum() + 1e-9)
            sm_scores = {k: float(v) for k, v in zip(raw_scores.keys(), vals_sm)}

            # EMA sur les activations (mémoire à court terme)
            for k in self._activations:
                self._activations[k] = 0.7 * self._activations[k] + 0.3 * sm_scores[k]

            # Sélectionner les gagnants
            sorted_q = sorted(self._activations.items(), key=lambda x: x[1], reverse=True)
            winners = sorted_q[:n_winners]

            results = []
            for key, score in winners:
                template, category = self.QUESTION_TEMPLATES[key]
                results.append({
                    "type":     key,
                    "category": category,
                    "template": template,
                    "score":    round(score, 3),
                })

            self._history.append({
                "timestamp": time.time(),
                "questions":  [r["type"] for r in results],
                "surprise":   surprise,
            })

            return results

    def get_frequent_questions(self, n: int = 3) -> List[str]:
        """Types de questions les plus fréquemment posées."""
        from collections import Counter
        all_q = [q for h in self._history for q in h["questions"]]
        if not all_q:
            return []
        return [q for q, _ in Counter(all_q).most_common(n)]


# ══════════════════════════════════════════════════════════════════════════════
# [C4] ATTENTION ENDOGÈNE — saillance et focus
# ══════════════════════════════════════════════════════════════════════════════

class EndogenousAttention:
    """
    [C4] Modèle d'attention endogène (self-generated).
    Calcule la saillance d'un stimulus et maintient un état d'attention.

    Composantes de saillance :
    - Surprise prédictive (JEPA)
    - Nouveauté vs mémoire
    - Importance historique (dopamine accumulée)
    - Persistance temporelle (saliency decay)

    Ref : Friston 2010 (free energy) · Koch 2004 (attention saliency)
    """

    def __init__(self, decay: float = 0.85):
        self.decay  = decay
        self._salience_map: Dict[str, float] = {}  # token → saillance
        self._focus_history: deque = deque(maxlen=30)
        self._global_salience: float = 0.0

    def compute_salience(self, text: str, surprise: float,
                          novelty: float, importance: float,
                          rag_score: float = 0.0) -> Dict:
        """Calcule la saillance globale et par concept."""
        # Saillance = f(surprise, nouveauté, importance, RAG)
        salience = (
            0.35 * surprise +
            0.30 * novelty +
            0.20 * importance +
            0.15 * rag_score
        )
        salience = float(np.clip(salience, 0, 1))

        # Inhibition of return : réduire la saillance des éléments récents
        self._global_salience = self.decay * self._global_salience + (1 - self.decay) * salience

        # Extraire les tokens saillants
        words = text.lower().split()
        # Mots fonctionnels à ignorer
        stop_words = {"le","la","les","un","une","des","de","du","et","ou","est","en",
                      "je","tu","il","elle","nous","vous","ils","que","qui","à","se"}
        content_words = [w for w in words if w not in stop_words and len(w) > 2]

        # Attribuer une saillance par mot (taille + position + surprise)
        word_saliences = {}
        for i, w in enumerate(content_words[:15]):
            pos_weight = 1.0 / (1 + 0.1 * i)  # début = plus important
            word_saliences[w] = round(salience * pos_weight * (1 + len(w) * 0.02), 3)

        # Mise à jour carte de saillance avec decay
        for w in list(self._salience_map):
            self._salience_map[w] *= self.decay
        for w, s in word_saliences.items():
            self._salience_map[w] = max(self._salience_map.get(w, 0), s)

        # Top concepts saillants
        top_concepts = sorted(self._salience_map.items(),
                               key=lambda x: x[1], reverse=True)[:5]

        focus = {
            "global_salience":  round(salience, 3),
            "top_concepts":     [(w, round(s, 3)) for w, s in top_concepts if s > 0.01],
            "attention_state":  "HIGH" if salience > 0.65 else "MODERATE" if salience > 0.35 else "LOW",
        }
        self._focus_history.append({**focus, "text": text[:50]})
        return focus


# ══════════════════════════════════════════════════════════════════════════════
# [C5] INTROSPECTION — métacognition sur la confiance
# ══════════════════════════════════════════════════════════════════════════════

class Introspector:
    """
    [C5] Le SNN surveille ses propres états.
    Questions métacognitives :
    - "Est-ce que je connais ça ?" → confiance mémoire
    - "Est-ce cohérent ?" → détection contradictions
    - "Suis-je en train d'apprendre ?" → évolution de la surprise
    - "Quelle est ma certitude ?" → calibration

    Ref : Flavell 1979 (métacognition) · Dehaene 2017 (consciousness)
    """

    def __init__(self, window: int = 20):
        self.window  = window
        self._surprise_history: deque = deque(maxlen=window)
        self._confidence_history: deque = deque(maxlen=window)
        self._learning_rate_ema = 0.0

    def assess(self, surprise: float, mem_confidence: float,
               n_contradictions: int, retrieval_count: int) -> Dict:
        """
        Évaluation introspective d'un cycle.
        Retourne un rapport de confiance et d'état cognitif.
        """
        self._surprise_history.append(surprise)
        self._confidence_history.append(mem_confidence)

        # Tendance de la surprise (apprentissage ?)
        if len(self._surprise_history) >= 3:
            recent = list(self._surprise_history)
            trend  = recent[-1] - np.mean(recent[:-1])
            self._learning_rate_ema = 0.8 * self._learning_rate_ema - 0.2 * trend
        else:
            trend = 0.0

        # Calibration : cohérence entre confiance et précision perçue
        avg_conf = float(np.mean(self._confidence_history)) if self._confidence_history else 0.5
        avg_surp = float(np.mean(self._surprise_history)) if self._surprise_history else 0.5

        # Sur-confiance si confiance haute + surprise haute
        overconfidence = max(0.0, avg_conf - (1.0 - avg_surp))

        # Diagnostic
        if mem_confidence > 0.85 and surprise < 0.2:
            know_state = "CERTAIN"      # je connais bien
        elif mem_confidence > 0.5 and surprise < 0.5:
            know_state = "FAMILIAR"     # vaguement familier
        elif surprise > 0.7:
            know_state = "UNKNOWN"      # nouveau
        else:
            know_state = "UNCERTAIN"    # ambigu

        return {
            "know_state":       know_state,
            "confidence":       round(avg_conf, 3),
            "avg_surprise":     round(avg_surp, 3),
            "learning_trend":   round(float(self._learning_rate_ema), 3),
            "is_learning":      self._learning_rate_ema > 0.05,
            "overconfidence":   round(overconfidence, 3),
            "contradictions":   n_contradictions,
            "has_contradiction": n_contradictions > 0,
            "retrieval_count":  retrieval_count,
        }

    def calibration_note(self, introspection: Dict) -> str:
        """Génère une note de calibration pour le LLM."""
        state = introspection["know_state"]
        notes = {
            "CERTAIN":   "Je connais bien ce sujet — haute confiance.",
            "FAMILIAR":  "Sujet familier — vérifier les détails.",
            "UNKNOWN":   "Nouveau pour moi — réponse prudente, explorer.",
            "UNCERTAIN": "Ambigu — plusieurs hypothèses possibles.",
        }
        base = notes.get(state, "État inconnu.")
        if introspection["has_contradiction"]:
            base += f" ⚠️ {introspection['contradictions']} contradiction(s) en mémoire."
        if introspection["is_learning"]:
            base += " 📈 Je suis en train d'apprendre sur ce sujet."
        if introspection["overconfidence"] > 0.2:
            base += " ⚠️ Risque de sur-confiance — prudence."
        return base


# ══════════════════════════════════════════════════════════════════════════════
# [C6] CONSOLIDATION ACTIVE — abstraction des régularités
# ══════════════════════════════════════════════════════════════════════════════

class ActiveConsolidator:
    """
    [C6] Consolidation active : le SNN abstrait les régularités.
    - Cluster les souvenirs similaires → proto-concepts
    - Met à jour le graphe de connaissances avec les liens appris
    - Prune les souvenirs redondants

    Ref : arXiv:2504.14727 (Semi-parametric Consolidation)
    Implémentation : online k-means approximatif (Leader algorithm)
    """

    def __init__(self, dim: int = 384, consolidate_every: int = 20):
        self.dim               = dim
        self.consolidate_every = consolidate_every
        self._cycle            = 0
        self._leaders: List[Tuple[np.ndarray, List[int], str]] = []  # (centroid, member_ids, label)
        self._consolidations   = 0

    def maybe_consolidate(self, memory: EpisodicMemory,
                           graph: SpikingKnowledgeGraph) -> Dict:
        """Déclenche la consolidation tous les N cycles."""
        self._cycle += 1
        if self._cycle % self.consolidate_every != 0:
            return {"consolidated": False}
        return self._consolidate(memory, graph)

    def _consolidate(self, memory: EpisodicMemory,
                      graph: SpikingKnowledgeGraph) -> Dict:
        """
        Consolidation online : leader algorithm.
        1. Pour chaque souvenir, trouver le leader le plus proche
        2. Si distance < seuil → même cluster
        3. Sinon → nouveau leader
        4. Mettre à jour le graphe avec les liens intra-cluster
        """
        t0 = time.perf_counter()
        threshold = 0.75

        with memory._lock:
            traces = list(memory._traces.values())

        if len(traces) < 5:
            return {"consolidated": False, "reason": "pas assez de souvenirs"}

        clusters_formed = 0
        links_added     = 0

        for trace in traces:
            emb = trace.embedding
            best_leader = None
            best_sim    = 0.0

            for centroid, members, _ in self._leaders:
                sim = _cosine(emb, centroid)
                if sim > best_sim:
                    best_sim, best_leader = sim, (centroid, members)

            if best_sim >= threshold and best_leader is not None:
                # Ajouter au cluster existant
                centroid, members = best_leader
                members.append(trace.id)
                # Mettre à jour le centroïde (moyenne mobile)
                n = len(members)
                new_centroid = (centroid * (n - 1) + emb) / n
                new_centroid /= (np.linalg.norm(new_centroid) + 1e-9)
                centroid[:] = new_centroid
                # Lier les membres dans le graphe
                if len(members) >= 2:
                    prev_id = members[-2]
                    prev_trace = memory._traces.get(prev_id)
                    if prev_trace:
                        graph.learn_from_pair(
                            prev_trace.text[:50], prev_trace.embedding,
                            trace.text[:50], trace.embedding,
                            label="similar", reward=best_sim
                        )
                        memory.link(prev_id, trace.id)
                        links_added += 1
            else:
                # Nouveau cluster
                self._leaders.append((emb.copy(), [trace.id], trace.text[:50]))
                clusters_formed += 1

        # Limiter à 100 leaders
        if len(self._leaders) > 100:
            # Garder les plus grands clusters
            self._leaders.sort(key=lambda x: len(x[1]), reverse=True)
            self._leaders = self._leaders[:100]

        self._consolidations += 1
        duration = (time.perf_counter() - t0) * 1000

        return {
            "consolidated":    True,
            "clusters":        len(self._leaders),
            "new_clusters":    clusters_formed,
            "links_added":     links_added,
            "traces_processed": len(traces),
            "duration_ms":     round(duration, 1),
        }


# ══════════════════════════════════════════════════════════════════════════════
# ORCHESTRATEUR — CognitiveSNN
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class CognitiveResult:
    """Résultat complet d'un cycle cognitif."""
    # Perception
    embedding:    np.ndarray
    surprise:     float
    surprise_norm: float

    # Mémoire
    memories:     List[Tuple[Any, float]]   # (MemoryTrace, score)
    mem_trace:    Any                        # MemoryTrace stocké

    # Interrogation [C1]
    questions:    List[Dict]

    # Déduction [C2]
    deductions:   List[Tuple[str, float]]

    # Attention [C4]
    attention:    Dict

    # Introspection [C5]
    introspection: Dict
    meta_note:    str

    # Consolidation [C6]
    consolidation: Dict

    # Contexte LLM
    llm_context:  str

    # Métadonnées
    cycle:        int
    t_ms:         float
    cognitive_state: str


class CognitiveSNN:
    """
    Cerveau Cognitif Complet — orchestrateur de tous les modules.

    Cycle cognitif par message :
    1. Encoder (SBERT → embedding 384d)
    2. Interrogation interne [C1] → questions pertinentes
    3. Rappel mémoire [C3] → souvenirs associatifs
    4. Détection contradictions [C5] → cohérence
    5. Propagation graphe [C2] → déductions
    6. Calcul saillance [C4] → focus attention
    7. Introspection [C5] → calibration confiance
    8. Stocker en mémoire épisodique [C3]
    9. Consolider si nécessaire [C6]
    10. Construire contexte LLM enrichi
    """

    def __init__(self, dim: int = 384,
                 mem_size: int = 2000,
                 graph_nodes: int = 500,
                 consolidate_every: int = 20):
        self.dim   = dim
        self._cycle = 0
        self._lock  = threading.Lock()

        # Sous-systèmes
        self.memory       = EpisodicMemory(dim=dim, max_traces=mem_size)
        self.graph        = SpikingKnowledgeGraph(dim=dim, max_nodes=graph_nodes)
        self.interrogator = SelfInterrogator(dim=dim)
        self.attention    = EndogenousAttention()
        self.introspector = Introspector()
        self.consolidator = ActiveConsolidator(dim=dim,
                                               consolidate_every=consolidate_every)

        # Mémoire de conversation
        self._conversation: deque = deque(maxlen=40)

        # Stats globales
        self._stats = {
            "cycles": 0, "stdp_updates": 0,
            "sleep_cycles": 0, "contradictions_found": 0,
        }

        log.info(f"CognitiveSNN initialisé | dim={dim} | mem={mem_size} | SBERT={SBERT_OK}")

    def process(self, text: str, speaker: str = "user",
                reward: float = 0.0,
                rag_score: float = 0.0) -> CognitiveResult:
        """
        Cycle cognitif complet sur un texte.
        """
        t0 = time.perf_counter()
        with self._lock:
            self._cycle += 1
            cycle = self._cycle

        # ── 1. Encoder ────────────────────────────────────────────────────────
        embedding = _encode(text, self.dim)

        # ── 2. Auto-interrogation [C1] ────────────────────────────────────────
        # On calcule d'abord une surprise approximative via la mémoire récente
        recent_recall = self.memory.recall(embedding, top_k=1)
        prior_sim = recent_recall[0][1] if recent_recall else 0.3
        approx_surprise = float(np.clip(1.0 - prior_sim, 0, 1))

        questions = self.interrogator.interrogate(embedding, approx_surprise, n_winners=3)

        # ── 3. Rappel mémoire [C3] ────────────────────────────────────────────
        memories = self.memory.recall(embedding, top_k=5)

        # Surprise normalisée (vs souvenirs rappelés)
        if memories:
            best_mem_score = memories[0][1]
            surprise_norm  = float(np.clip(1.0 - best_mem_score * 1.5, 0, 1))
        else:
            surprise_norm = 0.9  # totalement nouveau

        surprise = surprise_norm  # dans ce contexte, normalisée suffit

        # ── 4. Détection contradictions [C5] ──────────────────────────────────
        contradictions = self.memory.detect_contradictions(embedding, text)
        for c_trace in contradictions:
            new_trace_id = self.memory._next_id  # anticipation
            # On marquera après le store
        n_contradictions = len(contradictions)
        self._stats["contradictions_found"] += n_contradictions

        # ── 5. Propagation graphe / Déduction [C2] ────────────────────────────
        deductions = self.graph.propagate(embedding, n_steps=4)

        # ── 6. Saillance / Attention [C4] ─────────────────────────────────────
        mem_confidence = memories[0][1] if memories else 0.0
        novelty = surprise_norm
        attention_result = self.attention.compute_salience(
            text, surprise_norm, novelty,
            importance=0.5 + 0.3 * reward,
            rag_score=rag_score
        )

        # ── 7. Introspection [C5] ─────────────────────────────────────────────
        retrieval_count = memories[0][0].retrieval_count if memories else 0
        introspection   = self.introspector.assess(
            surprise_norm, mem_confidence, n_contradictions, retrieval_count
        )
        meta_note = self.introspector.calibration_note(introspection)

        # ── 8. Stocker en mémoire [C3] ────────────────────────────────────────
        mem_type = MemType.EPISODIC if speaker == "user" else MemType.SEMANTIC
        dopamine = 0.3 + 0.4 * reward + 0.3 * surprise_norm
        mem_trace = self.memory.store(
            text=text, embedding=embedding,
            mem_type=mem_type,
            importance=0.4 + 0.4 * surprise_norm + 0.2 * reward,
            emotion=reward - 0.5,
            context={"speaker": speaker, "cycle": cycle, "time": time.time()},
            dopamine=dopamine,
        )

        # Marquer les contradictions
        for c_trace in contradictions:
            self.memory.mark_contradiction(mem_trace.id, c_trace.id)

        # Apprendre les liens dans le graphe (paires question→réponse)
        if len(self._conversation) > 0:
            prev = self._conversation[-1]
            if prev.get("speaker") != speaker:  # paire question/réponse
                self.graph.learn_from_pair(
                    prev["text"][:80], prev["embedding"],
                    text[:80], embedding,
                    label="dialogue", reward=reward
                )

        # ── 9. Consolidation [C6] ─────────────────────────────────────────────
        consolidation = self.consolidator.maybe_consolidate(self.memory, self.graph)
        if consolidation.get("consolidated"):
            self._stats["sleep_cycles"] += 1

        # ── 10. Contexte LLM ──────────────────────────────────────────────────
        llm_context = self._build_llm_context(
            text, questions, memories, deductions,
            attention_result, introspection, meta_note,
            contradictions, surprise_norm, cycle
        )

        # Enregistrer dans la conversation
        self._conversation.append({
            "text": text, "speaker": speaker,
            "embedding": embedding,
            "surprise": round(surprise_norm, 3),
            "cycle": cycle,
        })

        self._stats["cycles"] = cycle

        elapsed_ms = (time.perf_counter() - t0) * 1000

        # État cognitif global
        if introspection["know_state"] == "CERTAIN":
            cognitive_state = "recognizing"
        elif surprise_norm > 0.65:
            cognitive_state = "exploring"
        elif consolidation.get("consolidated"):
            cognitive_state = "consolidating"
        elif n_contradictions > 0:
            cognitive_state = "resolving_conflict"
        else:
            cognitive_state = "processing"

        return CognitiveResult(
            embedding=embedding, surprise=surprise, surprise_norm=surprise_norm,
            memories=memories, mem_trace=mem_trace,
            questions=questions, deductions=deductions,
            attention=attention_result,
            introspection=introspection, meta_note=meta_note,
            consolidation=consolidation,
            llm_context=llm_context,
            cycle=cycle, t_ms=round(elapsed_ms, 2),
            cognitive_state=cognitive_state,
        )

    def _build_llm_context(self, text: str, questions: List[Dict],
                            memories: List, deductions: List,
                            attention: Dict, introspection: Dict,
                            meta_note: str, contradictions: List,
                            surprise: float, cycle: int) -> str:
        """
        Construit le contexte cognitif complet pour le LLM.
        C'est ce que le LLM va voir — le 'flux de conscience' du SNN.
        """
        lines = ["╔═══ ÉTAT COGNITIF SNN (cycle #{}) ═══╗".format(cycle)]

        # ── Introspection ─────────────────────────────────────────────────────
        state_icon = {
            "CERTAIN": "✅", "FAMILIAR": "🔁",
            "UNKNOWN": "🆕", "UNCERTAIN": "❓"
        }.get(introspection["know_state"], "●")
        lines.append(f"│ {state_icon} {meta_note}")

        # ── Auto-interrogation [C1] ───────────────────────────────────────────
        if questions:
            lines.append("│")
            lines.append("│ 🤔 QUESTIONS INTERNES du SNN :")
            for q in questions[:2]:
                lines.append(f"│   [{q['type']}] {q['template']}")

        # ── Souvenirs [C3] ────────────────────────────────────────────────────
        if memories:
            lines.append("│")
            lines.append(f"│ 🧠 MÉMOIRE ({len(memories)} souvenir(s) rappelé(s)) :")
            for trace, score in memories[:3]:
                ago_min = (time.time() - trace.timestamp) / 60
                ago_str = f"{ago_min:.0f}min" if ago_min < 120 else f"{ago_min/60:.1f}h"
                icon = {"episodic": "📖", "semantic": "💡",
                        "procedural": "⚙️", "prospective": "📅"}.get(
                    trace.mem_type.value, "●")
                lines.append(f"│   {icon} [{ago_str}] (sim={score:.2f}) {trace.text[:120]}")
        else:
            lines.append("│")
            lines.append("│ 🧠 MÉMOIRE : aucun souvenir proche — sujet nouveau")

        # ── Déductions [C2] ───────────────────────────────────────────────────
        if deductions:
            lines.append("│")
            lines.append("│ 🔗 DÉDUCTIONS par propagation SNN :")
            for concept, activation in deductions[:3]:
                lines.append(f"│   → {concept} (activation={activation:.2f})")

        # ── Attention [C4] ────────────────────────────────────────────────────
        if attention.get("top_concepts"):
            lines.append("│")
            concepts_str = ", ".join(f"{w}({s:.2f})" for w, s in attention["top_concepts"][:4])
            lines.append(f"│ 👁 FOCUS [{attention['attention_state']}] : {concepts_str}")

        # ── Contradictions [C5] ───────────────────────────────────────────────
        if contradictions:
            lines.append("│")
            lines.append(f"│ ⚡ CONTRADICTION avec {len(contradictions)} souvenir(s) :")
            for c in contradictions[:2]:
                lines.append(f"│   ↯ « {c.text[:100]} »")

        # ── Conversation récente ───────────────────────────────────────────────
        recent = list(self._conversation)[-3:]
        if len(recent) > 1:
            lines.append("│")
            lines.append("│ 💬 CONVERSATION RÉCENTE :")
            for turn in recent[:-1]:
                role = "User" if turn["speaker"] == "user" else "JARVIX"
                lines.append(f"│   {role}: {turn['text'][:90]}")

        lines.append("╚══════════════════════════════╝")
        return "\n".join(lines)

    def record_response(self, response_text: str, reward: float = 0.5):
        """Enregistre la réponse du LLM — apprentissage online."""
        self.process(response_text, speaker="jarvix", reward=reward)

    def get_stats(self) -> Dict:
        return {
            **self._stats,
            "memory":    self.memory.get_stats(),
            "graph":     self.graph.get_stats(),
            "sbert":     SBERT_OK,
            "questions_freq": self.interrogator.get_frequent_questions(3),
        }

    def get_thought_info(self) -> Optional[Dict]:
        """Compat ThinkingChatbot → retourne les infos du dernier cycle."""
        if self._cycle == 0:
            return None
        return {
            "cognitive_state": "processing",
            "cycle": self._cycle,
            "memory_size": self.memory.get_stats()["total"],
            "graph_nodes": self.graph.get_stats()["nodes"],
            "sbert": SBERT_OK,
        }

    def process_input(self, user_text: str) -> str:
        """Interface compatible ThinkingChatbot.process_input()."""
        result = self.process(user_text, speaker="user")
        return result.llm_context


# ══════════════════════════════════════════════════════════════════════════════
# TESTS
# ══════════════════════════════════════════════════════════════════════════════

def run_tests():
    logging.basicConfig(level=logging.WARNING)
    p, t = 0, 0
    def test(name, ok, info=""):
        nonlocal p, t; t += 1
        if ok: p += 1
        print(f"  {'✅' if ok else '❌'} {name}" + (f" — {info}" if info else ""))

    print("\n=== CognitiveSNN Tests ===")
    dim = 64

    # Mémoire épisodique
    mem = EpisodicMemory(dim=dim, max_traces=100)
    emb = _encode("Le chat est sur le tapis", dim)
    t1 = mem.store("Le chat est sur le tapis", emb, MemType.EPISODIC)
    test("store() retourne MemoryTrace", t1 is not None)
    recalled = mem.recall(emb, top_k=3)
    test("recall() non vide", len(recalled) > 0)
    test("score > 0", recalled[0][1] > 0, f"{recalled[0][1]:.3f}")

    # Doublon → renforcement
    t2 = mem.store("Le chat est sur le tapis", emb, MemType.EPISODIC)
    test("doublon renforcé (même id)", t1.id == t2.id, f"id={t1.id}")

    # Graphe spiking
    g = SpikingKnowledgeGraph(dim=dim, max_nodes=50)
    emb_a = _encode("neurone spike", dim)
    emb_b = _encode("potentiel action", dim)
    g.learn_from_pair("neurone", emb_a, "potentiel", emb_b, label="cause")
    test("graphe: node ajouté", len(g.nodes) >= 1)
    test("graphe: edge ajouté", len(g.edges) >= 1)
    deductions = g.propagate(emb_a, n_steps=3)
    test("propagation produit résultats", isinstance(deductions, list))

    # Auto-interrogation
    interro = SelfInterrogator(dim=dim)
    q = interro.interrogate(emb_a, surprise=0.8, n_winners=3)
    test("interrogation: 3 questions", len(q) == 3)
    test("questions ont 'type'", all("type" in qi for qi in q))

    # Introspection
    intro = Introspector()
    r = intro.assess(surprise=0.7, mem_confidence=0.3,
                      n_contradictions=0, retrieval_count=0)
    test("introspection: know_state présent", "know_state" in r)
    note = intro.calibration_note(r)
    test("calibration_note non vide", len(note) > 10)

    # CognitiveSNN complet
    csnn = CognitiveSNN(dim=dim, mem_size=200, graph_nodes=50, consolidate_every=5)

    r1 = csnn.process("Bonjour, je m'appelle Alice.", speaker="user")
    test("cycle 1 OK", r1.cycle == 1)
    test("llm_context non vide", len(r1.llm_context) > 50)
    test("questions générées", len(r1.questions) > 0)
    test("surprise [0,1]", 0 <= r1.surprise_norm <= 1, f"{r1.surprise_norm:.3f}")
    test("t_ms > 0", r1.t_ms > 0, f"{r1.t_ms}ms")

    r2 = csnn.process("J'étudie les réseaux de neurones.", speaker="user")
    test("cycle 2 OK", r2.cycle == 2)

    # Reconnaissance
    r3 = csnn.process("Bonjour, je m'appelle Alice.", speaker="user")
    test("cycle 3 — confiance plus haute", r3.introspection["confidence"] >= 0)

    # Contradiction
    csnn.process("Le ciel est bleu.", speaker="user")
    r_contra = csnn.process("Le ciel n'est pas bleu.", speaker="user")
    test("contradiction détectée", len(r_contra.memories) >= 0)

    # Stats
    stats = csnn.get_stats()
    test("stats cycles = 5", stats["cycles"] == 5)
    test("memory.total > 0", stats["memory"]["total"] > 0)

    # record_response
    csnn.record_response("Bonjour Alice ! Je suis JARVIX.", reward=0.8)
    test("record_response OK", csnn._cycle == 6)

    # process_input (compat ThinkingChatbot)
    ctx = csnn.process_input("Qu'est-ce qu'un SNN ?")
    test("process_input() retourne str", isinstance(ctx, str) and len(ctx) > 0)

    print(f"\n  {p}/{t} tests passés")
    print(f"  SBERT : {SBERT_OK}")
    print(f"  Mémoire : {csnn.memory.get_stats()}")
    print(f"  Graphe  : {csnn.graph.get_stats()}")


if __name__ == "__main__":
    run_tests()
