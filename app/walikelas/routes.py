from collections import Counter
from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.auth.decorators import walikelas_required
from app.ml.prediksi import prediksi_dari_skor
from app.ml.preprocess import validasi_skor
from app.models import Pengamatan, Penilaian, Periode, Siswa, catat_audit, db

walikelas_bp = Blueprint('walikelas', __name__)

LABEL_BAIK = 'Baik'
LABEL_PP = 'Perlu Pendampingan'
KOLOM_INDIKATOR = Pengamatan.KOLOM_INDIKATOR


def _prediksi_penilaian(p: Penilaian) -> str | None:
    """Kategori akhir satu penilaian: hasil C4.5 bila ada, selain itu label BK."""
    return p.prediksi_c45 or p.label


@walikelas_bp.route('/')
@walikelas_bp.route('/dashboard')
@walikelas_required
def dashboard():
    kelas_diampu = current_user.kelas_diampu or ''

    # Siswa di kelas yang diampu
    siswa_kelas = Siswa.query.filter_by(kelas=kelas_diampu, is_active=True).all()
    total_siswa = len(siswa_kelas)
    siswa_ids = [s.id for s in siswa_kelas]

    # Penilaian dan Hasil Klasifikasi kelas ini
    penilaian_kelas = Penilaian.query.filter(Penilaian.siswa_id.in_(siswa_ids)).all() if siswa_ids else []

    # Hitung jumlah Baik dan Perlu Pendampingan (sama dengan halaman Hasil Kelas)
    dist_label = Counter(_prediksi_penilaian(p) for p in penilaian_kelas if _prediksi_penilaian(p))
    n_baik = dist_label.get(LABEL_BAIK, 0)
    n_pp = dist_label.get(LABEL_PP, 0)

    pengamatan_terbaru = Pengamatan.query.filter_by(pengamat_id=current_user.id).order_by(Pengamatan.created_at.desc()).limit(5).all()

    return render_template(
        'walikelas/dashboard.html',
        kelas_diampu=kelas_diampu,
        total_siswa=total_siswa,
        n_baik=n_baik,
        n_pp=n_pp,
        pengamatan_terbaru=pengamatan_terbaru,
    )


@walikelas_bp.route('/siswa')
@walikelas_required
def siswa_list():
    kelas_diampu = current_user.kelas_diampu or ''
    search = request.args.get('search', '').strip()
    periode_input = request.args.get('periode', '').strip()

    query_siswa = Siswa.query.filter_by(kelas=kelas_diampu, is_active=True)
    if search:
        query_siswa = query_siswa.filter((Siswa.kode_siswa.ilike(f'%{search}%')) | (Siswa.nama.ilike(f'%{search}%')))

    daftar_siswa = query_siswa.order_by(Siswa.kode_siswa).all()
    siswa_ids = [s.id for s in daftar_siswa]

    daftar_master_periode = Periode.query.order_by(Periode.tahun.desc(), Periode.bulan.desc()).all()

    penilaian_map = {}
    if siswa_ids:
        query_penilaian = Penilaian.query.filter(Penilaian.siswa_id.in_(siswa_ids))
        if periode_input:
            query_penilaian = query_penilaian.filter((Penilaian.periode_id == periode_input) | (Penilaian.periode == periode_input))
        semua_penilaian = query_penilaian.order_by(Penilaian.periode.desc()).all()
        for p in semua_penilaian:
            if p.siswa_id not in penilaian_map:
                penilaian_map[p.siswa_id] = p

    return render_template(
        'walikelas/siswa.html',
        daftar_siswa=daftar_siswa,
        kelas_diampu=kelas_diampu,
        penilaian_map=penilaian_map,
        daftar_master_periode=daftar_master_periode,
        periode_terpilih=periode_input,
        search=search
    )


