import csv
import io
import json
import os
from collections import Counter
from datetime import datetime
from typing import Any

import joblib
import openpyxl
from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user
from werkzeug.utils import secure_filename
from xhtml2pdf import pisa

from app.auth.decorators import guru_bk_required
from app.ml.c45 import LABEL_BAIK, LABEL_PP, C45Classifier
from app.ml.preprocess import (
    ANGKATAN_UJI,
    FITUR,
    N_LATIH_SLOVIN,
    N_UJI_SLOVIN,
    SIMULASI_KODE_SISWA,
    is_simulasi,
    siapkan_dataset,
    validasi_skor,
)
from app.models import (
    AturanC45,
    AuditTrail,
    HasilKlasifikasi,
    LogModel,
    Pengamatan,
    Penilaian,
    Periode,
    RiwayatPenilaian,
    Siswa,
    catat_audit,
    db,
    gen_uuid,
)

bk_bp = Blueprint('bk', __name__)


def _parse_int(val: Any, default: int = 0) -> int:
    """Konversi nilai aman ke integer untuk menghindari kesalahan tipe data."""
    try:
        return int(val) if val is not None else default
    except (ValueError, TypeError):
        return default


def _penilaian_berlabel_latih_uji():
    """Penilaian berlabel yang boleh dipakai latih/uji (tanpa 5 data simulasi S001-S005)."""
    return (
        Penilaian.query.join(Siswa, Penilaian.siswa_id == Siswa.id)
        .filter(Penilaian.label.isnot(None), Siswa.kode_siswa.notin_(SIMULASI_KODE_SISWA))
        .all()
    )


def prediksikan_penilaian(penilaian: Penilaian, user_id: str | None = None) -> None:
    """Jalankan klasifikasi C4.5 otomatis untuk satu penilaian jika ada model aktif."""
    model_terbaru = LogModel.query.order_by(LogModel.created_at.desc()).first()
    if not model_terbaru:
        return

    try:
        clf = None
        model_path = os.path.join(current_app.root_path, 'static', 'models', f'{model_terbaru.versi_model}.joblib')
        if os.path.exists(model_path):
            try:
                clf = joblib.load(model_path)
            except Exception:
                clf = None

        if not clf and model_terbaru.pohon_json:
            try:
                tree_dict = json.loads(model_terbaru.pohon_json)
                clf = C45Classifier.dari_dict(tree_dict, versi_model=model_terbaru.versi_model)
            except Exception:
                clf = None

        if not clf or not clf.root:
            penilaian_berlabel = _penilaian_berlabel_latih_uji()
            if len(penilaian_berlabel) < 5:
                return
            data_latih, _, _ = siapkan_dataset(
                penilaian_berlabel,
                random_state=42,
                target_angkatan_uji=ANGKATAN_UJI,
                n_latih_slovin=N_LATIH_SLOVIN,
                n_uji_slovin=N_UJI_SLOVIN,
            )
            clf = C45Classifier(min_samples_split=2, max_depth=10)
            clf.fit(data_latih, FITUR, versi_model=model_terbaru.versi_model)
            model_terbaru.pohon_json = json.dumps(clf.pohon_ke_dict())
            os.makedirs(os.path.dirname(model_path), exist_ok=True)
            joblib.dump(clf, model_path)
            db.session.flush()

        row = {
            'Interaksi Sosial': penilaian.kat_IS,
            'Regulasi Emosi': penilaian.kat_RE,
            'Empati': penilaian.kat_EM,
            'Kerja Sama': penilaian.kat_KS
        }
        pred, path, conf = clf.predict_one(row)

        penilaian.model_id = model_terbaru.id
        penilaian.versi_model = model_terbaru.versi_model
        penilaian.prediksi_c45 = pred
        penilaian.kepercayaan_c45 = conf

        # Pastikan penilaian memiliki ID dan terdaftar di session
        if not penilaian.id:
            penilaian.id = gen_uuid()
        if penilaian not in db.session:
            db.session.add(penilaian)
        db.session.flush()

        hk = None
        if penilaian.id:
            hk = HasilKlasifikasi.query.filter_by(penilaian_id=penilaian.id).first()
        if not hk:
            hk = HasilKlasifikasi(
                penilaian_id=penilaian.id,
                siswa_id=penilaian.siswa_id,
                periode_id=penilaian.periode_id,
                periode=penilaian.periode,
                model_id=model_terbaru.id
            )
            db.session.add(hk)
        else:
            hk.penilaian_id = penilaian.id
            hk.siswa_id = penilaian.siswa_id
            hk.periode_id = penilaian.periode_id
            hk.periode = penilaian.periode
            hk.model_id = model_terbaru.id

        hk.versi_model = model_terbaru.versi_model
        hk.prediksi = pred
        hk.kepercayaan = conf
        hk.path_aturan = path
        hk.ditinjau_oleh = user_id
        hk.label_aktual = penilaian.label
        hk.is_tepat = (pred == penilaian.label) if penilaian.label else None
    except Exception as e:
        current_app.logger.warning(f"Gagal auto-klasifikasi C4.5: {e}")


@bk_bp.route('/')
@bk_bp.route('/dashboard')
@guru_bk_required
def dashboard():
    total_dinilai = Penilaian.query.count()
    total_baik = Penilaian.query.filter_by(label=LABEL_BAIK).count()
    total_pp = Penilaian.query.filter_by(label=LABEL_PP).count()
    model_terbaru = LogModel.query.order_by(LogModel.created_at.desc()).first()

    penilaian_terbaru = Penilaian.query.order_by(Penilaian.created_at.desc()).limit(5).all()

    # Hitung distribusi per aspek
    penilaian_all = Penilaian.query.all()
    dist_is = dict(Counter(p.kat_IS for p in penilaian_all))
    dist_re = dict(Counter(p.kat_RE for p in penilaian_all))
    dist_em = dict(Counter(p.kat_EM for p in penilaian_all))
    dist_ks = dict(Counter(p.kat_KS for p in penilaian_all))

    return render_template(
        'bk/dashboard.html',
        total_dinilai=total_dinilai,
        total_baik=total_baik,
        total_pp=total_pp,
        model_terbaru=model_terbaru,
        penilaian_terbaru=penilaian_terbaru,
        dist_is=dist_is,
        dist_re=dist_re,
        dist_em=dist_em,
        dist_ks=dist_ks,
    )


