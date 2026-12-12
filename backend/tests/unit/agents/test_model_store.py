"""Egitilmis modelin yuklenmesi: repodaki model, eksik dosya, surum uyusmazligi."""

import json
import shutil
from pathlib import Path

import pytest

from app.agents.model_store import CLASSIFIER_DIR, load_classifier
from app.core.constants import MIN_CONFIDENCE_AUTO_DEFAULT


def test_shipped_model_loads_and_reads_everyday_text() -> None:
    loaded = load_classifier(CLASSIFIER_DIR)

    assert loaded is not None
    assert loaded.version == "2.0"
    assert len(loaded.pipeline.classes_) == 19
    # Model metni backend'in normalize()'i ile isler (egitimle ayni)
    predicted = loaded.pipeline.predict(["TUVALETTE SABUN KALMAMIŞ", "eduroam bağlanmıyor"])
    assert list(predicted) == ["SOAP_EMPTY", "WIFI_FAILURE"]


def test_shipped_model_does_not_take_a_policy_complaint_for_a_fault() -> None:
    # v1 "asansor" kelimesini gorunce ariza diyordu; gercek cumlelerle egitilen v2 ayirir
    loaded = load_classifier(CLASSIFIER_DIR)

    assert loaded is not None
    predicted = loaded.pipeline.predict(
        ["Asansörü öğrenciler kullanamıyor", "Asansör çalışmıyor, 3. katta kaldı"]
    )
    assert list(predicted) == ["OUT_OF_SCOPE", "ELEVATOR_FAILURE"]


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Erkek tuvaletinde sabun bitmiş", "SOAP_EMPTY"),
        ("Tuvalette sabun bitmiş", "SOAP_EMPTY"),
        ("Tuvalet kağıdı bitmiş", "TOILET_PAPER_EMPTY"),
        ("Asansör bozuk", "ELEVATOR_FAILURE"),
        ("Wifi çekmiyor", "WIFI_FAILURE"),
        ("Klima çalışmıyor", "AIR_CONDITIONER_FAILURE"),
        ("Projeksiyon açılmıyor", "PROJECTOR_FAILURE"),
        ("Priz çalışmıyor", "ELECTRICAL_FAILURE"),
        ("Yerler kirli", "AREA_DIRTY"),
        ("Musluk bozuk", "WATER_LEAK"),
        ("Kapı kolu kırık", "FURNITURE_DAMAGE"),
    ],
)
def test_shipped_model_is_sure_about_the_plainest_reports(text: str, code: str) -> None:
    # Sade bir cumle esigin altinda kalirsa bildirim gereksiz yere mudure duser
    loaded = load_classifier(CLASSIFIER_DIR)

    assert loaded is not None
    probabilities = loaded.pipeline.predict_proba([text])[0]
    assert loaded.pipeline.classes_[probabilities.argmax()] == code
    assert probabilities.max() >= float(MIN_CONFIDENCE_AUTO_DEFAULT)


def test_missing_model_means_rules_only(tmp_path: Path) -> None:
    assert load_classifier(tmp_path / "yok") is None


def test_model_from_another_sklearn_version_is_not_loaded(tmp_path: Path) -> None:
    # Farkli surumle pickle edilmis model sessizce yanlis sonuc verebilir: hic yuklenmez
    for name in ("model.joblib", "metrics.json"):
        shutil.copyfile(CLASSIFIER_DIR / name, tmp_path / name)
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    metrics["sklearn_version"] = "0.0.1"
    (tmp_path / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")

    assert load_classifier(tmp_path) is None
