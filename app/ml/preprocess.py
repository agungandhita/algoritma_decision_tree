import math
import re
from collections import Counter
from typing import Any

from sklearn.model_selection import train_test_split

FITUR = ['Interaksi Sosial', 'Regulasi Emosi', 'Empati', 'Kerja Sama']
LABEL_COL = 'label'
SKALA_VALID = {1, 2, 3, 4}
KOLOM_SKOR = ['IS1', 'IS2', 'IS3', 'RE1', 'RE2', 'RE3', 'EM1', 'EM2', 'EM3', 'KS1', 'KS2', 'KS3']

# Konstanta Pembagian Data — Rumus Slovin (N=200, e=5%)
# n = 200 / (1 + 200 × 0.05²) = 200 / 1.5 ≈ 133.33 → dibulatkan ke atas = 134
N_LATIH_SLOVIN = 134   # Data latih (dari rumus Slovin)
N_UJI_SLOVIN   = 61    # Data uji  = (200 - 134) - 5 simulasi = 61
N_SIMULASI     = 5     # Data simulasi prediksi C4.5 (baris 1-5 dataset asli)

# 5 baris pertama dataset asli (baris 1-5 -> S001-S005) disisihkan khusus untuk
# simulasi prediksi C4.5. Tidak pernah masuk data latih maupun data uji.
SIMULASI_KODE_SISWA = frozenset({'S001', 'S002', 'S003', 'S004', 'S005'})

# Periode monitoring bersifat tahunan; pencatatan dimulai 2026 (penilaian akhir
# semester genap 2026 untuk angkatan 2025).
PERIODE_AWAL = 2026
KODE_PERIODE_UTAMA = '2026'
ANGKATAN_UJI = 2025


def is_simulasi(kode_siswa: str | None) -> bool:
    """True bila kode siswa termasuk 5 data simulasi (S001-S005)."""
    return kode_siswa in SIMULASI_KODE_SISWA


def kat_interaksi_sosial(total: int) -> str:
    """Interaksi Sosial: Baik 9–12, Cukup 6–8, Kurang 3–5"""
    if total >= 9:
        return 'Baik'
    elif total >= 6:
        return 'Cukup'
    return 'Kurang'


def kat_regulasi_emosi(total: int) -> str:
    """Regulasi Emosi: Stabil 9–12, Labil 3–8"""
    return 'Stabil' if total >= 9 else 'Labil'


def kat_empati(total: int) -> str:
    """Empati: Tinggi 9–12, Rendah 3–8"""
    return 'Tinggi' if total >= 9 else 'Rendah'


def kat_kerja_sama(total: int) -> str:
    """Kerja Sama: Baik 9–12, Kurang 3–8"""
    return 'Baik' if total >= 9 else 'Kurang'


def konversi_kategori(row: dict[str, Any]) -> dict[str, Any]:
    """Hitung total dan kategorisasi dari 12 indikator skor."""
    total_IS = int(row['IS1']) + int(row['IS2']) + int(row['IS3'])
    total_RE = int(row['RE1']) + int(row['RE2']) + int(row['RE3'])
    total_EM = int(row['EM1']) + int(row['EM2']) + int(row['EM3'])
    total_KS = int(row['KS1']) + int(row['KS2']) + int(row['KS3'])

    return {
        'total_IS': total_IS,
        'total_RE': total_RE,
        'total_EM': total_EM,
        'total_KS': total_KS,
        'Interaksi Sosial': kat_interaksi_sosial(total_IS),
        'Regulasi Emosi': kat_regulasi_emosi(total_RE),
        'Empati': kat_empati(total_EM),
        'Kerja Sama': kat_kerja_sama(total_KS),
    }


def validasi_skor(row: dict[str, Any]) -> list[str]:
    """Validasi 12 skor indikator agar tidak kosong dan bernilai 1-4."""
    errors = []
    for k in KOLOM_SKOR:
        v = row.get(k)
        if v is None or v == '':
            errors.append(f"Indikator {k} tidak boleh kosong.")
        else:
            try:
                v_int = int(v)
                if v_int not in SKALA_VALID:
                    errors.append(f"Indikator {k} harus bernilai 1–4 (ditemukan: {v}).")
            except (ValueError, TypeError):
                errors.append(f"Indikator {k} harus berupa angka 1–4.")
    return errors


def penilaian_ke_fitur(p) -> dict[str, Any]:
    """Ekstraksi fitur dan label dari objek model Penilaian SQLAlchemy."""
    angkatan = 2025
    kelas = '-'
    kode_siswa = '-'

    if hasattr(p, 'siswa') and p.siswa:
        kode_siswa = getattr(p.siswa, 'kode_siswa', '-')
        kelas = getattr(p.siswa, 'kelas', '-')
        angkatan_attr = getattr(p.siswa, 'angkatan', None)
        if angkatan_attr:
            try:
                angkatan = int(angkatan_attr)
            except (ValueError, TypeError):
                pass
        elif kelas and kelas != '-':
            match = re.search(r'\d{4}', kelas)
            if match:
                angkatan = int(match.group(0))

    return {
        'Interaksi Sosial': p.kat_IS,
        'Regulasi Emosi': p.kat_RE,
        'Empati': p.kat_EM,
        'Kerja Sama': p.kat_KS,
        'label': p.label,
        'penilaian_id': p.id,
        'siswa_id': p.siswa_id,
        'kode_siswa': kode_siswa,
        'kelas': kelas,
        'angkatan': angkatan,
    }


