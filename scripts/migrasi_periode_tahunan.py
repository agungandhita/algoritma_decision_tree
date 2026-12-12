#!/usr/bin/env python3
"""
Migrasi NON-DESTRUKTIF database lama -> periode monitoring TAHUNAN 2026.

Kapan dipakai: database masih berisi periode bulanan/semesteran (mis. "2024-01",
"Siklus 1..6") dan Anda tidak mau menghapus seluruh data lewat `seed.py`.

Yang dilakukan (urut):
  1. Pastikan master periode "2026" ada (tahunan, tahun ajaran 2025/2026).
  2. Pindahkan semua penilaian, pengamatan, dan hasil klasifikasi ke periode 2026.
     Karena satu siswa hanya boleh punya satu penilaian per periode, bila seorang siswa
     punya beberapa penilaian di periode lama, hanya yang terbaru yang dipertahankan.
     Penilaian lama yang bentrok BARU dihapus bila dipakai flag --hapus-duplikat.
  3. Tandai S001-S005 sebagai data simulasi (is_training = False); data lain berlabel
     = data latih/uji (is_training = True).
  4. Hapus master periode lama yang sudah kosong (yang masih terpakai hanya dinonaktifkan).

Pemakaian:
  python scripts/migrasi_periode_tahunan.py                    # dry-run (tidak mengubah apa pun)
  python scripts/migrasi_periode_tahunan.py --terapkan         # jalankan (backup JSON otomatis dulu)
  python scripts/migrasi_periode_tahunan.py --terapkan --hapus-duplikat

Setelah migrasi: buka menu Model BK -> "Latih Model" agar model dilatih ulang dengan
pembagian 134 latih : 61 uji (tanpa 5 data simulasi).
"""
import argparse
import os
import sys
from collections import defaultdict
from datetime import date

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.ml.preprocess import (  # noqa: E402
    KODE_PERIODE_UTAMA,
    PERIODE_AWAL,
    SIMULASI_KODE_SISWA,
)
from app.models import (  # noqa: E402
    HasilKlasifikasi,
    Pengamatan,
    Penilaian,
    Periode,
    Siswa,
    db,
)
from run import app  # noqa: E402


def _ambil_atau_buat_periode_2026() -> Periode:
    p = Periode.query.filter_by(kode_periode=KODE_PERIODE_UTAMA).first()
    if not p:
        p = Periode(
            kode_periode=KODE_PERIODE_UTAMA,
            nama_periode=f'Periode Tahun {PERIODE_AWAL}',
            bulan=12,
            tahun=PERIODE_AWAL,
            tahun_ajaran=f'{PERIODE_AWAL - 1}/{PERIODE_AWAL}',
            semester='Tahunan',
            tanggal_mulai=date(PERIODE_AWAL, 1, 1),
            tanggal_selesai=date(PERIODE_AWAL, 12, 31),
            is_active=True,
            deskripsi='Evaluasi tahunan 2026 (penilaian akhir semester genap, angkatan 2025)',
        )
        db.session.add(p)
        db.session.flush()
    else:
        p.nama_periode = f'Periode Tahun {PERIODE_AWAL}'
        p.bulan, p.tahun, p.semester = 12, PERIODE_AWAL, 'Tahunan'
        p.tahun_ajaran = f'{PERIODE_AWAL - 1}/{PERIODE_AWAL}'
        p.is_active = True
    return p


def _rencana_penilaian(periode_id: str):
    """Tentukan penilaian yang dipertahankan & yang bentrok (duplikat) per siswa."""
    per_siswa = defaultdict(list)
    for pn in Penilaian.query.all():
        per_siswa[pn.siswa_id].append(pn)

    dipertahankan, duplikat = [], []
    for _siswa_id, daftar in per_siswa.items():
        # Prioritas: yang sudah di 2026, lalu periode/created_at terbaru
        daftar.sort(
            key=lambda x: (x.periode_id == periode_id, str(x.periode), x.created_at or 0),
            reverse=True,
        )
        dipertahankan.append(daftar[0])
        duplikat.extend(daftar[1:])
    return dipertahankan, duplikat