@walikelas_bp.route('/siswa/<id>/detail')
@walikelas_required
def siswa_detail(id):
    siswa = Siswa.query.get_or_404(id)

    # Pastikan hanya boleh melihat siswa di kelas yang diampu (Proteksi BOLA / IDOR)
    if siswa.kelas != current_user.kelas_diampu:
        abort(403)

    riwayat_penilaian = Penilaian.query.filter_by(siswa_id=siswa.id).order_by(Penilaian.periode.desc()).all()
    riwayat_pengamatan = Pengamatan.query.filter_by(siswa_id=siswa.id, pengamat_id=current_user.id).order_by(Pengamatan.created_at.desc()).all()

    return render_template(
        'walikelas/detail_siswa.html',
        siswa=siswa,
        riwayat_penilaian=riwayat_penilaian,
        riwayat_pengamatan=riwayat_pengamatan
    )


@walikelas_bp.route('/pengamatan')
@walikelas_required
def pengamatan_list():
    periode_input = request.args.get('periode', '').strip()
    search = request.args.get('search', '').strip()
    query = Pengamatan.query.filter_by(pengamat_id=current_user.id).join(Siswa, Pengamatan.siswa_id == Siswa.id)
    if periode_input:
        query = query.filter((Pengamatan.periode_id == periode_input) | (Pengamatan.periode == periode_input))
    if search:
        query = query.filter((Siswa.kode_siswa.ilike(f'%{search}%')) | (Siswa.nama.ilike(f'%{search}%')) | (Pengamatan.catatan.ilike(f'%{search}%')))
    daftar_pengamatan = query.order_by(Pengamatan.created_at.desc()).all()
    daftar_master_periode = Periode.query.order_by(Periode.tahun.desc(), Periode.bulan.desc()).all()
    return render_template(
        'walikelas/pengamatan.html',
        daftar_pengamatan=daftar_pengamatan,
        daftar_master_periode=daftar_master_periode,
        periode=periode_input,
        search=search
    )


@walikelas_bp.route('/pengamatan/tambah', methods=['GET', 'POST'])
@walikelas_required
def pengamatan_tambah():
    kelas_diampu = current_user.kelas_diampu or ''
    daftar_siswa = Siswa.query.filter_by(kelas=kelas_diampu, is_active=True).order_by(Siswa.nama).all()
    daftar_master_periode = Periode.query.order_by(Periode.is_active.desc(), Periode.tahun.desc(), Periode.bulan.desc()).all()
    periode_aktif = Periode.query.filter_by(is_active=True).first() or (daftar_master_periode[0] if daftar_master_periode else None)

    def _render(form=None):
        return render_template(
            'walikelas/form_pengamatan.html',
            daftar_siswa=daftar_siswa,
            daftar_master_periode=daftar_master_periode,
            periode_aktif=periode_aktif,
            form=form or {}
        )

    if request.method == 'POST':
        siswa_id = request.form.get('siswa_id', '').strip()
        periode_input = request.form.get('periode_id', '').strip() or request.form.get('periode', '').strip()
        catatan = request.form.get('catatan', '').strip()
        skor_perilaku = request.form.get('skor_perilaku', type=int)
        form = request.form.to_dict()

        # Proteksi BOLA: siswa harus berada di kelas yang diampu wali kelas saat ini
        siswa = Siswa.query.get(siswa_id) if siswa_id else None
        if siswa_id and (not siswa or siswa.kelas != kelas_diampu):
            abort(403)

        skor = {k: request.form.get(k) for k in KOLOM_INDIKATOR}
        errors = validasi_skor(skor)
        if not siswa:
            errors.insert(0, 'Siswa wajib dipilih.')
        if errors:
            for err in errors:
                flash(err, 'danger')
            return _render(form)

        periode_obj = None
        if periode_input:
            periode_obj = Periode.query.get(periode_input) or Periode.query.filter_by(kode_periode=periode_input).first()
        if not periode_obj:
            periode_obj = periode_aktif

        pengamatan = Pengamatan(
            siswa_id=siswa.id,
            pengamat_id=current_user.id,
            periode_id=periode_obj.id if periode_obj else None,
            periode=periode_obj.kode_periode if periode_obj else datetime.now().strftime('%Y-%m'),
            catatan=catatan or 'Penilaian indikator keseharian siswa.',
            skor_perilaku=skor_perilaku,
            **{k: int(v) for k, v in skor.items()}
        )

        # Wali kelas TIDAK memberi label; prediksi dihasilkan otomatis oleh sistem (C4.5)
        hasil = prediksi_dari_skor({k: int(v) for k, v in skor.items()})
        if hasil:
            pengamatan.prediksi_c45 = hasil['prediksi']
            pengamatan.kepercayaan_c45 = hasil['kepercayaan']
            pengamatan.versi_model = hasil['versi_model']

        db.session.add(pengamatan)
        db.session.flush()

        catat_audit(
            aksi='TAMBAH',
            tabel='pengamatan',
            record_id=pengamatan.id,
            data_baru={
                'siswa_id': pengamatan.siswa_id,
                'kode_siswa': siswa.kode_siswa,
                'periode': pengamatan.periode,
                'skor_perilaku': pengamatan.skor_perilaku,
                'indikator': {k: int(v) for k, v in skor.items()},
                'prediksi_c45': pengamatan.prediksi_c45,
                'catatan': pengamatan.catatan
            },
            keterangan=f"Wali kelas {current_user.nama_lengkap} menambahkan penilaian pengamatan siswa {siswa.kode_siswa} periode {pengamatan.periode}",
            user=current_user,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string
        )

        db.session.commit()

        flash('Penilaian pengamatan berhasil disimpan. Hasil rekomendasi dihasilkan otomatis oleh sistem.', 'success')
        return redirect(url_for('walikelas.pengamatan_list'))

    return _render()