def hitung_slovin(N: int, e: float = 0.05) -> int:
    """
    Rumus Slovin: n = N / (1 + N*e^2)
    N = jumlah populasi, e = batas kesalahan (default 5%)
    Untuk N=200, e=0.05 -> n = 200 / (1 + 200*0.0025) = 200 / 1.5 ≈ 133.33 -> 134
    """
    n = N / (1 + N * (e ** 2))
    return math.ceil(n)


def siapkan_dataset(
    penilaian_list,
    test_size: float | int | None = None,
    random_state: int = 42,
    target_angkatan_uji: int | None = 2025,
    n_latih_slovin: int = 134,
    n_uji_slovin: int = 61,
) -> tuple[list[dict], list[dict], dict[str, Any]]:
    """
    Menyiapkan dataset latih dan uji sesuai Rumus Slovin (Batas Kesalahan 5%).
    Populasi: 200 siswa → Slovin → 134 data latih.
    Sisa 200 - 134 = 66, dikurangi 5 data simulasi (S001-S005) → 61 data uji.
    Data simulasi SELALU disisihkan dan tidak dipakai untuk latih maupun uji.
    Data uji diambil dari Angkatan 2025 (jika tersedia ≥ 61 data).
    Jika data Angkatan 2025 < 61, diambil tambahan dari angkatan lain yang belum
    dipakai sebagai data latih maupun simulasi.

    Args:
        penilaian_list : list objek Penilaian (SQLAlchemy) berlabel.
        test_size      : diabaikan (Slovin digunakan). Dipertahankan untuk
                         kompatibilitas mundur.
        random_state   : seed acak untuk reproduktibilitas.
        target_angkatan_uji : angkatan prioritas untuk data uji (default 2025).
        n_latih_slovin : jumlah data latih dari Slovin (default 134).
        n_uji_slovin   : jumlah data uji efektif setelah dikurangi simulasi
                         (default 61 = 66 - 5 simulasi).
    """
    dataset_semua = [penilaian_ke_fitur(p) for p in penilaian_list if p.label]

    # Pisahkan 5 data simulasi (S001-S005) agar tidak pernah masuk data latih maupun data uji
    data_simulasi = [d for d in dataset_semua if is_simulasi(d.get('kode_siswa'))]
    dataset = [d for d in dataset_semua if not is_simulasi(d.get('kode_siswa'))]

    if len(dataset) < 5:
        raise ValueError(f"Jumlah data berlabel (di luar data simulasi) tidak mencukupi: {len(dataset)} baris (minimal 5).")

    # Pakai pembagian Slovin (134 latih : 61 uji) bila 195 data latih+uji tersedia penuh
    total = len(dataset)
    pakai_slovin = total >= (n_latih_slovin + n_uji_slovin)
    if pakai_slovin:
        n_uji = n_uji_slovin
    else:
        # Fallback proporsional jika dataset belum penuh 195
        if isinstance(test_size, float) and test_size is not None:
            n_uji = max(1, int(round(total * test_size)))
        elif isinstance(test_size, int) and test_size is not None:
            n_uji = int(test_size)
        else:
            n_uji = max(1, int(round(total * (n_uji_slovin / (n_latih_slovin + n_uji_slovin)))))

    # Bila diminta data uji dari angkatan tertentu (default 2025)
    pakai_angkatan_target = False
    if target_angkatan_uji is not None:
        dataset_target = [d for d in dataset if d.get('angkatan') == target_angkatan_uji]
        dataset_lain = [d for d in dataset if d.get('angkatan') != target_angkatan_uji]

        if len(dataset_target) >= n_uji:
            pakai_angkatan_target = True
            labels_target = [d[LABEL_COL] for d in dataset_target]
            counts_target = Counter(labels_target)
            bisa_stratify_target = all(c >= 2 for c in counts_target.values()) and len(counts_target) > 1

            idx_target = list(range(len(dataset_target)))
            if bisa_stratify_target:
                idx_latih_target, idx_uji_target = train_test_split(
                    idx_target, test_size=n_uji, random_state=random_state, stratify=labels_target
                )
            else:
                idx_latih_target, idx_uji_target = train_test_split(
                    idx_target, test_size=n_uji, random_state=random_state
                )

            data_uji = [dataset_target[i] for i in idx_uji_target]
            # Gabungkan sisa angkatan target + angkatan lain sebagai kandidat data latih
            kandidat_latih = dataset_lain + [dataset_target[i] for i in idx_latih_target]

            # Batasi data latih sesuai Slovin jika total lebih dari n_latih_slovin
            if len(kandidat_latih) > n_latih_slovin:
                labels_latih = [d[LABEL_COL] for d in kandidat_latih]
                counts_latih = Counter(labels_latih)
                bisa_stratify_latih = all(c >= 2 for c in counts_latih.values()) and len(counts_latih) > 1
                idx_kl = list(range(len(kandidat_latih)))
                n_ambil = n_latih_slovin
                if bisa_stratify_latih:
                    _, idx_latih_final = train_test_split(
                        idx_kl, test_size=n_ambil, random_state=random_state, stratify=labels_latih
                    )
                else:
                    _, idx_latih_final = train_test_split(
                        idx_kl, test_size=n_ambil, random_state=random_state
                    )
                data_latih = [kandidat_latih[i] for i in idx_latih_final]
            else:
                data_latih = kandidat_latih
        elif len(dataset_target) > 0:
            # Jika data angkatan target < n_uji, ambil semua data angkatan target
            # lalu lengkapi kekurangannya dari angkatan sebelumnya (yang belum dipakai)
            pakai_angkatan_target = True
            kekurangan = n_uji - len(dataset_target)
            dataset_sebelumnya = sorted(
                dataset_lain,
                key=lambda d: (d.get('angkatan') or 0),
                reverse=True
            )
            tambahan_uji = dataset_sebelumnya[:kekurangan]
            sisa_latih = dataset_sebelumnya[kekurangan:]
            data_uji = dataset_target + tambahan_uji

            if len(sisa_latih) > n_latih_slovin:
                labels_latih = [d[LABEL_COL] for d in sisa_latih]
                counts_latih = Counter(labels_latih)
                bisa_stratify_latih = all(c >= 2 for c in counts_latih.values()) and len(counts_latih) > 1
                idx_kl = list(range(len(sisa_latih)))
                if bisa_stratify_latih:
                    _, idx_latih_final = train_test_split(
                        idx_kl, test_size=n_latih_slovin, random_state=random_state, stratify=labels_latih
                    )
                else:
                    _, idx_latih_final = train_test_split(
                        idx_kl, test_size=n_latih_slovin, random_state=random_state
                    )
                data_latih = [sisa_latih[i] for i in idx_latih_final]
            else:
                data_latih = sisa_latih

    if not pakai_angkatan_target:
        labels = [d[LABEL_COL] for d in dataset]
        label_counts = Counter(labels)
        bisa_stratify = all(c >= 2 for c in label_counts.values()) and len(label_counts) > 1

        idx = list(range(len(dataset)))
        if bisa_stratify:
            idx_latih, idx_uji = train_test_split(
                idx, test_size=n_uji, random_state=random_state, stratify=labels
            )
        else:
            idx_latih, idx_uji = train_test_split(
                idx, test_size=n_uji, random_state=random_state
            )

        data_latih = [dataset[i] for i in idx_latih]
        data_uji = [dataset[i] for i in idx_uji]

    laporan = {
        'total': len(dataset_semua),
        'n_latih': len(data_latih),
        'n_uji': len(data_uji),
        'n_simulasi': len(data_simulasi),
        'kode_simulasi': sorted(d.get('kode_siswa', '') for d in data_simulasi),
        'metode_pembagian': 'Rumus Slovin (e=5%) – 134 Latih : 61 Uji (+ 5 Simulasi)' if pakai_slovin else 'Proporsional',
        'target_angkatan_uji': target_angkatan_uji if pakai_angkatan_target else None,
        'dist_latih': dict(Counter(d[LABEL_COL] for d in data_latih)),
        'dist_uji': dict(Counter(d[LABEL_COL] for d in data_uji)),
        'dist_uji_angkatan': dict(Counter(d.get('angkatan') for d in data_uji)),
        'dist_uji_kelas': dict(Counter(d.get('kelas') for d in data_uji)),
        'dist_latih_angkatan': dict(Counter(d.get('angkatan') for d in data_latih)),
        'stratified': True,
    }
    return data_latih, data_uji, laporan


def cek_dataset(penilaian_list) -> dict[str, Any]:
    """Cek kualitas dan ringkasan distribusi data penilaian."""
    total = len(penilaian_list)
    berlabel = [p for p in penilaian_list if p.label]
    tanpa_label = [p for p in penilaian_list if not p.label]

    return {
        'total': total,
        'berlabel': len(berlabel),
        'tanpa_label': len(tanpa_label),
        'dist_label': dict(Counter(p.label for p in berlabel)),
        'dist_IS': dict(Counter(p.kat_IS for p in penilaian_list)),
        'dist_RE': dict(Counter(p.kat_RE for p in penilaian_list)),
        'dist_EM': dict(Counter(p.kat_EM for p in penilaian_list)),
        'dist_KS': dict(Counter(p.kat_KS for p in penilaian_list)),
        'cukup_untuk_latih': len(berlabel) >= 5,
    }