# ── Kelola Penilaian ─────────────────────────────────────────────────────────
@bk_bp.route('/penilaian')
@guru_bk_required
def penilaian_list():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '').strip()
    periode_id = request.args.get('periode_id', '').strip()
    periode = request.args.get('periode', '').strip()
    kelas = request.args.get('kelas', '').strip()
    angkatan = request.args.get('angkatan', type=int)
    label = request.args.get('label', '').strip()
    prediksi = request.args.get('prediksi', '').strip()
    simulasi = request.args.get('simulasi', '').strip()   # '' | 'ya' | 'tidak'

    # Join Siswa dan Periode untuk mendukung multi-periode filter lengkap
    query = Penilaian.query.join(Siswa, Penilaian.siswa_id == Siswa.id).outerjoin(Periode, Penilaian.periode_id == Periode.id)

    if search:
        query = query.filter((Siswa.kode_siswa.ilike(f'%{search}%')) | (Siswa.nama.ilike(f'%{search}%')))
    filter_periode = periode_id or periode
    if filter_periode:
        query = query.filter((Penilaian.periode_id == filter_periode) | (Penilaian.periode == filter_periode))
    if kelas:
        query = query.filter(Siswa.kelas == kelas)
    if angkatan:
        query = query.filter(Siswa.angkatan == angkatan)
    if label:
        query = query.filter(Penilaian.label == label)
    if prediksi:
        query = query.filter(Penilaian.prediksi_c45 == prediksi)
    if simulasi == 'ya':
        query = query.filter(Siswa.kode_siswa.in_(SIMULASI_KODE_SISWA))
    elif simulasi == 'tidak':
        query = query.filter(Siswa.kode_siswa.notin_(SIMULASI_KODE_SISWA))

    pagination = query.order_by(Penilaian.periode.desc(), Siswa.kode_siswa.asc()).paginate(page=page, per_page=20, error_out=False)

    # Hanya periode aktif yang ditampilkan di dropdown
    daftar_master_periode = Periode.query.filter_by(is_active=True).order_by(Periode.tahun.desc(), Periode.bulan.desc()).all()
    daftar_periode = [p.kode_periode for p in daftar_master_periode]
    daftar_kelas = [r[0] for r in db.session.query(Siswa.kelas).distinct().order_by(Siswa.kelas).all() if r[0]]
    daftar_angkatan = [r[0] for r in db.session.query(Siswa.angkatan).distinct().order_by(Siswa.angkatan.desc()).all() if r[0]]

    return render_template(
        'bk/penilaian.html',
        pagination=pagination,
        search=search,
        periode=filter_periode,
        periode_id=periode_id,
        kelas=kelas,
        angkatan=angkatan,
        label=label,
        prediksi=prediksi,
        simulasi=simulasi,
        simulasi_kode=sorted(SIMULASI_KODE_SISWA),
        daftar_master_periode=daftar_master_periode,
        daftar_periode=daftar_periode,
        daftar_kelas=daftar_kelas,
        daftar_angkatan=daftar_angkatan
    )


