---
judul: Arti Istilah di Aplikasi
intent: system_guide
sumber: PRODUCT.md (terminologi), Kontrak API v1.4
---

# Arti Istilah di Aplikasi

## Dibuat
Jumlah produk yang diproduksi pada hari itu.

## Terjual
Jumlah produk yang laku pada hari itu, dari semua saluran (WhatsApp, GoFood, GrabFood).

## Sisa
Produk yang tidak terjual: dibuat dikurangi terjual. Dihitung otomatis oleh aplikasi.

## Prediksi
Perkiraan berapa produk yang akan terjual besok, dihitung dari catatan penjualan sebelumnya.

## Rekomendasi produksi
Jumlah yang disarankan untuk dibuat besok. Diambil dari prediksi lalu dibulatkan ke angka terdekat (tidak pernah kurang dari 0).
Angka ini saran. Keputusan tetap di tangan pemilik.

## Pre-order
Pesanan yang sudah dipesan sebelum hari produksi. Belum masuk hitungan rekomendasi, jadi ditambahkan sendiri.

## Hari buka
Hari yang punya catatan penjualan. Hari toko tutup tidak dihitung saat membuat prediksi.

## Selisih prediksi
Seberapa jauh prediksi dari penjualan sebenarnya, dalam pcs. Di dashboard ditampilkan sebagai rata-rata selisih.
Contoh: selisih rata-rata 2 pcs artinya prediksi biasanya meleset sekitar 2 pcs, bisa lebih atau kurang.
(Untuk tim: ini adalah MAE. Jangan memakai kata "MAE" saat menjawab pemilik.)
