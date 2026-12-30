"""Offline retrieval comparison using temporary documents and local Ollama."""
import json
import tempfile
from time import perf_counter
from statistics import median
from pathlib import Path
from unittest.mock import patch

import vectors

DOCUMENTS = {
    "orchard": "Apple trees in the orchard need pruning in late winter before spring buds open.",
    "passport": "Renew a passport six months before international travel to avoid entry problems.",
    "bakery": "Leave sourdough in the refrigerator overnight for a slow fermentation.",
    "bike": "A bicycle chain needs lubricant when it squeaks while pedaling.",
    "budget": "Quarterly expense reports must be submitted to the finance team by Friday.",
    "backup": "Archive project files every Sunday and store a copy on an external drive.",
    "train": "Le train pour Lyon part de la gare à midi.",
    "support": "Support ticket HELP-47 concerns a missing printer driver.",
    "bees": "Honeybees move pollen between flowers, enabling plants to produce seeds.",
    "space": "Saturn is a planet with rings made of ice and rocky particles.",
    "incident": "INC-4821: The cache eviction policy caused intermittent failures.",
    "other": "The resolution for incident INC-4822 was to increase request timeouts.",
    "cafe": "La cafetería abre a las ocho de la mañana y sirve café y pan.",
    "rail": "東京から京都まで新幹線で移動します。",
    "library": "The city library lends books and magazines for two weeks.",
    "solar": "Photovoltaic panels convert sunlight into electrical energy.",
}
CASES = [
    ("When should apple branches be pruned?", "orchard"),
    ("How far ahead should I renew my passport?", "passport"),
    ("Where should sourdough ferment overnight?", "bakery"),
    ("Why does my bicycle squeak?", "bike"),
    ("Who receives quarterly expenses?", "budget"),
    ("What day are reports due to finance?", "budget"),
    ("How often are project files archived?", "backup"),
    ("À quelle heure part le train pour Lyon ?", "train"),
    ("When does the train to Lyon leave?", "train"),
    ("What is HELP-47 about?", "support"),
    ("How do insects help plants reproduce?", "bees"),
    ("Which planet has icy rings?", "space"),
    ("What was the resolution for incident INC-4821?", "incident"),
    ("Which policy caused failures for INC-4822?", "other"),
    ("¿A qué hora abre la cafetería?", "cafe"),
    ("東京から京都までの交通手段は？", "rail"),
    ("When must borrowed magazines be returned?", "library"),
    ("How can I generate electricity from the sun?", "solar"),
    ("What time does the coffee shop open?", "cafe"),
    ("How do I travel from Tokyo to Kyoto?", "rail"),
]


def build_fixtures():
    for key, text in DOCUMENTS.items():
        folder = vectors.ROOT / key
        folder.mkdir()
        (folder / "name").write_text(key + ".txt")
        (folder / "content").write_text(text)
        data = json.dumps([dict(index=0, page=None, text=text)]).encode()
        (folder / "chunks.json").write_bytes(data)
        vectors.index(key, data)


def evaluate():
    build_fixtures()
    for mode, label in [(False, "cosine"), (True, "hybrid"), (True, "hybrid repeated")]:
        if label != "hybrid repeated":
            vectors.query_vector.cache_clear()
        times = []
        ranks = []
        for query, target in CASES:
            start = perf_counter()
            hits = vectors.search(query, len(DOCUMENTS), hybrid=mode)
            times.append((perf_counter() - start) * 1000)
            ranks.append([hit["documentId"] for hit in hits].index(target) + 1)
        if mode and ranks.count(1) / len(CASES) < .90:
            raise AssertionError(f"Hybrid retrieval below release target: {ranks}")
        print(vectors.MODEL, label, "median ms", round(median(times), 2), "ranks", ranks,
              "top1", ranks.count(1), "of", len(ranks),
              "MRR", round(sum(1 / r for r in ranks) / len(ranks), 3))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)):
        evaluate()
