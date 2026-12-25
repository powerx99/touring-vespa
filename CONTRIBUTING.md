# Kontribusi — Dunia Fantasi Jalan Lurus

Game browser Three.js: jalan lurus tanpa ujung di dunia fantasi malam.
Live: https://powerx99.github.io/touring-vespa/dunia.html
File utama: `dunia.html` (satu file), model GLB di `models/`.

## Aturan wajib
- Target **60 FPS di HP**. Material murah (Lambert/Basic), poly rendah,
  properti secukupnya, satu jalan per segmen, antialias mati, resolusi 1x.
- Jalan berganti desain tiap 1 km: kaca ikan, kaca lava, kristal, pelangi.
- Belum ada kendaraan/karakter (keputusan pemilik, jangan ditambah tanpa izin).
- Tanpa gedung/kota. Dunia fantasi saja.
- Segmen jalan 60 m didaur ulang; jangan buat dunia open-world.
- Model baru dibuat di Blender, digabung per material, ekspor GLB ringan.
- Jangan ubah zona, HUD jarak, atau kontrol boost (tombol F) tanpa alasan kuat.

## Cara kontribusi
1. Fork repo, buat branch.
2. Ubah seperlunya, uji di browser (FPS di HUD).
3. Pull request dengan penjelasan: apa yang berubah, screenshot, FPS sebelum/sesudah.
Pemilik (kanzo) memutuskan desain; maintainer memeriksa kode sebelum merge.
