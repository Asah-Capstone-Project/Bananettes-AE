---
judul: Contoh Pertanyaan per Intent
intent: semua
sumber: disusun AE; bahan awal classifier intent dan tes endpoint
---

# Contoh Pertanyaan per Intent

Intent sesuai kontrak: `prediction`, `sales`, `system_guide`, `other`.
Daftar ini bahan awal. Untuk melatih classifier perlu ditambah, idealnya ±50 contoh per intent dengan variasi bahasa santai dan salah ketik.

## prediction
- Berapa banana strudel yang perlu dibuat besok?
- Besok bikin cake berapa?
- Rekomendasi produksi buat hari Sabtu berapa?
- Kenapa nugget disarankan cuma 2?
- Prediksi besok udah keluar belum?
- Strudel besok aman bikin 10 nggak?

## sales
- Kemarin strudel laku berapa?
- Minggu ini sisa produknya berapa?
- Produk apa yang paling laris bulan ini?
- Penjualan cake bulan Oktober gimana?
- Kemarin ada yang sisa nggak?
- Prediksi kemarin meleset berapa?

## system_guide
- Gimana cara unggah file penjualan?
- Kenapa file aku ditolak?
- Format tanggalnya gimana?
- Kok muncul "data belum cukup"?
- Sisa itu maksudnya apa?
- Cara ganti angka yang salah input gimana?
- Penjelasannya nggak muncul, angkanya masih bisa dipakai?

## other (ditolak atau dijawab umum)
- Cuaca besok gimana?
- Buatin caption Instagram dong.
- Resep banana bread yang enak apa?
- Tolong pesenin bahan ke supplier.
- Kamu siapa?  → boleh dijawab singkat: "Aku asisten aplikasi Bananettes untuk membantu soal penjualan dan rekomendasi produksi."

## Contoh jawaban lengkap (format kontrak)
Pertanyaan: "Berapa banana strudel yang perlu dibuat besok?"
```json
{
  "answer": "Rekomendasi terakhir untuk Minggu, 22 November 2026 adalah 50 pcs Banana Strudel.",
  "intent": "prediction",
  "sources": [{"title": "Prediksi 22 November 2026", "type": "prediksi"}],
  "navigation": {"route": "/prediksi", "label": "Buka halaman Prediksi"}
}
```
Angka di contoh ini dari Kontrak API v1.4 dan hanya ilustrasi.
