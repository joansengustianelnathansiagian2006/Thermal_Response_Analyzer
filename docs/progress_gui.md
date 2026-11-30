# Progress GUI — 30 November 2026

## Implementasi

Aplikasi PyQt6/PyQtGraph berukuran awal 1280 × 800 tersedia pada `gui/` dengan
tab Thermal Response, Virtual Oscilloscope, dan RTS Performance Analysis.
Entry point dari root project: `python gui/main.py`. COM15 dan COM16 dapat
dipilih/di-scan serta dihubungkan bersamaan. Worker terpisah membaca serial;
tersedia reconnect, validasi paket, pelacakan sequence, buffer terbatas, ekspor,
grafik timing dan tema gelap.

Parser mengikuti format firmware yang diperiksa. Selain TRACE2 lima field yang
dicetak source Zephyr saat ini, parser menerima varian enam field dengan
`period_ms` yang muncul pada salah satu capture COM16. Periode tersebut harus
250 atau 500 ms. Tidak ada firmware yang diubah atau di-flash.

Suhu m°C dikonversi ke °C, derivative m°C/s ke °C/s, timestamp ms ke sekon.
Nilai sentinel suhu/tau/rise -1 ditampilkan sebagai N/A. Nilai firmware Zephyr
tetap terpisah dan diberi label belum tervalidasi (Tf firmware 40 °C, onset
otomatis). Estimasi Python memerlukan T0, Tf dan onset yang dikonfirmasi.
Garis t10/t90 manual menunjukkan Δt N/A sampai kedua marker digeser; Reset
markers menghapus pengukuran manual. Oscilloscope merekonstruksi waktu task
berdasarkan timestamp perangkat dan bukan pengukuran tegangan.

Grafik Thermal Response, scope dan timing memiliki Auto-scroll aktif secara
default. Pan/zoom manual mematikan Auto-scroll sehingga viewport dapat ditelusuri
tanpa kembali ke data terbaru. Jendela grafik termal default 30 s (dapat diubah);
timebase scope default 0,5 ms/div supaya lebar pulsa eksekusi lebih tampak.
Pulsa yang sangat pendek tetap terlihat sebagai garis tipis sesuai durasinya;
sela antarevent tidak digambar sebagai idle karena status idle tidak diukur.
Screenshot UI demo sintetis yang telah diperiksa: `data/synthetic/results/gui_scope_autoscroll_demo.png`.

## Pengujian offline

Environment lokal: Python 3.12.10, PyQt6 6.12.1, PyQtGraph 0.14.0, NumPy 2.5.5,
PySerial 3.5. Perintah `.venv/Scripts/python.exe -m pytest tests -q` lulus
**26 tes**. `pip check` menyatakan tidak ada dependency rusak. Tes mencakup
parser, dua bentuk TRACE2, konversi unit/sentinel, urutan/gap/reset, analisis
thermal/timing, marker, ekspor, scope, serta reconnect serial tiruan. Demo diberi
label sintetis dan outputnya dipisahkan pada `data/synthetic/`.
Perubahan auto-follow diuji di data demo; validasi COM hardware terakhir di atas
dilakukan sebelum perubahan tampilan ini, sehingga belum diulang untuk perubahan UI.

## Validasi COM aktual terakhir

Skrip `scripts/validate_gui_live.py` berjalan 35,34 s dengan COM15/COM16
bersamaan, pause/resume plot, memutus COM16 sekitar detik 22 dan reconnect
sekitar detik 24. Sesi: `20261130_214134_595174`.

| Indikator sesi | Hasil |
|---|---:|
| DATA1 / DATA2 | 93 / 89 |
| TRACE gabungan (ACQ, TX, PROC) | 275 |
| Pasangan sampel | 89 |
| Paket lengkap ditolak parser GUI | 0 |
| Overflow frame raw | 0 |
| Gap sequence board 1 / 2 | 0 / 4 |
| Heartbeat event loop | 558 |
| Interval heartbeat maksimum | 0,14 s |

Audit offline raw sesi ini mengonfirmasi 186 TRACE dan 89 TRACE2 tanpa frame
malformed atau overflow. Empat gap DATA2 terjadi selama skenario disconnect
COM16 yang disengaja; bukan hasil pengukuran tingkat kehilangan normal. GUI
tetap responsif pada beban sesi ini, tanpa klaim jaminan untuk beban lain.

Pada sesi sebelumnya (`20261130_213914_672200`), raw COM16 memuat varian TRACE2
enam field dan satu overflow serta satu baris berisi byte non-angka. Parser yang
telah diperbarui menerima 112 event TRACE2 dari capture itu; raw mentahnya tetap
tersimpan. Penyebab variasi/frame rusak belum diketahui dan tidak disimpulkan
sebagai kerusakan firmware atau kabel.

Bukti sesi terbaru: `results/gui_live_validation.json`,
`results/gui_live_tab1.png` hingga `gui_live_tab3.png`, raw di
`data/raw/20261130_214134_595174/`, dan CSV parsed di `data/processed/`.
Suhu terakhir yang dilaporkan firmware sekitar 32,5 °C pada kedua board; ini
bukan hasil terkalibrasi atau eksperimen transien. Reconnect diuji dengan
disconnect/reconnect COM16 terencana dan serial tiruan; uji cabut kabel fisik
belum dilakukan.

## Batas dan pekerjaan tersisa

- Eksperimen transien terkontrol, kalibrasi dan penentuan onset/plateau belum ada.
- Tf firmware Zephyr tetap 40 °C dan onset otomatis belum tervalidasi.
- Clock antar-board belum sinkron; latency lintas board tetap N/A.
- Deadline miss tetap N/A karena informasi release/deadline tidak dikirim.
- Sequential baseline belum tersedia, maka hasil baseline N/A.
- Trace software bukan pengganti osiloskop UAS.
- Perbedaan bentuk TRACE2 dan frame rusak dari sesi sebelumnya perlu ditelusuri
  pada pengembangan firmware berikutnya; firmware dipertahankan pada tahap GUI.
