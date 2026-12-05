/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;
DROP TABLE IF EXISTS `aturan_c45`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `aturan_c45` (
  `id` varchar(36) NOT NULL,
  `versi_model` varchar(50) NOT NULL,
  `no_aturan` int NOT NULL,
  `kondisi` text NOT NULL,
  `prediksi` varchar(30) NOT NULL,
  `support` int NOT NULL,
  `confidence` float NOT NULL,
  `created_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_aturan_c45_versi_model` (`versi_model`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `audit_trail`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `audit_trail` (
  `id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `user_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `user_nama` varchar(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `user_peran` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `aksi` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `tabel` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `record_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `data_lama` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci,
  `data_baru` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci,
  `keterangan` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci,
  `ip_address` varchar(45) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `user_agent` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_audit_user_id` (`user_id`),
  KEY `ix_audit_aksi` (`aksi`),
  KEY `ix_audit_tabel` (`tabel`),
  KEY `ix_audit_record_id` (`record_id`),
  KEY `ix_audit_created_at` (`created_at`),
  CONSTRAINT `fk_audit_user` FOREIGN KEY (`user_id`) REFERENCES `pengguna` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `hasil_klasifikasi`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `hasil_klasifikasi` (
  `id` varchar(36) NOT NULL,
  `penilaian_id` varchar(36) NOT NULL,
  `siswa_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `periode_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `periode` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `model_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `versi_model` varchar(50) NOT NULL,
  `prediksi` varchar(30) NOT NULL,
  `kepercayaan` float DEFAULT NULL,
  `label_aktual` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `is_tepat` tinyint(1) DEFAULT NULL,
  `path_aturan` text,
  `ditinjau_oleh` varchar(36) DEFAULT NULL,
  `catatan_tinjau` text,
  `waktu_klasifikasi` datetime DEFAULT CURRENT_TIMESTAMP,
  `created_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `ditinjau_oleh` (`ditinjau_oleh`),
  KEY `ix_hasil_klasifikasi_penilaian_id` (`penilaian_id`),
  KEY `ix_hk_siswa_id` (`siswa_id`),
  KEY `ix_hk_periode_id` (`periode_id`),
  KEY `ix_hk_periode` (`periode`),
  KEY `ix_hk_model_id` (`model_id`),
  CONSTRAINT `fk_hk_model` FOREIGN KEY (`model_id`) REFERENCES `log_model` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_hk_periode` FOREIGN KEY (`periode_id`) REFERENCES `periode` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_hk_siswa` FOREIGN KEY (`siswa_id`) REFERENCES `siswa` (`id`) ON DELETE CASCADE,
  CONSTRAINT `hasil_klasifikasi_ibfk_1` FOREIGN KEY (`penilaian_id`) REFERENCES `penilaian` (`id`),
  CONSTRAINT `hasil_klasifikasi_ibfk_2` FOREIGN KEY (`ditinjau_oleh`) REFERENCES `pengguna` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `kelas`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `kelas` (
  `id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `nama_kelas` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `tingkat` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `jurusan` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'Multimedia',
  `angkatan` int NOT NULL,
  `wali_kelas_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `nama_kelas` (`nama_kelas`),
  KEY `ix_kelas_nama` (`nama_kelas`),
  KEY `ix_kelas_angkatan` (`angkatan`),
  KEY `ix_kelas_wali_kelas_id` (`wali_kelas_id`),
  CONSTRAINT `fk_kelas_wali` FOREIGN KEY (`wali_kelas_id`) REFERENCES `pengguna` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `log_model`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `log_model` (
  `id` varchar(36) NOT NULL,
  `versi_model` varchar(50) NOT NULL,
  `n_latih` int NOT NULL,
  `n_uji` int NOT NULL,
  `angkatan_uji` int DEFAULT '2025',
  `akurasi` float NOT NULL,
  `presisi` float NOT NULL,
  `recall` float NOT NULL,
  `f1_score` float NOT NULL,
  `confusion_matrix` text,
  `metrik_detail` text,
  `pohon_json` longtext,
  `n_aturan` int NOT NULL,
  `kedalaman_pohon` int NOT NULL,
  `dilatih_oleh` varchar(36) DEFAULT NULL,
  `created_at` datetime DEFAULT NULL,
  `versi_algoritma` varchar(50) DEFAULT 'C4.5 (Quinlan, 1993)',
  `dist_latih` text,
  `dist_uji` text,
  `fitur_masukan` text,
  `parameter_split` text,
  `detail_data_uji` longtext,
  PRIMARY KEY (`id`),
  UNIQUE KEY `versi_model` (`versi_model`),
  KEY `dilatih_oleh` (`dilatih_oleh`),
  CONSTRAINT `log_model_ibfk_1` FOREIGN KEY (`dilatih_oleh`) REFERENCES `pengguna` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `pengamatan`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `pengamatan` (
  `id` varchar(36) NOT NULL,
  `siswa_id` varchar(36) NOT NULL,
  `pengamat_id` varchar(36) NOT NULL,
  `periode_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `periode` varchar(20) NOT NULL,
  `catatan` text NOT NULL,
  `skor_perilaku` smallint DEFAULT NULL,
  `status_tindak_lanjut` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'Belum Ditindaklanjuti',
  `versi_revisi` int NOT NULL DEFAULT '1',
  `created_at` datetime DEFAULT NULL,
  `updated_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `pengamat_id` (`pengamat_id`),
  KEY `ix_pengamatan_siswa_id` (`siswa_id`),
  KEY `ix_pengamatan_periode_id` (`periode_id`),
  CONSTRAINT `fk_pengamatan_periode` FOREIGN KEY (`periode_id`) REFERENCES `periode` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `pengamatan_ibfk_1` FOREIGN KEY (`siswa_id`) REFERENCES `siswa` (`id`),
  CONSTRAINT `pengamatan_ibfk_2` FOREIGN KEY (`pengamat_id`) REFERENCES `pengguna` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `pengguna`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `pengguna` (
  `id` varchar(36) NOT NULL,
  `username` varchar(80) NOT NULL,
  `email` varchar(120) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `nama_lengkap` varchar(150) NOT NULL,
  `peran` varchar(20) NOT NULL,
  `kelas_diampu` varchar(20) DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL,
  `created_at` datetime DEFAULT NULL,
  `updated_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `ix_pengguna_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `penilaian`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `penilaian` (
  `id` varchar(36) NOT NULL,
  `siswa_id` varchar(36) NOT NULL,
  `penilai_id` varchar(36) NOT NULL,
  `periode_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `periode` varchar(20) NOT NULL,
  `IS1` smallint NOT NULL,
  `IS2` smallint NOT NULL,
  `IS3` smallint NOT NULL,
  `RE1` smallint NOT NULL,
  `RE2` smallint NOT NULL,
  `RE3` smallint NOT NULL,
  `EM1` smallint NOT NULL,
  `EM2` smallint NOT NULL,
  `EM3` smallint NOT NULL,
  `KS1` smallint NOT NULL,
  `KS2` smallint NOT NULL,
  `KS3` smallint NOT NULL,
  `total_IS` smallint NOT NULL,
  `total_RE` smallint NOT NULL,
  `total_EM` smallint NOT NULL,
  `total_KS` smallint NOT NULL,
  `kat_IS` varchar(10) NOT NULL,
  `kat_RE` varchar(10) NOT NULL,
  `kat_EM` varchar(10) NOT NULL,
  `kat_KS` varchar(10) NOT NULL,
  `label` varchar(30) DEFAULT NULL,
  `is_training` tinyint(1) DEFAULT NULL,
  `model_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `versi_model` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `prediksi_c45` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `kepercayaan_c45` float DEFAULT NULL,
  `versi_revisi` int NOT NULL DEFAULT '1',
  `catatan_revisi` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci,
  `created_at` datetime DEFAULT NULL,
  `updated_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_penilaian_siswa_periode` (`siswa_id`,`periode`),
  KEY `penilai_id` (`penilai_id`),
  KEY `ix_penilaian_siswa_id` (`siswa_id`),
  KEY `ix_penilaian_periode_id` (`periode_id`),
  KEY `ix_penilaian_model_id` (`model_id`),
  CONSTRAINT `fk_penilaian_model` FOREIGN KEY (`model_id`) REFERENCES `log_model` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_penilaian_periode` FOREIGN KEY (`periode_id`) REFERENCES `periode` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `penilaian_ibfk_1` FOREIGN KEY (`siswa_id`) REFERENCES `siswa` (`id`),
  CONSTRAINT `penilaian_ibfk_2` FOREIGN KEY (`penilai_id`) REFERENCES `pengguna` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `periode`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `periode` (
  `id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `kode_periode` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `nama_periode` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `bulan` smallint NOT NULL,
  `tahun` int NOT NULL,
  `tahun_ajaran` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `semester` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `tanggal_mulai` date DEFAULT NULL,
  `tanggal_selesai` date DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `deskripsi` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `kode_periode` (`kode_periode`),
  KEY `ix_periode_bulan` (`bulan`),
  KEY `ix_periode_tahun` (`tahun`),
  KEY `ix_periode_tahun_ajaran` (`tahun_ajaran`),
  KEY `ix_periode_semester` (`semester`),
  KEY `ix_periode_is_active` (`is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `riwayat_pengamatan`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `riwayat_pengamatan` (
  `id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `pengamatan_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `revisi_ke` int NOT NULL,
  `catatan_lama` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `skor_perilaku_lama` smallint DEFAULT NULL,
  `direvisi_oleh` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `alasan_revisi` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci,
  `direvisi_pada` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_riwayat_pengamatan_id` (`pengamatan_id`),
  KEY `ix_riwayat_pengamatan_direvisi_oleh` (`direvisi_oleh`),
  CONSTRAINT `fk_riwayat_pengamatan_asli` FOREIGN KEY (`pengamatan_id`) REFERENCES `pengamatan` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_riwayat_pengamatan_user` FOREIGN KEY (`direvisi_oleh`) REFERENCES `pengguna` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `riwayat_penilaian`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `riwayat_penilaian` (
  `id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `penilaian_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `revisi_ke` int NOT NULL,
  `direvisi_oleh` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `alasan_revisi` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci,
  `IS1` smallint NOT NULL,
  `IS2` smallint NOT NULL,
  `IS3` smallint NOT NULL,
  `RE1` smallint NOT NULL,
  `RE2` smallint NOT NULL,
  `RE3` smallint NOT NULL,
  `EM1` smallint NOT NULL,
  `EM2` smallint NOT NULL,
  `EM3` smallint NOT NULL,
  `KS1` smallint NOT NULL,
  `KS2` smallint NOT NULL,
  `KS3` smallint NOT NULL,
  `total_IS` smallint NOT NULL,
  `total_RE` smallint NOT NULL,
  `total_EM` smallint NOT NULL,
  `total_KS` smallint NOT NULL,
  `kat_IS` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `kat_RE` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `kat_EM` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `kat_KS` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `label` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `model_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `versi_model` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `prediksi_c45` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `kepercayaan_c45` float DEFAULT NULL,
  `direvisi_pada` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_riwayat_penilaian_id` (`penilaian_id`),
  KEY `ix_riwayat_direvisi_oleh` (`direvisi_oleh`),
  KEY `fk_riwayat_model` (`model_id`),
  CONSTRAINT `fk_riwayat_model` FOREIGN KEY (`model_id`) REFERENCES `log_model` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_riwayat_penilaian` FOREIGN KEY (`penilaian_id`) REFERENCES `penilaian` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_riwayat_user` FOREIGN KEY (`direvisi_oleh`) REFERENCES `pengguna` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `siswa`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `siswa` (
  `id` varchar(36) NOT NULL,
  `kode_siswa` varchar(10) NOT NULL,
  `nomor_induk` varchar(30) DEFAULT NULL,
  `nama` varchar(150) NOT NULL,
  `kelas_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `kelas` varchar(20) NOT NULL,
  `angkatan` int NOT NULL,
  `jenis_kelamin` varchar(10) DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL,
  `created_at` datetime DEFAULT NULL,
  `updated_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_siswa_kode_siswa` (`kode_siswa`),
  KEY `ix_siswa_kelas_id` (`kelas_id`),
  CONSTRAINT `fk_siswa_kelas` FOREIGN KEY (`kelas_id`) REFERENCES `kelas` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;


-- ============================================================================
-- DATA CONTOH (DUMMY) UNTUK INSTALASI SIMONSEM
-- Catatan: Bukan data asli siswa. Password seluruh akun demo: Demo12345!
-- ============================================================================

INSERT INTO pengguna (id, username, email, password_hash, nama_lengkap, peran, kelas_diampu, is_active, created_at) VALUES
('00000000-0000-4000-8000-000000000001', 'admin', 'admin@example.com', 'scrypt:32768:8:1$RzFXkc2GSNUTp2Ww$2b407377018712ce83a5471abfee643b2e5142bba147b06ecea3cdab646658b8c8b755ae8bb65a20675ad1d88348ffd3ee565296d31ad2bb4e3dfa578ab732a9', 'Administrator Demo', 'admin', NULL, 1, NOW()),
('00000000-0000-4000-8000-000000000002', 'gurubk', 'bk@example.com', 'scrypt:32768:8:1$RzFXkc2GSNUTp2Ww$2b407377018712ce83a5471abfee643b2e5142bba147b06ecea3cdab646658b8c8b755ae8bb65a20675ad1d88348ffd3ee565296d31ad2bb4e3dfa578ab732a9', 'Guru BK Demo', 'guru_bk', NULL, 1, NOW()),
('00000000-0000-4000-8000-000000000003', 'walikelas1', 'walikelas@example.com', 'scrypt:32768:8:1$RzFXkc2GSNUTp2Ww$2b407377018712ce83a5471abfee643b2e5142bba147b06ecea3cdab646658b8c8b755ae8bb65a20675ad1d88348ffd3ee565296d31ad2bb4e3dfa578ab732a9', 'Wali Kelas Demo', 'wali_kelas', 'MM 2025', 1, NOW()),
('00000000-0000-4000-8000-000000000004', 'kepsek', 'kepsek@example.com', 'scrypt:32768:8:1$RzFXkc2GSNUTp2Ww$2b407377018712ce83a5471abfee643b2e5142bba147b06ecea3cdab646658b8c8b755ae8bb65a20675ad1d88348ffd3ee565296d31ad2bb4e3dfa578ab732a9', 'Kepala Sekolah Demo', 'kepala_sekolah', NULL, 1, NOW());

INSERT INTO periode (id, kode_periode, nama_periode, bulan, tahun, tahun_ajaran, semester, tanggal_mulai, tanggal_selesai, is_active, deskripsi, created_at) VALUES
('10000000-0000-4000-8000-000000000001', '2025-06', 'Akhir Semester Genap 2024/2025 (Juni 2025)', 6, 2025, '2024/2025', 'Genap', '2025-01-01', '2025-06-30', 1, 'Evaluasi akhir semester genap tahun 2025', NOW()),
('10000000-0000-4000-8000-000000000002', '2025-12', 'Akhir Semester Ganjil 2025/2026 (Desember 2025)', 12, 2025, '2025/2026', 'Ganjil', '2025-07-01', '2025-12-31', 1, 'Periode perhitungan utama tahun 2025', NOW());

INSERT INTO kelas (id, nama_kelas, jurusan, angkatan, wali_kelas_id, is_active, created_at) VALUES
('20000000-0000-4000-8000-000000000001', 'MM 2025', 'Multimedia', 2025, '00000000-0000-4000-8000-000000000003', 1, NOW()),
('20000000-0000-4000-8000-000000000002', 'MM 2024', 'Multimedia', 2024, NULL, 1, NOW());

INSERT INTO siswa (id, kode_siswa, nama, kelas, kelas_id, angkatan, jenis_kelamin, is_active, created_at) VALUES
('30000000-0000-4000-8000-000000000001', 'S001', 'Siswa Contoh 01', 'MM 2025', '20000000-0000-4000-8000-000000000001', 2025, 'L', 1, NOW()),
('30000000-0000-4000-8000-000000000002', 'S002', 'Siswa Contoh 02', 'MM 2025', '20000000-0000-4000-8000-000000000001', 2025, 'P', 1, NOW()),
('30000000-0000-4000-8000-000000000003', 'S003', 'Siswa Contoh 03', 'MM 2025', '20000000-0000-4000-8000-000000000001', 2025, 'L', 1, NOW()),
('30000000-0000-4000-8000-000000000004', 'S004', 'Siswa Contoh 04', 'MM 2024', '20000000-0000-4000-8000-000000000002', 2024, 'P', 1, NOW()),
('30000000-0000-4000-8000-000000000005', 'S005', 'Siswa Contoh 05', 'MM 2024', '20000000-0000-4000-8000-000000000002', 2024, 'L', 1, NOW());

INSERT INTO penilaian (id, siswa_id, penilai_id, periode_id, periode, IS1, IS2, IS3, RE1, RE2, RE3, EM1, EM2, EM3, KS1, KS2, KS3, total_IS, total_RE, total_EM, total_KS, kat_IS, kat_RE, kat_EM, kat_KS, label, is_training, versi_revisi, created_at) VALUES
('40000000-0000-4000-8000-000000000001', '30000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '10000000-0000-4000-8000-000000000002', '2025-12', 4, 3, 3, 3, 3, 4, 3, 3, 3, 4, 3, 3, 10, 10, 9, 10, 'Baik', 'Stabil', 'Tinggi', 'Baik', 'Baik', 1, 1, NOW()),
('40000000-0000-4000-8000-000000000002', '30000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000002', '10000000-0000-4000-8000-000000000002', '2025-12', 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 6, 6, 6, 6, 'Cukup', 'Labil', 'Rendah', 'Kurang', 'Perlu Pendampingan', 1, 1, NOW()),
('40000000-0000-4000-8000-000000000003', '30000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000002', '10000000-0000-4000-8000-000000000002', '2025-12', 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 9, 9, 9, 9, 'Baik', 'Stabil', 'Tinggi', 'Baik', 'Baik', 1, 1, NOW()),
('40000000-0000-4000-8000-000000000004', '30000000-0000-4000-8000-000000000004', '00000000-0000-4000-8000-000000000002', '10000000-0000-4000-8000-000000000002', '2025-12', 2, 1, 2, 2, 2, 1, 2, 2, 2, 2, 2, 1, 5, 5, 6, 5, 'Kurang', 'Labil', 'Rendah', 'Kurang', 'Perlu Pendampingan', 1, 1, NOW()),
('40000000-0000-4000-8000-000000000005', '30000000-0000-4000-8000-000000000005', '00000000-0000-4000-8000-000000000002', '10000000-0000-4000-8000-000000000002', '2025-12', 4, 4, 3, 3, 4, 3, 3, 3, 4, 3, 4, 3, 11, 10, 10, 10, 'Baik', 'Stabil', 'Tinggi', 'Baik', 'Baik', 1, 1, NOW());
