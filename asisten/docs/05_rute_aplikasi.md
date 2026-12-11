---
judul: Rute Aplikasi untuk Navigasi
intent: semua
sumber: Rancangan Backend v1.2 gambar 06 "Halaman Front-end dan Endpoint yang Dipakai" (Drive tim, FS/BACKEND), mockup Desktop View (FS/FRONTEND), Kontrak API v1.4
---

# Rute Aplikasi untuk Navigasi

Back-end hanya menerima `navigation.route` yang ada di daftar rute aplikasi (Kontrak API v1.4).
Kalau tidak ada halaman yang cocok, kirim `navigation: null`.
Versi yang dibaca kode ada di [rute_aplikasi.json](rute_aplikasi.json).

| Rute | Nama menu di aplikasi | Label tombol | Dipakai bila pertanyaan tentang |
|---|---|---|---|
| `/prediksi` | Prediksi Produksi | Buka halaman Prediksi | rekomendasi besok, minta prediksi, penjelasan angka |
| `/data-penjualan` | Data Penjualan | Buka Data Penjualan | mencatat, unggah file, unduh template, mengubah atau menghapus data |
| `/dashboard` | Dashboard | Buka Dashboard | tren penjualan, sisa produk, produk terlaris, perbandingan prediksi dan penjualan |
| `/riwayat-prediksi` | Riwayat Prediksi | Buka Riwayat Prediksi | rekomendasi dan penjelasan hari-hari sebelumnya |
| `/panduan` | Panduan | Buka Panduan | cara memakai aplikasi dan arti istilah |

Rute di atas mengikuti daftar route yang diizinkan back-end di Kontrak API v1.4 (2 Desember 2026).
Bila tim FE/BE mengganti nama rute, ubah daftar ini dan `rute_aplikasi.json`, lalu bangun ulang model asisten.
Halaman Asisten AI (`/asisten`) adalah halaman chat itu sendiri, sehingga tidak dipakai sebagai tujuan navigasi.
