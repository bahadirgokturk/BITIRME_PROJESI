"""Gercek cumlelerle egitim (model v2, docs/AGENTS.md 6).

Etiketli form cumleleri sentetik verinin yanina eklenir. Iki kural:

- Gizlilik: model dosyasi acik repodadir ve kelime dagarcigini icerir. Sentetik veride gecmeyen bir
  kelime, en az MIN_PEOPLE_PER_WORD farkli cumlede yoksa egitimden once silinir.
- Durust olcum: gercek cumleler parcalara bolunur; her cumleyi, onu egitimde gormemis model
  tahmin eder. Ayni cumlenin kopyalari ayni parcadadir. Kelime suzgeci de yalniz egitim
  parcasindan hesaplanir.
"""

from collections import Counter
from collections.abc import Sequence
from typing import Any

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from generators.synthesize import Sample
from training.classifier import build_pipeline, prediction_report
from training.normalization import normalize
from training.real_eval import DEFAULT_THRESHOLDS, SHARE_DIGITS, threshold_table

# Bir form cumlesi kac sentetik ornek agirliginda. 1, 2, 3 ve 5 denendi: dogruluk yakin, ama 3 ve
# ustunde formda az gecen turlerin sade cumleleri ("tuvalette sabun bitmis") esigin altina dusuyor
REAL_REPEAT = 2
REAL_GROUP_PREFIX = "REAL#"
# Uc farkli cumlede gecen kelime tek bir kisiyi ele vermez (ad, takma ad, oda numarasi elenir)
MIN_PEOPLE_PER_WORD = 3
REAL_FOLDS = 5
# Kucuk sette tek bolme sansa baglidir: bes farkli bolmenin ortalamasi raporlanir
SPLIT_SEEDS = (1, 2, 3, 4, 5)
MODEL_SEED = 42

Labelled = tuple[str, str]


def _words(text: str) -> list[str]:
    return str(normalize(text)).split()


def real_samples(real: Sequence[Labelled], synthetic: Sequence[Sample]) -> list[Sample]:
    known = {word for sample in synthetic for word in _words(sample.text)}
    counts = Counter(word for text, _ in real for word in set(_words(text)))
    shared = known | {word for word, count in counts.items() if count >= MIN_PEOPLE_PER_WORD}
    cleaned = [(" ".join(w for w in _words(text) if w in shared), label) for text, label in real]
    return [
        Sample(text=text, label=label, template_id=f"{REAL_GROUP_PREFIX}{index}")
        for index, (text, label) in enumerate(cleaned)
        if text
        for _ in range(REAL_REPEAT)
    ]


def _held_out_predictions(
    real: Sequence[Labelled], synthetic: Sequence[Sample], split_seed: int
) -> tuple[list[str], list[float]]:
    texts, labels = [text for text, _ in real], [label for _, label in real]
    folds = StratifiedGroupKFold(n_splits=REAL_FOLDS, shuffle=True, random_state=split_seed)
    predicted, confidences = [""] * len(real), [0.0] * len(real)
    for train_index, test_index in folds.split(texts, labels, [normalize(t) for t in texts]):
        training = [*synthetic, *real_samples([real[i] for i in train_index], synthetic)]
        model = build_pipeline(seed=MODEL_SEED)
        model.fit([s.text for s in training], [s.label for s in training])
        probabilities = np.asarray(model.predict_proba([texts[i] for i in test_index]))
        for index, row in zip(test_index, probabilities, strict=True):
            predicted[index] = str(model.classes_[row.argmax()])
            confidences[index] = float(row.max())
    return predicted, confidences


def _mean(values: Sequence[float]) -> float:
    return round(float(np.mean(values)), SHARE_DIGITS)


def real_cross_validate(
    real: Sequence[Labelled], synthetic: Sequence[Sample], *, seeds: Sequence[int] = SPLIT_SEEDS
) -> dict[str, Any]:
    labels = [label for _, label in real]
    runs = [_held_out_predictions(real, synthetic, seed) for seed in seeds]
    reports = [prediction_report(labels, predicted) for predicted, _ in runs]
    accuracies = [report["accuracy"] for report in reports]
    # Butun bolmelerin tahminleri tek listede: esik basina ortalama pay ve dogruluk
    confidences = [value for _, run in runs for value in run]
    correct = [
        guess == truth
        for predicted, _ in runs
        for guess, truth in zip(predicted, labels, strict=True)
    ]
    return {
        "n": len(real),
        "folds": REAL_FOLDS,
        "repeats": len(seeds),
        "accuracy": _mean(accuracies),
        "accuracy_min": min(accuracies),
        "accuracy_max": max(accuracies),
        "macro_f1": _mean([report["macro_f1"] for report in reports]),
        "thresholds": threshold_table(confidences, correct, DEFAULT_THRESHOLDS),
        "recall": _mean_recall(reports),
    }


def _mean_recall(reports: Sequence[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """Tur basina bulunma orani; gercek sette ornegi olmayan tur yazilmaz."""
    first = reports[0]["per_class"]
    return {
        code: {
            "support": first[code]["support"],
            "recall": _mean([report["per_class"][code]["recall"] for report in reports]),
        }
        for code in sorted(code for code, row in first.items() if row["support"])
    }
