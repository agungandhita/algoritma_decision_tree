#!/usr/bin/env python3
"""
Scripts: Rapikan Periode Monitoring
Fungsi: Menonaktifkan (is_active=False) periode 'Siklus'/'bulanan' yang tidak
diroute oleh tabel penilaian/pengamatan/hasil_klasifikasi.
Hanya menghapus periode yang TIDAJADI (tidak merujuk tabel mana pun).
Mode default: --dry-run (hanya laporan, tidak menyentuh DB).
Mode eksekusi: --apply (lakukan perubahan ke database).
"""
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.models import db, Periode, Penilaian, Pengamatan, HasilKlasifikasi, AturanC45, LogModel

def main():
    app = create_app('default')
    with app.app_context():
        arg = sys.argv[1] if len(sys.argv) > 1 else 'dry-run'

        if arg == '--apply':
            mode = "EKSEKUSI"
        elif arg == '--dry-run':
            mode = "DRY-RUN (tidak menyentuh DB)"
        else:
            print("Usage: python scripts/rapikan_periode.py [--apply | --dry-run]")
            print("Default: --dry-run")
            sys.exit(1)

        print(f"=== Rapikan Periode Monitoring ===")
        print(f"Mode: {mode}")
        print(f"Waktu: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print()

        # Ambil semua periode
        semua_periode = Periode.query.order_by(Periode.tahun.desc(), Periode.bulan.desc()).all()
        print(f"Total periode di database: {len(semua_periode)}")

        # Klasifikasi periode
        aktif = [p for p in semua_periode if p.is_active]
        nonaktif = [p for p in semua_periode if not p.is_active]

        print(f"• Periode aktif: {len(aktif)}")
        for p in aktif:
            # Cek referensi ke tabel lain
            penilaian = db.session.query(Penilaian).filter(
                (Penilaian.periode == p.kode_periode) | (Penilaian.periode_id == p.id)
            ).count()
            pengamatan = db.session.query(Pengamatan).filter(
                (Pengamatan.periode == p.kode_periode) | (Pengamatan.periode_id == p.id)
            ).count()
            hasil = db.session.query(HasilKlasifikasi).filter(
                HasilKlasifikasi.periode_id == p.id
            ).count()

            status_tautan = "✅ Tersedia" if (penilaian > 0 or pengamatan > 0 or hasil > 0) else "⚠️ Tidak Tersedia"

            print(f"  - {p.kode_periode}: {p.nama_periode} ({'Aktif' if p.is_active else 'Nonaktif'})")
            print(f"      → Penilaian: {penilaian}, Pengamatan: {pengamatan}, Hasil Klasifikasi: {hasil} [{status_tautan}]")

        print()
        print("=== ANALISIS: Periode yang BOLEH dinonaktifkan/hapus ===")

        # Cari periode non-aktif yang tidak terpakai
        for p in nonaktif:
            penilaian = db.session.query(Penilaian).filter(
                (Penilaian.periode == p.kode_periode) | (Penilaian.periode_id == p.id)
            ).count()
            pengamatan = db.session.query(Pengamatan).filter(
                (Pengamatan.periode == p.kode_periode) | (Pengamatan.periode_id == p.id)
            ).count()
            hasil = db.session.query(HasilKlasifikasi).filter(
                HasilKlasifikasi.periode_id == p.id
            ).count()

            if penilaian == 0 and pengamatan == 0 and hasil == 0:
                print(f"  ✅ {p.kode_periode}: {p.nama_periode} - BISA DIHAPUS (tidak terpakai)")
            else:
                print(f"  ⚠️ {p.kode_periode}: {p.nama_periode} - DITERUSKAN (terpakai: P={penilaian}, M={pengamatan}, H={hasil})")

        print()
        print("=== ANALISIS: Periode AKTIF yang BOLEH dinonaktifkan ===")

        for p in aktif:
            # Cek apakah periode ini adalah periode uji utama (2025-12)
            if p.kode_periode == '2025-12':
                print(f"  🔒 {p.kode_periode}: {p.nama_periode} - DITARUH (periode uji utama Angkatan 2025)")
                continue

            penilaian = db.session.query(Penilaian).filter(
                (Penilaian.periode == p.kode_periode) | (Penilaian.periode_id == p.id)
            ).count()
            pengamatan = db.session.query(Pengamatan).filter(
                (Pengamatan.periode == p.kode_periode) | (Pengamatan.periode_id == p.id)
            ).count()
            hasil = db.session.query(HasilKlasifikasi).filter(
                HasilKlasifikasi.periode_id == p.id
            ).count()

            if penilaian == 0 and pengamatan == 0 and hasil == 0:
                print(f"  ✅ {p.kode_periode}: {p.nama_periode} - BISA DINONAKTIFKAN (tidak terpakai)")
                if mode == "EKSEKUSI":
                    p.is_active = False
                    db.session.add(p)
                    db.session.commit()
                    print(f"         → Sudah dinonaktifkan di DB")
            else:
                print(f"  ⚠️ {p.kode_periode}: {p.nama_periode} - DITERUSKAN (terpakai: P={penilaian}, M={pengamatan}, H={hasil})")

        if mode == "EKSEKUSI":
            db.session.commit()
            print()
            print("✅ Perubahan berhasil disimpan ke database.")

        print()
        print("=== Selesai ===")

if __name__ == '__main__':
    main()
