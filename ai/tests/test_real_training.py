"""Gercek cumlelerle egitim (model v2): gizlilik suzgeci ve gormedigi cumlede olcum."""

from generators.synthesize import Sample
from training.real_training import REAL_REPEAT, real_cross_validate, real_samples

SYNTHETIC = [
    Sample(text=text, label=label, template_id=f"{label}#{index}")
    for label, texts in {
        "SOAP_EMPTY": ["sabun bitmis", "sabunluk bos", "sabun yok", "sivi sabun kalmamis"],
        "WIFI_FAILURE": ["internet yok", "wifi cekmiyor", "internet kopuyor", "wifi yok"],
    }.items()
    for index, text in enumerate(texts)
    for _ in range(3)
]


def test_rare_words_of_the_form_never_reach_the_model() -> None:
    real = [("Sabun bitmis diyen Zeynepgul", "SOAP_EMPTY")]

    samples = real_samples(real, SYNTHETIC)

    assert {s.text for s in samples} == {"sabun bitmis"}
    assert len(samples) == REAL_REPEAT


def test_words_shared_by_several_people_are_learned() -> None:
    real = [(f"kampus eduroam {word}", "WIFI_FAILURE") for word in ("yok", "kopuyor", "cekmiyor")]

    samples = real_samples(real, SYNTHETIC)

    assert all("eduroam" in s.text for s in samples)


def test_a_sentence_left_without_words_is_dropped() -> None:
    assert real_samples([("xyzq", "SOAP_EMPTY")], SYNTHETIC) == []


def test_each_real_sentence_is_scored_by_a_model_that_did_not_see_it() -> None:
    # Ayni cumlenin etiketi ters: model onu egitimde gorseydi ters etiketi ezberlerdi
    real = [
        ("sabunluk bos", "WIFI_FAILURE"),
        ("sabunluk bos", "WIFI_FAILURE"),
        ("internet kopuyor", "WIFI_FAILURE"),
        ("wifi cekmiyor", "WIFI_FAILURE"),
        ("internet yok", "WIFI_FAILURE"),
        ("wifi yok", "WIFI_FAILURE"),
        ("sabun yok", "SOAP_EMPTY"),
        ("sabun bitmis", "SOAP_EMPTY"),
        ("sivi sabun kalmamis", "SOAP_EMPTY"),
    ]

    report = real_cross_validate(real, SYNTHETIC, seeds=(1, 2))

    assert report["n"] == len(real)
    # Ters etiketli iki kopya her bolmede ayni parcada kalir, ikisi de yanlis sayilir
    assert report["accuracy"] == round(7 / 9, 4)
    assert report["thresholds"][0]["threshold"] == 0.5
