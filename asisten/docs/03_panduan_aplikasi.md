---
judul: Panduan Memakai Aplikasi
intent: system_guide
sumber: prototype/app.js (halaman Panduan), Kontrak API v1.4 bagian 6, Project Plan
---

# Panduan Memakai Aplikasi

## Cara memakai aplikasi (alur harian)
Garis besar cara memakai aplikasi Bananettes dari awal sampai akhir, setiap hari:
1. **Malam hari, catat penjualan.** Buka menu Data Penjualan, isi berapa yang dibuat dan berapa yang terjual untuk tiap produk. Bisa juga unggah rekap dari spreadsheet.
2. **Lihat rencana untuk besok.** Halaman Prediksi Produksi menampilkan jumlah yang disarankan untuk tiap produk, beserta alasannya.
3. **Tentukan jumlah produksi.** Angka hanya saran. Keputusan tetap di tangan pemilik. Tambahkan sendiri pesanan pre-order.
4. **Besoknya, bandingkan.** Di Dashboard, lihat seberapa dekat prediksi dengan penjualan sebenarnya dan berapa produk yang tersisa.

## Mencatat penjualan secara manual
Di halaman Data Penjualan, pilih tanggal, lalu isi jumlah **dibuat** dan **terjual** untuk setiap produk.
Sisa dihitung otomatis (dibuat − terjual). Jumlah terjual tidak boleh lebih besar dari jumlah dibuat.
Tanggal tidak boleh melewati hari ini.

## Mengunggah file penjualan
File boleh CSV atau XLSX dengan lima kolom, satu baris untuk satu produk pada satu tanggal:
`tanggal_transaksi, nama_produk, jumlah_terjual, total_harga, jumlah_produksi`.
- `tanggal_transaksi`: format TAHUN-BULAN-TANGGAL, misalnya 2026-11-21.
- `nama_produk`: harus sama dengan produk terdaftar (Banana Strudel, Banana Nugget, Banana Cake). Huruf besar/kecil tidak masalah.
- `jumlah_terjual` dan `jumlah_produksi`: bilangan bulat, tidak negatif. Terjual tidak boleh lebih dari produksi.
- `total_harga`: angka tanpa titik ribuan; desimal pakai titik, misalnya 660000.00.
- Pemisah CSV boleh koma atau titik koma. Kolom tambahan akan ditolak.
- Produk yang sama pada tanggal yang sama tidak boleh muncul dua kali. Jumlahkan dulu menjadi satu baris.
Template bisa diunduh dari halaman Data Penjualan.

## Membaca rekomendasi
Rekomendasi adalah jumlah yang disarankan untuk dibuat besok, per produk. Angkanya bilangan bulat: perkiraan penjualan dibulatkan ke angka terdekat, dan tidak pernah kurang dari 0.
Di bawah angka ada penjelasan singkat dalam bahasa sehari-hari tentang alasan angka itu.
Perkiraan dihitung dari catatan penjualan sebelumnya: penjualan hari-hari terakhir, hari yang sama di minggu-minggu sebelumnya, akhir pekan, dan libur nasional.
Kalau perhitungan utama sedang bermasalah, aplikasi memakai rata-rata penjualan 7 hari buka terakhir sebagai cadangan.

## Dashboard
Dashboard menampilkan tren penjualan per produk, perbandingan prediksi dengan penjualan sebenarnya,
dan sisa produk per hari. Bisa disaring berdasarkan produk dan rentang tanggal.

## Kalau muncul "Data belum cukup"
Rekomendasi butuh catatan minimal 7 hari. Catat beberapa hari lagi, atau unggah rekap lama.

## Kalau penjelasan AI tidak muncul
Angka rekomendasi tetap aman dipakai. Sementara itu tampil penjelasan otomatis dari template.

## Kalau file ditolak
Pesan error menyebutkan baris yang salah. Perbaiki di spreadsheet, lalu unggah lagi.
Penyebab yang sering terjadi: nama produk salah ketik, tanggal di masa depan, terjual lebih besar dari produksi,
ada baris ganda, atau ada kolom tambahan.
