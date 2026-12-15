"""Prediksi C4.5 otomatis dari 12 skor indikator memakai model terbaru yang tersimpan."""
import json
import os
from typing import Any

import joblib
from flask import current_app

from app.ml.c45 import C45Classifier
from app.ml.preprocess import konversi_kategori
from app.models import LogModel


def muat_model_terbaru() -> tuple[Any, LogModel] | tuple[None, None]:
    """Muat classifier model terbaru dari file .joblib (folder app/ml/models) atau pohon_json."""
    model = LogModel.query.order_by(LogModel.created_at.desc()).first()
    if not model:
        return None, None

    clf = None
    path = os.path.join(current_app.root_path, 'ml', 'models', f'{model.versi_model}.joblib')
    if os.path.exists(path):
        try:
            clf = joblib.load(path)
        except Exception:
            clf = None
    if not clf and model.pohon_json:
        try:
            clf = C45Classifier.dari_dict(json.loads(model.pohon_json), versi_model=model.versi_model)
        except Exception:
            clf = None
    if not clf or not clf.root:
        return None, None
    return clf, model


def prediksi_dari_skor(skor: dict[str, Any]) -> dict[str, Any] | None:
    """Kembalikan {'prediksi', 'kepercayaan', 'versi_model'} atau None bila belum ada model."""
    clf, model = muat_model_terbaru()
    if not clf:
        return None
    kat = konversi_kategori(skor)
    row = {k: kat[k] for k in ('Interaksi Sosial', 'Regulasi Emosi', 'Empati', 'Kerja Sama')}
    pred, _path, conf = clf.predict_one(row)
    return {'prediksi': pred, 'kepercayaan': conf, 'versi_model': model.versi_model}
