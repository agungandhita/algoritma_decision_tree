#!/usr/bin/env python3
"""
Migrasi NON-DESTRUKTIF: tambah kolom penilaian 12 indikator + prediksi C4.5 ke tabel `pengamatan`.

Aman dijalankan berulang (hanya menambah kolom yang belum ada, data lama tidak diubah).

Pemakaian:
  python scripts/migrasi_pengamatan_indikator.py
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from sqlalchemy import inspect, text  # noqa: E402

from app.models import db  # noqa: E402
from run import app  # noqa: E402

KOLOM_BARU = {
    **{k: 'SMALLINT NULL' for k in ('IS1', 'IS2', 'IS3', 'RE1', 'RE2', 'RE3', 'EM1', 'EM2', 'EM3', 'KS1', 'KS2', 'KS3')},
    'prediksi_c45': 'VARCHAR(30) NULL',
    'kepercayaan_c45': 'FLOAT NULL',
    'versi_model': 'VARCHAR(50) NULL',
}


def migrasi():
    with app.app_context():
        ada = {c['name'] for c in inspect(db.engine).get_columns('pengamatan')}
        tambah = [k for k in KOLOM_BARU if k not in ada]
        if not tambah:
            print('Tabel pengamatan sudah memiliki semua kolom baru. Tidak ada perubahan.')
            return
        for k in tambah:
            db.session.execute(text(f'ALTER TABLE pengamatan ADD COLUMN {k} {KOLOM_BARU[k]}'))
            print(f'  + kolom {k} ditambahkan')
        db.session.commit()
        print(f'Selesai: {len(tambah)} kolom ditambahkan.')


if __name__ == '__main__':
    migrasi()
