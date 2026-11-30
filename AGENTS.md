# Pedoman proyek Thermal Response RTS

- Gunakan `.agents/skills/thermal-response-rts/SKILL.md` sebagai pedoman teknis.
- Sumber utama: PDF petunjuk UAS dan gambar rangkaian di `docs/`.
- Bahasa dokumentasi: Indonesia. Pertahankan sumber asli dan data raw.
- Tahap yang diotorisasi saat ini mencakup pengembangan dan validasi GUI.
  Pertahankan firmware; jangan melakukan flash sebelum diminta.
- Board, SoC, jumlah core, port USB dan pin harus diverifikasi sebelum memilih
  FQBN Arduino, target Zephyr, atau overlay. Nilai null berarti belum diketahui.
- Gunakan `.venv` Python lokal; pisahkan environment Zephyr dari environment GUI.
- Jangan commit environment, SDK, build, konfigurasi perangkat lokal atau rahasia.
- Bedakan pemeriksaan dependency, build, simulasi dan pengujian hardware.
- Virtual oscilloscope belum disetujui sebagai pengganti osiloskop wajib UAS.