def migrasi(terapkan: bool, hapus_duplikat: bool) -> int:
    with app.app_context():
        mode = 'TERAPKAN' if terapkan else 'DRY-RUN (tidak ada perubahan)'
        print(f'=== Migrasi periode tahunan {PERIODE_AWAL} — {mode} ===')

        periode_lama = Periode.query.filter(Periode.kode_periode != KODE_PERIODE_UTAMA).all()
        print(f'Periode lama ditemukan : {len(periode_lama)} -> '
              f'{", ".join(p.kode_periode for p in periode_lama) or "-"}')

        p2026 = Periode.query.filter_by(kode_periode=KODE_PERIODE_UTAMA).first()
        id_2026 = p2026.id if p2026 else ''
        dipertahankan, duplikat = _rencana_penilaian(id_2026)
        pindah = [p for p in dipertahankan if p.periode != KODE_PERIODE_UTAMA or p.periode_id != id_2026]
        print(f'Penilaian total        : {len(dipertahankan) + len(duplikat)}')
        print(f'  - dipindah ke {KODE_PERIODE_UTAMA}   : {len(pindah)}')
        print(f'  - bentrok (duplikat) : {len(duplikat)}')
        for d in duplikat[:10]:
            kode = d.siswa.kode_siswa if d.siswa else d.siswa_id
            print(f'      siswa {kode} periode {d.periode} (dibuat {d.created_at})')
        if len(duplikat) > 10:
            print(f'      ... dan {len(duplikat) - 10} lainnya')

        if duplikat and not hapus_duplikat:
            print('\nAda penilaian lama yang bentrok. Tanpa --hapus-duplikat migrasi tidak bisa '
                  'dilanjutkan (satu siswa = satu penilaian per periode).')
            if terapkan:
                return 1

        if not terapkan:
            print('\nDry-run selesai. Tambahkan --terapkan untuk menjalankan.')
            return 0

        # Backup JSON dulu (scripts/backup_db.py)
        try:
            from scripts.backup_db import backup
            print('\nMembuat backup JSON ke folder backups/ ...')
            backup()
        except Exception as e:  # backup gagal -> jangan lanjut mengubah data
            print(f'Backup gagal ({e}). Migrasi dibatalkan demi keamanan.')
            return 1

        try:
            p2026 = _ambil_atau_buat_periode_2026()

            # Hapus penilaian bentrok (beserta hasil klasifikasi; riwayat revisi ikut cascade)
            for d in duplikat:
                HasilKlasifikasi.query.filter_by(penilaian_id=d.id).delete()
                db.session.delete(d)
            db.session.flush()

            # Pindahkan penilaian yang dipertahankan + hasil klasifikasinya
            for pn in dipertahankan:
                pn.periode, pn.periode_id = p2026.kode_periode, p2026.id
                for hk in HasilKlasifikasi.query.filter_by(penilaian_id=pn.id).all():
                    hk.periode, hk.periode_id = p2026.kode_periode, p2026.id
            HasilKlasifikasi.query.filter(
                (HasilKlasifikasi.periode_id != p2026.id) | (HasilKlasifikasi.periode_id.is_(None))
            ).update({'periode': p2026.kode_periode, 'periode_id': p2026.id}, synchronize_session=False)
            n_hk = HasilKlasifikasi.query.filter_by(periode_id=p2026.id).count()

            # Pengamatan wali kelas
            n_peng = Pengamatan.query.filter(
                (Pengamatan.periode_id != p2026.id) | (Pengamatan.periode_id.is_(None))
                | (Pengamatan.periode != p2026.kode_periode)
            ).update({'periode': p2026.kode_periode, 'periode_id': p2026.id}, synchronize_session=False)

            # Data simulasi (S001-S005) bukan data latih/uji
            for pn in Penilaian.query.join(Siswa, Penilaian.siswa_id == Siswa.id).all():
                sim = pn.siswa.kode_siswa in SIMULASI_KODE_SISWA
                pn.is_training = bool(pn.label) and not sim

            db.session.flush()

            # Periode lama: hapus bila kosong, selain itu nonaktifkan
            dihapus, dinonaktifkan = 0, 0
            for pl in Periode.query.filter(Periode.kode_periode != KODE_PERIODE_UTAMA).all():
                masih_dipakai = (
                    Penilaian.query.filter_by(periode_id=pl.id).count()
                    + Pengamatan.query.filter_by(periode_id=pl.id).count()
                    + HasilKlasifikasi.query.filter_by(periode_id=pl.id).count()
                )
                if masih_dipakai:
                    pl.is_active = False
                    dinonaktifkan += 1
                else:
                    db.session.delete(pl)
                    dihapus += 1

            db.session.commit()
        except Exception as e:
            db.session.rollback()
            print(f'GAGAL, perubahan dibatalkan (rollback): {e}')
            return 1

        print('\nMigrasi selesai:')
        print(f'  - penilaian dipindah ke {KODE_PERIODE_UTAMA} : {len(pindah)}')
        print(f'  - penilaian bentrok dihapus   : {len(duplikat)}')
        print(f'  - hasil klasifikasi di 2026    : {n_hk}')
        print(f'  - pengamatan dipindah         : {n_peng}')
        print(f'  - periode lama dihapus/nonaktif: {dihapus}/{dinonaktifkan}')
        print('\nLangkah berikutnya: menu Model BK -> "Latih Model" (134 latih : 61 uji, '
              '5 simulasi disisihkan).')
        return 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--terapkan', action='store_true', help='jalankan perubahan (default: dry-run)')
    ap.add_argument('--hapus-duplikat', action='store_true',
                    help='hapus penilaian lama yang bentrok (siswa dengan >1 penilaian)')
    args = ap.parse_args()
    sys.exit(migrasi(args.terapkan, args.hapus_duplikat))
