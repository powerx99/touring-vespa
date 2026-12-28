// ============================================================
// GERAK VESPA — edit angka di bawah ini untuk mengubah rasa
// berkendaranya. Tidak perlu mengubah kode di bawah garis.
// Kontrol: ←/→ atau A/D = belok, Spasi/↑/W = lompat,
//          ↓/S = rem mendadak (tahan), F = boost x10.
// Di HP ada tombol sentuh di layar.
// ============================================================
export const ATURAN = {
  kecepatanDasar: 17,     // kecepatan jalan normal (m/detik)

  belok: {
    kecepatanGeser: 7,    // seberapa cepat Vespa pindah ke samping
    batasJalan: 3.2,      // jarak maksimum dari tengah jalan
    kemiringan: 0.38,     // miring badan saat belok (radian)
    kecepatanMiring: 8,   // seberapa cepat badan miring/balik tegak
  },

  lompat: {
    tenaga: 7.5,          // kekuatan lompat ke atas
    gravitasi: 22,        // tarikan turun saat di udara
    anggukNaik: -0.18,    // dongak hidung Vespa saat naik
    anggukTurun: 0.22,    // nunduk hidung Vespa saat turun
  },

  rem: {
    kekuatan: 45,         // seberapa mendadak berhenti
    kecepatanMinimum: 2,  // kecepatan paling pelan saat rem ditahan
    angguk: 0.16,         // badan nunduk ke depan saat rem
    lepasRem: 14,         // seberapa cepat kecepatan balik setelah rem dilepas
  },
};
// ============================================================
// Di bawah ini mesin geraknya. Edit hanya kalau perlu.
// ============================================================

export class GerakVespa {
  constructor(aturan = ATURAN) {
    this.a = aturan;
    this.x = 0;                 // posisi samping
    this.y = 0;                 // tinggi lompat
    this.vy = 0;                // kecepatan vertikal
    this.diUdara = false;
    this.kecepatan = aturan.kecepatanDasar;
    this.miring = 0;            // rotation.z rider
    this.angguk = 0;            // rotation.x rider
    this.tombol = { kiri: false, kanan: false, rem: false };
    this._pasangKontrol();
  }

  _pasangKontrol() {
    const peta = {
      ArrowLeft: 'kiri', a: 'kiri', A: 'kiri',
      ArrowRight: 'kanan', d: 'kanan', D: 'kanan',
      ArrowDown: 'rem', s: 'rem', S: 'rem',
    };
    addEventListener('keydown', e => {
      if (peta[e.key]) { this.tombol[peta[e.key]] = true; e.preventDefault(); }
      if (e.key === ' ' || e.key === 'ArrowUp' || e.key === 'w' || e.key === 'W') {
        this.lompat(); e.preventDefault();
      }
    });
    addEventListener('keyup', e => {
      if (peta[e.key]) this.tombol[peta[e.key]] = false;
    });
    this._tombolSentuh();
  }

  _tombolSentuh() {
    const gaya = 'position:fixed;bottom:18px;width:64px;height:64px;' +
      'border-radius:50%;border:2px solid rgba(255,255,255,.55);' +
      'background:rgba(20,16,48,.45);color:#fff;font-size:26px;' +
      'display:flex;align-items:center;justify-content:center;' +
      'touch-action:none;user-select:none;-webkit-user-select:none;z-index:5';
    const buat = (label, css, aksi, lepas) => {
      const b = document.createElement('div');
      b.textContent = label;
      b.style.cssText = gaya + css;
      b.addEventListener('pointerdown', e => { e.preventDefault(); aksi(); });
      if (lepas) {
        b.addEventListener('pointerup', lepas);
        b.addEventListener('pointercancel', lepas);
        b.addEventListener('pointerleave', lepas);
      }
      document.body.appendChild(b);
    };
    buat('◀', ';left:16px', () => this.tombol.kiri = true,
      () => this.tombol.kiri = false);
    buat('▶', ';left:96px', () => this.tombol.kanan = true,
      () => this.tombol.kanan = false);
    buat('⛔', ';right:96px;font-size:22px', () => this.tombol.rem = true,
      () => this.tombol.rem = false);
    buat('⬆', ';right:16px', () => this.lompat());
  }

  lompat() {
    if (this.diUdara) return;
    this.diUdara = true;
    this.vy = this.a.lompat.tenaga;
  }

  // Panggil tiap frame. Mengembalikan kecepatan jalan saat ini.
  update(dt, boost = 1) {
    const a = this.a;

    // Belok: geser samping + badan miring ke arah belok.
    const arah = (this.tombol.kanan ? 1 : 0) - (this.tombol.kiri ? 1 : 0);
    this.x = Math.max(-a.belok.batasJalan,
      Math.min(a.belok.batasJalan, this.x + arah * a.belok.kecepatanGeser * dt));
    const miringTujuan = -arah * a.belok.kemiringan;
    this.miring += (miringTujuan - this.miring) *
      Math.min(1, a.belok.kecepatanMiring * dt);

    // Lompat: naik lalu jatuh kena gravitasi, mendarat di y=0.
    if (this.diUdara) {
      this.vy -= a.lompat.gravitasi * dt;
      this.y += this.vy * dt;
      if (this.y <= 0) { this.y = 0; this.vy = 0; this.diUdara = false; }
    }

    // Rem mendadak: kecepatan jatuh cepat, balik lagi saat dilepas.
    const target = a.kecepatanDasar * boost;
    if (this.tombol.rem) {
      this.kecepatan = Math.max(a.rem.kecepatanMinimum,
        this.kecepatan - a.rem.kekuatan * dt);
    } else if (this.kecepatan < target) {
      this.kecepatan = Math.min(target, this.kecepatan + a.rem.lepasRem * dt);
    } else {
      this.kecepatan = target;
    }

    // Angguk badan: rem nunduk, lompat dongak/nunduk ikut arah gerak.
    let anggukTujuan = this.tombol.rem ? a.rem.angguk : 0;
    if (this.diUdara) {
      anggukTujuan += this.vy > 0 ? a.lompat.anggukNaik : a.lompat.anggukTurun;
    }
    this.angguk += (anggukTujuan - this.angguk) * Math.min(1, 10 * dt);

    return this.kecepatan;
  }
}