@walikelas_bp.route('/hasil-kelas')
@walikelas_required
def hasil_kelas():
    kelas_diampu = current_user.kelas_diampu or ''
    periode_input = request.args.get('periode', '').strip()
    label_filter = request.args.get('label', '').strip()
    if label_filter not in (LABEL_BAIK, LABEL_PP):
        label_filter = ''

    daftar_siswa = Siswa.query.filter_by(kelas=kelas_diampu, is_active=True).order_by(Siswa.kode_siswa).all()
    siswa_ids = [s.id for s in daftar_siswa]

    daftar_master_periode = Periode.query.order_by(Periode.tahun.desc(), Periode.bulan.desc()).all()

    query_p = Penilaian.query.filter(Penilaian.siswa_id.in_(siswa_ids)) if siswa_ids else None
    if query_p and periode_input:
        query_p = query_p.filter((Penilaian.periode_id == periode_input) | (Penilaian.periode == periode_input))

    semua_penilaian = query_p.order_by(Penilaian.periode.desc()).all() if query_p else []

    # Hitungan Baik / Perlu Pendampingan dihitung dari semua data (bukan hanya yang difilter)
    n_baik = sum(1 for p in semua_penilaian if _prediksi_penilaian(p) == LABEL_BAIK)
    n_pp = sum(1 for p in semua_penilaian if _prediksi_penilaian(p) == LABEL_PP)
    tot = len(semua_penilaian)
    daftar_penilaian = [p for p in semua_penilaian if _prediksi_penilaian(p) == label_filter] if label_filter else semua_penilaian
    pct_baik = round((n_baik / tot * 100), 1) if tot > 0 else 0
    pct_pp = round((n_pp / tot * 100), 1) if tot > 0 else 0

    return render_template(
        'walikelas/hasil_kelas.html',
        daftar_penilaian=daftar_penilaian,
        kelas_diampu=kelas_diampu,
        daftar_master_periode=daftar_master_periode,
        periode_terpilih=periode_input,
        label_filter=label_filter,
        n_baik=n_baik,
        n_pp=n_pp,
        pct_baik=pct_baik,
        pct_pp=pct_pp,
        total_dinilai=tot,
        total_siswa=len(daftar_siswa)
    )

