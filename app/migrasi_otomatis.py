"""Penambahan kolom non-destruktif yang dijalankan otomatis saat aplikasi start (idempoten)."""
from sqlalchemy import inspect, text

KOLOM_PENGAMATAN = {
    **{k: 'SMALLINT NULL' for k in ('IS1', 'IS2', 'IS3', 'RE1', 'RE2', 'RE3', 'EM1', 'EM2', 'EM3', 'KS1', 'KS2', 'KS3')},
    'prediksi_c45': 'VARCHAR(30) NULL',
    'kepercayaan_c45': 'FLOAT NULL',
    'versi_model': 'VARCHAR(50) NULL',
}


def pastikan_kolom(db):
    """Tambahkan kolom yang belum ada pada tabel pengamatan. Data lama tidak diubah."""
    insp = inspect(db.engine)
    if 'pengamatan' not in insp.get_table_names():
        return []
    ada = {c['name'] for c in insp.get_columns('pengamatan')}
    ditambah = []
    for kolom, tipe in KOLOM_PENGAMATAN.items():
        if kolom not in ada:
            db.session.execute(text(f'ALTER TABLE pengamatan ADD COLUMN {kolom} {tipe}'))
            ditambah.append(kolom)
    if ditambah:
        db.session.commit()
    return ditambah
