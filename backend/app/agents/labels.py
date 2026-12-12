"""Gerekce metinlerinde gecen kodlarin okunur Turkcesi. Agent'lar metni normalize edilmis (ASCII)
bicimde eslestirir; mudur ekraninda "yangin" ya da "CRITICAL" gorunmemeli.
"""

from app.models.enums import Priority

PRIORITY_LABELS: dict[str, str] = {
    Priority.LOW: "Düşük",
    Priority.MEDIUM: "Orta",
    Priority.HIGH: "Yüksek",
    Priority.CRITICAL: "Kritik",
}

# Yalniz yazimi ASCII'den farkli olanlar; digerleri ("acil", "duman") oldugu gibi gosterilir
_TERM_LABELS: dict[str, str] = {
    "elektrik carpti": "elektrik çarptı",
    "yanik kokusu": "yanık kokusu",
    "su basiyor": "su basıyor",
    "kivilcim": "kıvılcım",
    "yangin": "yangın",
    "yaralandi": "yaralandı",
}


def term_label(term: str) -> str:
    return _TERM_LABELS.get(term, term)
