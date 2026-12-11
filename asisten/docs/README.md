# Dokumen Internal AI Assistant Bananettes (DRAF)

Bahan rujukan untuk endpoint `POST /v1/assistant/chat` (Kontrak API v1.4, bagian 5, fitur Tambahan).
Asisten hanya boleh menjawab dari dokumen ini dan dari `context` yang dikirim Back-end
(ringkasan penjualan dan prediksi terakhir). Judul dokumen dipakai sebagai `sources[].title`.

Status: **draf minggu 1** (Vinto / AE). Bagian bertanda `⚠️ PERLU KONFIRMASI` belum boleh dipakai
sebagai jawaban sampai dicek ke tim atau ke Kak Aydin.

| File | Isi | Intent utama | Tipe source |
|---|---|---|---|
| [01_profil_bananettes.md](01_profil_bananettes.md) | Usaha, sejarah, lokasi, saluran penjualan, tim, jam operasional | other | panduan |
| [02_produk.md](02_produk.md) | Tiga produk kontrak, harga resmi per rasa dan ukuran, cara pesan dan pre-order | sales | panduan |
| [03_panduan_aplikasi.md](03_panduan_aplikasi.md) | Alur harian, catat, unggah, rekomendasi, dashboard, masalah umum | system_guide | panduan |
| [04_istilah.md](04_istilah.md) | Arti istilah di aplikasi, bahasa sehari-hari | system_guide | panduan |
| [05_rute_aplikasi.md](05_rute_aplikasi.md) + [rute_aplikasi.json](rute_aplikasi.json) | Daftar rute untuk `navigation` | semua | - |
| [06_batasan.md](06_batasan.md) | Yang boleh dan tidak boleh dijawab, kalimat penolakan | other | - |
| [07_contoh_pertanyaan.md](07_contoh_pertanyaan.md) | Contoh pertanyaan per intent (bahan classifier dan tes) | semua | - |
| [08_sop_operasional.md](08_sop_operasional.md) | Ringkasan SOP pesanan, pengemasan, keluhan, QC, kebersihan, stok bahan | system_guide | panduan |

## Aturan menulis dokumen
- Bahasa Indonesia sehari-hari, kalimat pendek. Pengguna: pemilik toko, bukan orang teknis.
- Satu bagian `##` = satu potongan (chunk) untuk pencarian. Usahakan setiap bagian bisa dibaca sendiri.
- Jangan menulis angka prediksi di sini. Angka prediksi dan penjualan selalu datang dari `context`.
- Setiap fakta usaha diberi sumber. Yang belum pasti diberi tanda `⚠️ PERLU KONFIRMASI`.

## Sumber dari owner
PDF SOP owner (Pesanan, Pelatihan Karyawan, Inventory) ada di [`../../eksperimen/rag-bge-m3/doc/`](../../eksperimen/rag-bge-m3/doc/)
dan ikut diindeks oleh `scripts/bangun_asisten.py`. Company Profile dan gambar pricelist disimpan di Drive tim, tidak di repo;
isinya sudah dirangkum di 01_profil_bananettes.md dan 02_produk.md.

## Daftar yang perlu ditanyakan
Sudah terjawab: harga resmi, cara pesan, aturan pre-order (H-1, bulk H-2), lokasi, jam buka (10.00–20.00 WITA, Minggu tutup),
dan penyimpanan (arahan umum: beberapa hari, tempat sejuk). Isi paket Hampers sengaja tidak dimasukkan.

Masih perlu ditanyakan:
- Tidak ada yang mendesak. Rute halaman sudah mengikuti rancangan back-end v1.2 (gambar 06), yang masih berstatus usulan; sesuaikan bila tim FE mengganti nama rute.

Dihapus karena tidak ada di Project Plan final: fitur bot Telegram dan istilah "rentang aman".