# ── Unduh Template Format Import Excel ───────────────────────────────────────
@bk_bp.route('/penilaian/template')
@guru_bk_required
def penilaian_template():
    wb = openpyxl.Workbook()
    ws = wb.active
    if ws is None:
        ws = wb.create_sheet(title="Format Import Penilaian")
    else:
        ws.title = "Format Import Penilaian"
    assert ws is not None

    headers = [
        'Nomor Induk', 'Nama Siswa', 'Kelas', 'Angkatan', 'Jenis Kelamin (L/P)',
        'IS1', 'IS2', 'IS3',
        'RE1', 'RE2', 'RE3',
        'EM1', 'EM2', 'EM3',
        'KS1', 'KS2', 'KS3',
        'Rekomendasi (Baik/Perlu Pendampingan)'
    ]
    ws.append(headers)

    # Contoh data baris 1
    sample = [
        '1001', 'Siswa Contoh 1', 'MM A 2025', 2025, 'L',
        3, 3, 3,
        4, 4, 3,
        3, 3, 4,
        4, 3, 3,
        'Baik'
    ]
    ws.append(sample)

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return send_file(
        output,
        download_name="Template_Import_Penilaian_SIMONSEM.xlsx",
        as_attachment=True,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


# ── Import Dataset Penilaian (Excel / CSV) ──────────────────────────────────
@bk_bp.route('/penilaian/import', methods=['GET', 'POST'])
@guru_bk_required
def penilaian_import():
    # Hanya periode aktif untuk impor
    daftar_master_periode = Periode.query.filter_by(is_active=True).order_by(Periode.tahun.desc(), Periode.bulan.desc()).all()
    periode_aktif = daftar_master_periode[0] if daftar_master_periode else None

    if request.method == 'POST':
        if 'berkas' not in request.files:
            flash('Tidak ada berkas yang dipilih.', 'danger')
            return redirect(request.url)

        file = request.files['berkas']
        if not file or not file.filename:
            flash('Nama berkas kosong. Silakan pilih berkas Excel (.xlsx/.xls) atau CSV.', 'danger')
            return redirect(request.url)

        raw_filename = file.filename
        filename = secure_filename(raw_filename)
        ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
        allowed_exts = current_app.config.get('ALLOWED_EXTENSIONS', {'xlsx', 'xls', 'csv'})

        if ext not in allowed_exts:
            flash(f'Tipe berkas .{ext} tidak diizinkan. Harap unggah berkas dengan format .xlsx, .xls, atau .csv.', 'danger')
            return redirect(request.url)

        # Cek ukuran berkas (Maks 5MB)
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        max_size = current_app.config.get('MAX_CONTENT_LENGTH', 5 * 1024 * 1024)
        if file_size > max_size:
            flash(f'Ukuran berkas ({file_size / (1024*1024):.2f} MB) melebihi batas maksimal 5 MB.', 'danger')
            return redirect(request.url)

        periode_id_input = request.form.get('periode_id', '').strip()
        periode_obj = Periode.query.get(periode_id_input) or periode_aktif
        if not periode_obj:
            flash('Periode penilaian tidak valid.', 'danger')
            return redirect(request.url)

        # Baca baris data
        rows_data = []
        try:
            if ext in {'xlsx', 'xls'}:
                wb = openpyxl.load_workbook(file.stream, data_only=True)
                ws = wb.active
                if ws is None:
                    flash('Lembar kerja (sheet) Excel tidak ditemukan.', 'warning')
                    return redirect(request.url)
                raw_rows = list(ws.iter_rows(values_only=True))
                if not raw_rows or len(raw_rows) < 2:
                    flash('Berkas Excel kosong atau tidak memiliki baris data.', 'warning')
                    return redirect(request.url)

                headers = [str(h).strip().upper() if h is not None else '' for h in raw_rows[0]]
                for r in raw_rows[1:]:
                    if any(cell is not None and str(cell).strip() != '' for cell in r):
                        row_dict = {}
                        for idx, h in enumerate(headers):
                            if idx < len(r):
                                row_dict[h] = r[idx]
                        rows_data.append(row_dict)
            else:
                stream = io.StringIO(file.stream.read().decode('utf-8-sig', errors='ignore'))
                reader = csv.DictReader(stream)
                for r in reader:
                    cleaned_r = {str(k).strip().upper(): v for k, v in r.items() if k}
                    if any(v is not None and str(v).strip() != '' for v in cleaned_r.values()):
                        rows_data.append(cleaned_r)
        except Exception as e:
            flash(f'Gagal membaca dan memproses berkas: {e}', 'danger')
            return redirect(request.url)

        if not rows_data:
            flash('Tidak ada baris data valid yang ditemukan pada berkas.', 'warning')
            return redirect(request.url)

        # Proses import per baris
        n_sukses = 0
        n_duplikat = 0
        n_gagal = 0
        laporan_validasi = []

        kolom_indikator = ['IS1','IS2','IS3','RE1','RE2','RE3','EM1','EM2','EM3','KS1','KS2','KS3']

        for baris_ke, r in enumerate(rows_data, start=2):
            # Cari pengenal siswa
            nomor_induk = str(r.get('NOMOR INDUK') or r.get('NIS') or r.get('NISN') or '').strip() or None
            nama = str(r.get('NAMA SISWA') or r.get('NAMA') or '').strip()
            kode_siswa = str(r.get('KODE SISWA') or r.get('KODE') or '').strip()
            kelas = str(r.get('KELAS') or r.get('ROMBEL') or 'MM A 2025').strip()
            angkatan_val = _parse_int(r.get('ANGKATAN'), 2025)
            jk = str(r.get('JENIS KELAMIN (L/P)') or r.get('JENIS KELAMIN') or r.get('JK') or 'L').strip().upper()
            if jk not in {'L', 'P'}:
                jk = 'L'

            # Validasi skor 12 variabel
            skor_data = {}
            for col in kolom_indikator:
                val = r.get(col)
                skor_data[col] = val

            errs = validasi_skor(skor_data)
            if errs:
                n_gagal += 1
                laporan_validasi.append(f"Baris {baris_ke} (Siswa: {nama or kode_siswa or '-'}): {', '.join(errs)}")
                continue

            # Cari atau buat Siswa
            siswa = None
            if kode_siswa:
                siswa = Siswa.query.filter_by(kode_siswa=kode_siswa).first()
            if not siswa and nomor_induk:
                siswa = Siswa.query.filter_by(nomor_induk=nomor_induk).first()
            if not siswa and nama:
                siswa = Siswa.query.filter_by(nama=nama).first()

            if not siswa:
                # Generate kode anonim otomatis S001, S002, dst.
                last_siswa = Siswa.query.order_by(Siswa.kode_siswa.desc()).first()
                if last_siswa and last_siswa.kode_siswa.startswith('S') and last_siswa.kode_siswa[1:].isdigit():
                    next_num = int(last_siswa.kode_siswa[1:]) + 1
                else:
                    next_num = Siswa.query.count() + 1
                auto_kode = f"S{next_num:03d}"

                siswa = Siswa(
                    kode_siswa=auto_kode,
                    nomor_induk=nomor_induk,
                    nama=nama or f"Siswa {auto_kode}",
                    kelas=kelas,
                    angkatan=angkatan_val,
                    jenis_kelamin=jk
                )
                db.session.add(siswa)
                db.session.flush()

            # Periksa duplikasi pada periode yang sama
            existing_penilaian = Penilaian.query.filter(
                Penilaian.siswa_id == siswa.id,
                (Penilaian.periode_id == periode_obj.id) | (Penilaian.periode == periode_obj.kode_periode)
            ).first()

            if existing_penilaian:
                n_duplikat += 1
                laporan_validasi.append(f"Baris {baris_ke}: Siswa {siswa.kode_siswa} sudah memiliki penilaian pada periode {periode_obj.nama_periode} (dilewati).")
                continue

            # Target rekomendasi label
            raw_label = str(r.get('REKOMENDASI (BAIK/PERLU PENDAMPINGAN)') or r.get('REKOMENDASI') or r.get('LABEL') or '').strip()
            label_bersih = None
            if 'perlu' in raw_label.lower():
                label_bersih = LABEL_PP
            elif 'baik' in raw_label.lower():
                label_bersih = LABEL_BAIK
            elif raw_label in {LABEL_BAIK, LABEL_PP}:
                label_bersih = raw_label

            penilaian = Penilaian(
                siswa_id=siswa.id,
                penilai_id=str(current_user.id),
                periode_id=periode_obj.id,
                periode=periode_obj.kode_periode,
                IS1=_parse_int(skor_data['IS1']),
                IS2=_parse_int(skor_data['IS2']),
                IS3=_parse_int(skor_data['IS3']),
                RE1=_parse_int(skor_data['RE1']),
                RE2=_parse_int(skor_data['RE2']),
                RE3=_parse_int(skor_data['RE3']),
                EM1=_parse_int(skor_data['EM1']),
                EM2=_parse_int(skor_data['EM2']),
                EM3=_parse_int(skor_data['EM3']),
                KS1=_parse_int(skor_data['KS1']),
                KS2=_parse_int(skor_data['KS2']),
                KS3=_parse_int(skor_data['KS3']),
                label=label_bersih,
                is_training=(label_bersih is not None),
                versi_revisi=1
            )
            penilaian.hitung_dan_kategorikan()
            db.session.add(penilaian)
            db.session.flush()
            prediksikan_penilaian(penilaian, user_id=str(current_user.id))

            n_sukses += 1

        catat_audit(
            aksi='IMPORT_DATASET',
            tabel='penilaian',
            record_id=f"import_{filename}",
            data_baru={'n_sukses': n_sukses, 'n_duplikat': n_duplikat, 'n_gagal': n_gagal, 'periode': periode_obj.kode_periode},
            keterangan=f"Guru BK mengimpor dataset {filename}: {n_sukses} sukses, {n_duplikat} duplikat, {n_gagal} gagal",
            user=current_user,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string
        )

        db.session.commit()

        if n_sukses > 0:
            flash(f'Import berhasil: {n_sukses} data penilaian siswa berhasil diimpor ke periode {periode_obj.nama_periode}.', 'success')
        if n_duplikat > 0:
            flash(f'{n_duplikat} data dilewati karena penilaian pada periode tersebut sudah ada.', 'info')
        if n_gagal > 0:
            flash(f'{n_gagal} baris data gagal divalidasi karena format/skor tidak sesuai rentang 1–4.', 'warning')

        return render_template(
            'bk/import_penilaian.html',
            daftar_master_periode=daftar_master_periode,
            periode_aktif=periode_aktif,
            laporan_validasi=laporan_validasi,
            hasil_import={'sukses': n_sukses, 'duplikat': n_duplikat, 'gagal': n_gagal}
        )

    return render_template(
        'bk/import_penilaian.html',
        daftar_master_periode=daftar_master_periode,
        periode_aktif=periode_aktif,
        laporan_validasi=None,
        hasil_import=None
    )


@bk_bp.route('/penilaian/tambah', methods=['GET', 'POST'])
@guru_bk_required
def penilaian_tambah():
    daftar_siswa = Siswa.query.filter_by(is_active=True).order_by(Siswa.kode_siswa).all()
    # Hanya periode aktif untuk form tambah
    daftar_master_periode = Periode.query.filter_by(is_active=True).order_by(Periode.tahun.desc(), Periode.bulan.desc()).all()
    periode_aktif = daftar_master_periode[0] if daftar_master_periode else None

    if request.method == 'POST':
        siswa_id = request.form.get('siswa_id', '').strip()
        periode_input = request.form.get('periode_id', '').strip() or request.form.get('periode', '').strip()
        label = request.form.get('label', '').strip() or None

        form_data = {k: request.form.get(k) for k in ['IS1','IS2','IS3','RE1','RE2','RE3','EM1','EM2','EM3','KS1','KS2','KS3']}
        errors = validasi_skor(form_data)

        if not siswa_id:
            errors.append('Siswa wajib dipilih.')

        # Resolve Periode Object
        periode_obj = None
        if periode_input:
            periode_obj = Periode.query.get(periode_input) or Periode.query.filter_by(kode_periode=periode_input).first()
        if not periode_obj:
            periode_obj = periode_aktif

        if not periode_obj:
            errors.append('Periode penilaian tidak valid.')

        # Cek apakah siswa sudah dinilai pada periode ini (Cegah Duplikasi Siswa-Periode)
        if siswa_id and periode_obj:
            sudah_ada = Penilaian.query.filter(
                Penilaian.siswa_id == siswa_id,
                (Penilaian.periode_id == periode_obj.id) | (Penilaian.periode == periode_obj.kode_periode)
            ).first()
            if sudah_ada:
                siswa_obj = Siswa.query.get(siswa_id)
                kode_s = siswa_obj.kode_siswa if siswa_obj else siswa_id
                errors.append(f'Siswa {kode_s} sudah memiliki penilaian pada periode {periode_obj.nama_periode}. Silakan gunakan tombol Revisi jika ingin memperbarui nilai.')

        if errors or not periode_obj:
            if not periode_obj:
                errors.append('Periode penilaian tidak valid.')
            for err in errors:
                flash(err, 'danger')
            return render_template(
                'bk/form_penilaian.html',
                daftar_siswa=daftar_siswa,
                daftar_master_periode=daftar_master_periode,
                periode_aktif=periode_aktif,
                edit=False
            )

        assert periode_obj is not None

        siswa_obj = Siswa.query.get(siswa_id)
        kode_siswa = siswa_obj.kode_siswa if siswa_obj else siswa_id
        penilai_id_val = str(getattr(current_user, 'id', ''))

        penilaian = Penilaian(
            siswa_id=siswa_id,
            penilai_id=penilai_id_val,
            periode_id=periode_obj.id,
            periode=periode_obj.kode_periode,
            IS1=_parse_int(form_data.get('IS1')),
            IS2=_parse_int(form_data.get('IS2')),
            IS3=_parse_int(form_data.get('IS3')),
            RE1=_parse_int(form_data.get('RE1')),
            RE2=_parse_int(form_data.get('RE2')),
            RE3=_parse_int(form_data.get('RE3')),
            EM1=_parse_int(form_data.get('EM1')),
            EM2=_parse_int(form_data.get('EM2')),
            EM3=_parse_int(form_data.get('EM3')),
            KS1=_parse_int(form_data.get('KS1')),
            KS2=_parse_int(form_data.get('KS2')),
            KS3=_parse_int(form_data.get('KS3')),
            label=label,
            is_training=(label is not None) and not is_simulasi(kode_siswa),
            versi_revisi=1
        )
        penilaian.hitung_dan_kategorikan()
        db.session.add(penilaian)
        db.session.flush()

        prediksikan_penilaian(penilaian, user_id=penilai_id_val)

        # Audit Trail
        catat_audit(
            aksi='TAMBAH',
            tabel='penilaian',
            record_id=penilaian.id,
            data_baru=penilaian.to_snapshot_dict(),
            keterangan=f"Penambahan penilaian baru siswa {kode_siswa} periode {periode_obj.nama_periode}",
            user=current_user,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string
        )

        db.session.commit()
        flash(f'Penilaian siswa {kode_siswa} periode {periode_obj.nama_periode} berhasil disimpan.', 'success')
        return redirect(url_for('bk.penilaian_list'))

    return render_template(
        'bk/form_penilaian.html',
        daftar_siswa=daftar_siswa,
        daftar_master_periode=daftar_master_periode,
        periode_aktif=periode_aktif,
        edit=False
    )


@bk_bp.route('/penilaian/<id>')
@guru_bk_required
def penilaian_detail(id):
    p = Penilaian.query.get_or_404(id)
    klasifikasi = HasilKlasifikasi.query.filter_by(penilaian_id=p.id).first()
    daftar_pengamatan = Pengamatan.query.filter_by(siswa_id=p.siswa_id).order_by(Pengamatan.created_at.desc()).all()
    riwayat_revisi = p.riwayat_revisi.order_by(RiwayatPenilaian.revisi_ke.desc()).all()
    return render_template(
        'bk/detail_penilaian.html',
        p=p,
        klasifikasi=klasifikasi,
        daftar_pengamatan=daftar_pengamatan,
        riwayat_revisi=riwayat_revisi
    )


@bk_bp.route('/penilaian/<id>/simulasi', methods=['POST'])
@guru_bk_required
def penilaian_simulasi(id):
    """Coba prediksi C4.5 untuk salah satu dari 5 data simulasi (S001-S005).

    Hanya menyimpan hasil prediksi; tidak mengubah data latih/uji maupun melatih ulang model.
    """
    p = Penilaian.query.get_or_404(id)
    if not p.is_simulasi:
        flash('Prediksi simulasi hanya tersedia untuk 5 data simulasi (S001–S005).', 'warning')
        return redirect(url_for('bk.penilaian_list'))

    if not LogModel.query.first():
        flash('Belum ada model C4.5 yang dilatih. Latih model terlebih dahulu.', 'warning')
        return redirect(url_for('bk.model_index'))

    prediksikan_penilaian(p, user_id=str(getattr(current_user, 'id', '')))

    catat_audit(
        aksi='SIMULASI_PREDIKSI',
        tabel='penilaian',
        record_id=p.id,
        keterangan=f"Simulasi prediksi C4.5 siswa {p.siswa.kode_siswa}: {p.prediksi_c45} (label aktual: {p.label or '-'})",
        user=current_user,
        ip_address=request.remote_addr,
        user_agent=request.user_agent.string
    )
    db.session.commit()
    flash(
        f'Simulasi {p.siswa.kode_siswa}: prediksi C4.5 = {p.prediksi_c45} '
        f'(label aktual: {p.label or "-"}, model {p.versi_model}).',
        'success'
    )
    return redirect(url_for('bk.penilaian_list', simulasi='ya'))


# ── Catatan Pengamatan Wali Kelas untuk Guru BK ─────────────────────────────
@bk_bp.route('/catatan-walikelas')
@guru_bk_required
def catatan_walikelas_list():
    page = request.args.get('page', 1, type=int)
    periode = request.args.get('periode', '').strip()
    kelas = request.args.get('kelas', '').strip()

    query = Pengamatan.query.join(Siswa)
    if periode:
        query = query.filter(Pengamatan.periode == periode)
    if kelas:
        query = query.filter(Siswa.kelas == kelas)

    pagination = query.order_by(Pengamatan.created_at.desc()).paginate(page=page, per_page=20, error_out=False)

    daftar_periode = [r[0] for r in db.session.query(Pengamatan.periode).distinct().order_by(Pengamatan.periode.desc()).all() if r[0]]
    daftar_kelas = [r[0] for r in db.session.query(Siswa.kelas).distinct().order_by(Siswa.kelas).all() if r[0]]

    return render_template(
        'bk/catatan_walikelas.html',
        pagination=pagination,
        periode=periode,
        kelas=kelas,
        daftar_periode=daftar_periode,
        daftar_kelas=daftar_kelas
    )


@bk_bp.route('/penilaian/<id>/edit', methods=['GET', 'POST'])
@guru_bk_required
def penilaian_edit(id):
    p = Penilaian.query.get_or_404(id)
    daftar_master_periode = Periode.query.order_by(Periode.tahun.desc(), Periode.bulan.desc()).all()

    if request.method == 'POST':
        alasan_revisi = request.form.get('alasan_revisi', '').strip()
        label = request.form.get('label', '').strip() or None

        form_data = {k: request.form.get(k) for k in ['IS1','IS2','IS3','RE1','RE2','RE3','EM1','EM2','EM3','KS1','KS2','KS3']}
        errors = validasi_skor(form_data)

        if not alasan_revisi:
            errors.append('Alasan revisi wajib diisi untuk menjaga akuntabilitas audit riwayat penilaian.')

        if errors:
            for err in errors:
                flash(err, 'danger')
            return render_template('bk/form_penilaian.html', p=p, daftar_master_periode=daftar_master_periode, edit=True)

        # 1. Simpan Snapshot Lama ke RiwayatPenilaian SEBELUM update!
        snapshot_lama = p.to_snapshot_dict()
        user_id_val = str(getattr(current_user, 'id', ''))
        p.simpan_riwayat_revisi(direvisi_oleh_id=user_id_val, alasan=alasan_revisi)

        # 2. Perbarui 12 Skor Indikator Baru
        p.IS1 = _parse_int(form_data.get('IS1'))
        p.IS2 = _parse_int(form_data.get('IS2'))
        p.IS3 = _parse_int(form_data.get('IS3'))
        p.RE1 = _parse_int(form_data.get('RE1'))
        p.RE2 = _parse_int(form_data.get('RE2'))
        p.RE3 = _parse_int(form_data.get('RE3'))
        p.EM1 = _parse_int(form_data.get('EM1'))
        p.EM2 = _parse_int(form_data.get('EM2'))
        p.EM3 = _parse_int(form_data.get('EM3'))
        p.KS1 = _parse_int(form_data.get('KS1'))
        p.KS2 = _parse_int(form_data.get('KS2'))
        p.KS3 = _parse_int(form_data.get('KS3'))
        p.label = label
        p.is_training = (label is not None) and not p.is_simulasi

        p.hitung_dan_kategorikan()

        # 3. Jalankan auto-reklasifikasi C4.5
        prediksikan_penilaian(p, user_id=user_id_val)

        # 4. Catat Audit Trail
        catat_audit(
            aksi='REVISI',
            tabel='penilaian',
            record_id=p.id,
            data_lama=snapshot_lama,
            data_baru=p.to_snapshot_dict(),
            keterangan=f"Revisi penilaian ke-{p.versi_revisi} oleh {current_user.nama_lengkap}. Alasan: {alasan_revisi}",
            user=current_user,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string
        )

        db.session.commit()

        siswa_obj = Siswa.query.get(p.siswa_id)
        kode_siswa = siswa_obj.kode_siswa if siswa_obj else p.siswa_id
        flash(f'Penilaian siswa {kode_siswa} berhasil direvisi (Versi ke-{p.versi_revisi}). Riwayat sebelumnya tersimpan di arsip audit.', 'success')
        return redirect(url_for('bk.penilaian_detail', id=p.id))

    return render_template('bk/form_penilaian.html', p=p, daftar_master_periode=daftar_master_periode, edit=True)


@bk_bp.route('/penilaian/<id>/hapus', methods=['POST'])
@guru_bk_required
def penilaian_hapus(id):
    p = Penilaian.query.get_or_404(id)
    snapshot = p.to_snapshot_dict()
    kode_siswa = p.siswa.kode_siswa if p.siswa else p.siswa_id

    catat_audit(
        aksi='HAPUS',
        tabel='penilaian',
        record_id=p.id,
        data_lama=snapshot,
        keterangan=f"Penghapusan data penilaian siswa {kode_siswa} periode {p.periode}",
        user=current_user,
        ip_address=request.remote_addr,
        user_agent=request.user_agent.string
    )

    HasilKlasifikasi.query.filter_by(penilaian_id=p.id).delete()
    db.session.delete(p)
    db.session.commit()
    flash(f'Data penilaian siswa {kode_siswa} berhasil dihapus.', 'info')
    return redirect(url_for('bk.penilaian_list'))


# ── Model C4.5 & Pelatihan ──────────────────────────────────────────────────
@bk_bp.route('/model')
@guru_bk_required
def model_index():
    riwayat_model = LogModel.query.order_by(LogModel.created_at.desc()).all()
    penilaian_berlabel = len(_penilaian_berlabel_latih_uji())
    aturan_aktif = AturanC45.query.count()

    model_aktif = riwayat_model[0] if riwayat_model else None
    confusion_dict = {}
    metrik_detail_dict = {}
    dist_latih_dict = {}
    dist_uji_dict = {}
    detail_uji_list = []
    param_split_dict = {}

    if model_aktif:
        if model_aktif.confusion_matrix:
            try:
                confusion_dict = json.loads(model_aktif.confusion_matrix)
            except (ValueError, TypeError):
                confusion_dict = {}

        if getattr(model_aktif, 'metrik_detail', None):
            try:
                metrik_detail_dict = json.loads(model_aktif.metrik_detail)
            except (ValueError, TypeError):
                metrik_detail_dict = {}

        if getattr(model_aktif, 'dist_latih', None):
            try:
                dist_latih_dict = json.loads(model_aktif.dist_latih)
            except (ValueError, TypeError):
                dist_latih_dict = {}

        if getattr(model_aktif, 'dist_uji', None):
            try:
                dist_uji_dict = json.loads(model_aktif.dist_uji)
            except (ValueError, TypeError):
                dist_uji_dict = {}

        if getattr(model_aktif, 'detail_data_uji', None):
            try:
                detail_uji_list = json.loads(model_aktif.detail_data_uji)
            except (ValueError, TypeError):
                detail_uji_list = []

        if getattr(model_aktif, 'parameter_split', None):
            try:
                param_split_dict = json.loads(model_aktif.parameter_split)
            except (ValueError, TypeError):
                param_split_dict = {}

    return render_template(
        'bk/model.html',
        riwayat_model=riwayat_model,
        penilaian_berlabel=penilaian_berlabel,
        aturan_aktif=aturan_aktif,
        model_aktif=model_aktif,
        confusion_dict=confusion_dict,
        metrik_detail_dict=metrik_detail_dict,
        dist_latih_dict=dist_latih_dict,
        dist_uji_dict=dist_uji_dict,
        detail_uji_list=detail_uji_list,
        param_split_dict=param_split_dict
    )

@bk_bp.route('/model/<versi>/pohon')
@guru_bk_required
def model_pohon(versi):

    log = LogModel.query.filter_by(versi_model=versi).first_or_404()
    tree_dict = {}
    tree_text = ""

    # Baca langsung dari representasi pohon tersimpan (pohon_json) tanpa melatih ulang di memori
    if log.pohon_json:
        try:
            tree_dict = json.loads(log.pohon_json)
            clf = C45Classifier.dari_dict(tree_dict, versi_model=versi)
            tree_text = clf.pohon_ke_teks()
        except Exception:
            tree_dict = {}
            tree_text = ""

    if not tree_dict:
        penilaian_list = _penilaian_berlabel_latih_uji()
        if penilaian_list and len(penilaian_list) >= 5:
            data_latih, _, _ = siapkan_dataset(
                penilaian_list,
                random_state=42,
                target_angkatan_uji=ANGKATAN_UJI,
                n_latih_slovin=N_LATIH_SLOVIN,
                n_uji_slovin=N_UJI_SLOVIN,
            )
            clf = C45Classifier(min_samples_split=2, max_depth=10)
            clf.fit(data_latih, FITUR, versi_model=versi)
            tree_dict = clf.pohon_ke_dict()
            tree_text = clf.pohon_ke_teks()
            log.pohon_json = json.dumps(tree_dict)
            db.session.commit()

    tabel_akar = None
    penilaian_list = _penilaian_berlabel_latih_uji()
    if penilaian_list and len(penilaian_list) >= 5:
        try:
            data_latih, _, _ = siapkan_dataset(
                penilaian_list,
                random_state=42,
                target_angkatan_uji=ANGKATAN_UJI,
                n_latih_slovin=N_LATIH_SLOVIN,
                n_uji_slovin=N_UJI_SLOVIN,
            )
            tabel_akar = C45Classifier.hitung_perhitungan_simpul_akar(data_latih, FITUR)
        except Exception as e:
            current_app.logger.warning(f"Gagal hitung tabel akar: {e}")

    return render_template(
        'bk/pohon.html',
        versi=versi,
        tree_json=json.dumps(tree_dict),
        tree_text=tree_text,
        tabel_akar=tabel_akar,
        log=log
    )


@bk_bp.route('/model/<versi>/aturan')
@guru_bk_required
def model_aturan(versi):
    daftar_aturan = AturanC45.query.filter_by(versi_model=versi).order_by(AturanC45.no_aturan).all()
    log = LogModel.query.filter_by(versi_model=versi).first()
    return render_template('bk/aturan.html', versi=versi, daftar_aturan=daftar_aturan, log=log)


# ── Model C4.5 & Pelatihan ──────────────────────────────────────────────────
@bk_bp.route('/model/latih', methods=['POST'])
@guru_bk_required
def model_latih():
    # Latih model C4.5 jika sudah ada data berlabel sufficient
    # 5 data simulasi (S001-S005) tidak ikut dilatih maupun diuji
    penilaian_list = _penilaian_berlabel_latih_uji()
    
    if len(penilaian_list) < 5:
        flash(f'Jumlah data berlabel tidak cukup ({len(penilaian_list)}). Butuh minimal 5 data untuk melatih model.', 'danger')
        return redirect(url_for('bk.model_index'))
    
    try:
        # Pembagian data menggunakan Rumus Slovin (e=5%):
        # N=200 → n_latih=134 (Slovin), n_uji=61 (sisa 66 dikurangi 5 simulasi Bab 3)
        # Data uji diambil dari Angkatan 2025 secara prioritas
        data_latih, data_uji, lap = siapkan_dataset(
            penilaian_list,
            random_state=42,
            target_angkatan_uji=ANGKATAN_UJI,
            n_latih_slovin=N_LATIH_SLOVIN,
            n_uji_slovin=N_UJI_SLOVIN,
        )
    except (ValueError, RuntimeError) as e:
        flash(f'Gagal membagi data latih dan uji: {e!s}', 'danger')
        return redirect(url_for('bk.model_index'))
    
    from datetime import datetime
    versi = f"v{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    # Latih model C4.5 pada data latih (Slovin 134)
    clf = C45Classifier(min_samples_split=2, max_depth=10)
    clf.fit(data_latih, FITUR, versi_model=versi)
    
    # Simpan model ke file .joblib untuk persistensi dan inspeksi offline
    models_dir = os.path.join(current_app.root_path, 'static', 'models')
    os.makedirs(models_dir, exist_ok=True)
    model_path = os.path.join(models_dir, f'{versi}.joblib')
    joblib.dump(clf, model_path)
    
    # Evaluasi pada data uji (61 dari Angkatan 2025)
    y_true = [d['label'] for d in data_uji]
    preds = clf.predict(data_uji)
    y_pred = [p[0] for p in preds]
    
    metrik = C45Classifier.evaluasi(y_true, y_pred)
    
    # Rincian Data Uji (confusion matrix per siswa)
    detail_uji = []
    for i, d in enumerate(data_uji, start=1):
        pred, path, conf = clf.predict_one(d)
        is_benar = (pred == d['label'])
        detail_uji.append({
            'no': i,
            'kode_siswa': d.get('kode_siswa', '-'),
            'kelas': d.get('kelas', '-'),
            'angkatan': d.get('angkatan', 2025),
            'IS': d.get('Interaksi Sosial', '-'),
            'RE': d.get('Regulasi Emosi', '-'),
            'EM': d.get('Empati', '-'),
            'KS': d.get('Kerja Sama', '-'),
            'label_aktual': d['label'],
            'prediksi': pred,
            'kepercayaan': conf,
            'is_benar': is_benar,
            'path_aturan': path
        })
    
    # Simpan Aturan JIKA-MAKA ke tabel
    for r in clf.aturan:
        aturan = AturanC45(
            versi_model=versi,
            no_aturan=r['no_aturan'],
            kondisi=r['kondisi'],
            prediksi=r['prediksi'],
            support=r['support'],
            confidence=r['confidence']
        )
        db.session.add(aturan)
    
    # Simpan Log Model ke database
    from datetime import datetime
    dilatih_oleh_id = getattr(current_user, 'id', None)
    log = LogModel(
        versi_model=versi,
        n_latih=len(data_latih),
        n_uji=len(data_uji),
        angkatan_uji=lap.get('target_angkatan_uji') or 2025,
        akurasi=metrik['akurasi'],
        presisi=metrik['presisi'],
        recall=metrik['recall'],
        f1_score=metrik['f1_score'],
        confusion_matrix=json.dumps(metrik['confusion_matrix']),
        metrik_detail=json.dumps(metrik),
        pohon_json=json.dumps(clf.pohon_ke_dict()),
        n_aturan=len(clf.aturan),
        kedalaman_pohon=clf.depth(),
        versi_algoritma="C4.5 (Quinlan, 1993)",
        dist_latih=json.dumps(lap.get('dist_latih', {})),
        dist_uji=json.dumps(lap.get('dist_uji', {})),
        fitur_masukan=json.dumps(FITUR),
        parameter_split=json.dumps({
            'metode': 'Rumus Slovin (e=5%)',
            'n_latih': N_LATIH_SLOVIN,
            'n_uji': N_UJI_SLOVIN,
            'random_state': 42,
            'stratified': True,
            'target_angkatan_uji': 2025,
            'file_model': f'{versi}.joblib'
        }),
        detail_data_uji=json.dumps(detail_uji),
        dilatih_oleh=dilatih_oleh_id
    )
    db.session.add(log)
    db.session.commit()
    
    flash(
        f'Model C4.5 ({versi}) berhasil dilatih! '
        f'Data Latih: {len(data_latih)} (Slovin), Data Uji Angkatan 2025: {len(data_uji)}. '
        f'Akurasi: {metrik["akurasi"]*100:.1f}%, Presisi: {metrik["presisi"]*100:.1f}%, '
        f'Recall: {metrik["recall"]*100:.1f}%, F1-Score: {metrik["f1_score"]*100:.1f}%. '
        f'{len(clf.aturan)} Aturan JIKA-MAKA terbentuk. File model: {versi}.joblib',
        'success'
    )
    return redirect(url_for('bk.model_index'))


# Route Unduh Model .joblib (hanya untuk download file)
@bk_bp.route('/model/<versi>/download')
@guru_bk_required
def download_model(versi):
    # Validasi nama versi agar aman dari path traversal
    import re
    if not re.match(r'^v\d{8}_\d{6}$', versi):
        flash('Nama versi model tidak valid.', 'danger')
        return redirect(url_for('bk.model_index'))
    
    model_path = os.path.join(current_app.root_path, 'static', 'models', f'{versi}.joblib')
    if not os.path.exists(model_path):
        flash('File model tidak ditemukan.', 'danger')
        return redirect(url_for('bk.model_index'))
    
    return send_file(
        model_path,
        download_name=f'{versi}.joblib',
        as_attachment=True,
        mimetype='application/octet-stream')
    

# ── Klasifikasi ──────────────────────────────────────────────────────────────
@bk_bp.route('/klasifikasi')
@guru_bk_required
def klasifikasi_index():
    daftar_periode = [r[0] for r in db.session.query(Penilaian.periode).distinct().order_by(Penilaian.periode.desc()).all() if r[0]]
    periode_aktif = request.args.get('periode', daftar_periode[0] if daftar_periode else '')

    penilaian_query = Penilaian.query.join(Siswa).outerjoin(HasilKlasifikasi)
    if periode_aktif:
        penilaian_query = penilaian_query.filter(Penilaian.periode == periode_aktif)

    daftar_penilaian = penilaian_query.order_by(Siswa.kode_siswa).all()
    model_terbaru = LogModel.query.order_by(LogModel.created_at.desc()).first()

    return render_template(
        'bk/klasifikasi.html',
        daftar_penilaian=daftar_penilaian,
        daftar_periode=daftar_periode,
        periode_aktif=periode_aktif,
        model_terbaru=model_terbaru
    )


@bk_bp.route('/klasifikasi/jalankan', methods=['POST'])
@guru_bk_required
def klasifikasi_jalankan():
    periode = request.form.get('periode', '').strip()
    model_terbaru = LogModel.query.order_by(LogModel.created_at.desc()).first()

    if not model_terbaru:
        flash('Belum ada model C4.5 yang dilatih. Silakan latih model terlebih dahulu.', 'warning')
        return redirect(url_for('bk.model_index'))

    # Muat classifier dari file .joblib atau pohon_json tersimpan
    clf = None
    model_path = os.path.join(current_app.root_path, 'static', 'models', f'{model_terbaru.versi_model}.joblib')
    if os.path.exists(model_path):
        try:
            clf = joblib.load(model_path)
        except Exception:
            clf = None

    if not clf and model_terbaru.pohon_json:
        try:
            tree_dict = json.loads(model_terbaru.pohon_json)
            clf = C45Classifier.dari_dict(tree_dict, versi_model=model_terbaru.versi_model)
        except Exception:
            clf = None

    if not clf or not clf.root:
        penilaian_berlabel = _penilaian_berlabel_latih_uji()
        if len(penilaian_berlabel) < 5:
            flash(f'Jumlah data berlabel tidak cukup ({len(penilaian_berlabel)}) untuk membangun model klasifikasi. Minimal 5 data berlabel diperlukan.', 'danger')
            return redirect(url_for('bk.model_index'))
        try:
            data_latih, _, _ = siapkan_dataset(
                penilaian_berlabel,
                random_state=42,
                target_angkatan_uji=ANGKATAN_UJI,
                n_latih_slovin=N_LATIH_SLOVIN,
                n_uji_slovin=N_UJI_SLOVIN,
            )
        except (ValueError, RuntimeError) as e:
            flash(f'Gagal membangun data latih: {e!s}', 'danger')
            return redirect(url_for('bk.model_index'))
        clf = C45Classifier(min_samples_split=2, max_depth=10)
        clf.fit(data_latih, FITUR, versi_model=model_terbaru.versi_model)
        model_terbaru.pohon_json = json.dumps(clf.pohon_ke_dict())
        os.makedirs(os.path.dirname(model_path), exist_ok=True)
        joblib.dump(clf, model_path)
        db.session.commit()

    # Data simulasi (S001-S005) diprediksi terpisah lewat menu Penilaian, bukan klasifikasi massal
    query_target = Penilaian.query.join(Siswa, Penilaian.siswa_id == Siswa.id).filter(
        Siswa.kode_siswa.notin_(SIMULASI_KODE_SISWA)
    )
    if periode:
        query_target = query_target.filter(Penilaian.periode == periode)
    penilaian_target = query_target.all()

    count_sukses = 0
    current_uid = getattr(current_user, 'id', None)
    for p in penilaian_target:
        row = {
            'Interaksi Sosial': p.kat_IS,
            'Regulasi Emosi': p.kat_RE,
            'Empati': p.kat_EM,
            'Kerja Sama': p.kat_KS
        }
        pred, path, conf = clf.predict_one(row)

        hk = HasilKlasifikasi.query.filter_by(penilaian_id=p.id).first()
        if not hk:
            hk = HasilKlasifikasi(
                penilaian_id=p.id,
                siswa_id=p.siswa_id,
                periode_id=p.periode_id,
                periode=p.periode,
                model_id=model_terbaru.id
            )
            db.session.add(hk)
        else:
            hk.penilaian_id = p.id
            hk.siswa_id = p.siswa_id
            hk.periode_id = p.periode_id
            hk.periode = p.periode
            hk.model_id = model_terbaru.id

        hk.versi_model = model_terbaru.versi_model
        hk.prediksi = pred
        hk.kepercayaan = conf
        hk.path_aturan = path
        hk.ditinjau_oleh = current_uid
        hk.label_aktual = p.label
        hk.is_tepat = (pred == p.label) if p.label else None

        # Sinkronkan kolom tracking di tabel Penilaian
        p.prediksi_c45 = pred
        p.kepercayaan_c45 = conf
        p.versi_model = model_terbaru.versi_model
        p.model_id = model_terbaru.id

        count_sukses += 1

    catat_audit(
        aksi='KLASIFIKASI_MASAL',
        tabel='penilaian',
        record_id=f"batch_{periode or 'semua'}",
        keterangan=f"Klasifikasi masal C4.5 model {model_terbaru.versi_model} pada {count_sukses} data penilaian",
        user=current_user,
        ip_address=request.remote_addr,
        user_agent=request.user_agent.string
    )

    db.session.commit()
    flash(f'Klasifikasi berhasil dijalankan untuk {count_sukses} data siswa menggunakan model {model_terbaru.versi_model}.', 'success')
    return redirect(url_for('bk.klasifikasi_index', periode=periode))

@bk_bp.route('/klasifikasi/<id>/tinjau', methods=['POST'])
@guru_bk_required
def klasifikasi_tinjau(id):
    hk = HasilKlasifikasi.query.get_or_404(id)
    hk.catatan_tinjau = request.form.get('catatan_tinjau', '').strip()
    hk.ditinjau_oleh = getattr(current_user, 'id', None)
    db.session.commit()
    flash('Catatan peninjauan berhasil disimpan.', 'success')
    return redirect(url_for('bk.klasifikasi_index'))


# ── Laporan ──────────────────────────────────────────────────────────────────
@bk_bp.route('/laporan')
@guru_bk_required
def laporan_index():
    daftar_master_periode = Periode.query.order_by(Periode.tahun.desc(), Periode.bulan.desc()).all()
    daftar_periode = [p.kode_periode for p in daftar_master_periode]
    daftar_kelas = [r[0] for r in db.session.query(Siswa.kelas).distinct().order_by(Siswa.kelas).all() if r[0]]
    daftar_angkatan = [r[0] for r in db.session.query(Siswa.angkatan).distinct().order_by(Siswa.angkatan.desc()).all() if r[0]]
    return render_template(
        'bk/laporan.html',
        daftar_master_periode=daftar_master_periode,
        daftar_periode=daftar_periode,
        daftar_kelas=daftar_kelas,
        daftar_angkatan=daftar_angkatan
    )


@bk_bp.route('/laporan/excel')
@guru_bk_required
def laporan_excel():
    periode_input = request.args.get('periode_id', '').strip() or request.args.get('periode', '').strip()
    kelas = request.args.get('kelas', '').strip()
    angkatan = request.args.get('angkatan', type=int)
    label = request.args.get('label', '').strip()
    status_data = request.args.get('status_data', '').strip()

    query = Penilaian.query.join(Siswa, Penilaian.siswa_id == Siswa.id).outerjoin(Periode, Penilaian.periode_id == Periode.id).outerjoin(HasilKlasifikasi)
    if periode_input:
        query = query.filter((Penilaian.periode_id == periode_input) | (Penilaian.periode == periode_input))
    if kelas:
        query = query.filter(Siswa.kelas == kelas)
    if angkatan:
        query = query.filter(Siswa.angkatan == angkatan)
    if label:
        query = query.filter((Penilaian.label == label) | (Penilaian.prediksi_c45 == label) | (HasilKlasifikasi.prediksi == label))
    if status_data == 'berlabel':
        query = query.filter(Penilaian.label.isnot(None), Penilaian.label != '')
    elif status_data == 'prediksi':
        query = query.filter((Penilaian.prediksi_c45.isnot(None)) | (HasilKlasifikasi.id.isnot(None)))

    data = query.order_by(Siswa.kode_siswa).all()

    wb = openpyxl.Workbook()
    ws = wb.active
    if ws is None:
        ws = wb.create_sheet(title="Laporan Monitoring")
    else:
        ws.title = "Laporan Monitoring"
    assert ws is not None

    headers = [
        'No', 'Kode Siswa', 'Kelas', 'Angkatan', 'Periode', 'Rev',
        'IS1', 'IS2', 'IS3', 'Total IS', 'Kat. IS',
        'RE1', 'RE2', 'RE3', 'Total RE', 'Kat. RE',
        'EM1', 'EM2', 'EM3', 'Total EM', 'Kat. EM',
        'KS1', 'KS2', 'KS3', 'Total KS', 'Kat. KS',
        'Label BK', 'Prediksi C4.5', 'Kepercayaan'
    ]
    ws.append(headers)

    for i, p in enumerate(data, start=1):
        hk = p.hasil_klasifikasi.first()
        prediksi = p.prediksi_c45 or (hk.prediksi if hk else '-')
        conf_val = p.kepercayaan_c45 if p.kepercayaan_c45 is not None else (hk.kepercayaan if hk else None)
        conf = f"{conf_val*100:.1f}%" if conf_val is not None else '-'

        kode_siswa = p.siswa.kode_siswa if getattr(p, 'siswa', None) else p.siswa_id
        kelas_siswa = p.siswa.kelas if getattr(p, 'siswa', None) else '-'
        angkatan_siswa = p.siswa.angkatan if getattr(p, 'siswa', None) else '-'

        row = [
            i, kode_siswa, kelas_siswa, angkatan_siswa, p.periode, p.versi_revisi,
            p.IS1, p.IS2, p.IS3, p.total_IS, p.kat_IS,
            p.RE1, p.RE2, p.RE3, p.total_RE, p.kat_RE,
            p.EM1, p.EM2, p.EM3, p.total_EM, p.kat_EM,
            p.KS1, p.KS2, p.KS3, p.total_KS, p.kat_KS,
            p.label or '-', prediksi, conf
        ]
        ws.append(row)

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"Laporan_Monitoring_Sosial_Emosional_{periode_input or 'Semua'}.xlsx"
    return send_file(output, download_name=filename, as_attachment=True, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@bk_bp.route('/laporan/pdf')
@guru_bk_required
def laporan_pdf():
    periode_input = request.args.get('periode_id', '').strip() or request.args.get('periode', '').strip()
    kelas = request.args.get('kelas', '').strip()
    angkatan = request.args.get('angkatan', type=int)
    label = request.args.get('label', '').strip()
    status_data = request.args.get('status_data', '').strip()

    query = Penilaian.query.join(Siswa, Penilaian.siswa_id == Siswa.id).outerjoin(Periode, Penilaian.periode_id == Periode.id).outerjoin(HasilKlasifikasi)
    if periode_input:
        query = query.filter((Penilaian.periode_id == periode_input) | (Penilaian.periode == periode_input))
    if kelas:
        query = query.filter(Siswa.kelas == kelas)
    if angkatan:
        query = query.filter(Siswa.angkatan == angkatan)
    if label:
        query = query.filter((Penilaian.label == label) | (Penilaian.prediksi_c45 == label) | (HasilKlasifikasi.prediksi == label))
    if status_data == 'berlabel':
        query = query.filter(Penilaian.label.isnot(None), Penilaian.label != '')
    elif status_data == 'prediksi':
        query = query.filter((Penilaian.prediksi_c45.isnot(None)) | (HasilKlasifikasi.id.isnot(None)))

    daftar_penilaian = query.order_by(Siswa.kode_siswa).all()
    model_terbaru = LogModel.query.order_by(LogModel.created_at.desc()).first()
    logo_path = os.path.join(current_app.root_path, 'static', 'img', 'logo.png')

    html = render_template(
        'bk/laporan_pdf.html',
        daftar_penilaian=daftar_penilaian,
        periode=periode_input or 'Semua Periode',
        kelas=kelas or 'Semua Kelas',
        angkatan=angkatan or 'Semua Angkatan',
        label=label,
        status_data=status_data,
        model_terbaru=model_terbaru,
        tanggal_cetak=datetime.now().strftime('%d %B %Y'),
        logo_path=logo_path if os.path.exists(logo_path) else None
    )

    pdf_io = io.BytesIO()
    pisa_status = pisa.CreatePDF(html, dest=pdf_io)

    if getattr(pisa_status, 'err', 0):
        flash('Terjadi kesalahan saat membuat file PDF.', 'danger')
        return redirect(url_for('bk.laporan_index'))

    pdf_io.seek(0)
    return Response(pdf_io.read(), mimetype='application/pdf',
                    headers={'Content-Disposition': f'inline; filename=Laporan_Monitoring_{periode_input or "Semua"}.pdf'})
