// ============================================================
// GERAK VESPA — edit angka di bawah ini untuk mengubah rasa
// berkendaranya. Tidak perlu mengubah kode di bawah garis.
//
// Keyboard: A/D atau ←/→ = belok
//           W/↑ (tahan)  = GAS POL, roda depan terangkat
//           S/↓ (tahan)  = rem mendadak, roda belakang terangkat
//           Spasi        = lompat
//           (di udara W = dongak, S = nunduk)
// Gamepad : stik kiri = belok, RT = gas, LT = rem, A = lompat
// HP      : tombol sentuh di layar
// Boost F : tetap diatur game lewat update(dt, boost)
// ============================================================
export const ATURAN = {
  kecepatanDasar: 17,     // kecepatan jalan normal (m/detik)

  gas: {
    kecepatanMaks: 28,    // kecepatan saat gas pol
    tarikan: 11,          // akselerasi saat gas pol
    kembali: 14,          // akselerasi balik ke normal (setelah rem) / boost
    lepas: 6,             // perlambatan saat gas/boost dilepas
  },

  belok: {
    kecepatanGeser: 7,    // kecepatan pindah ke samping
    batasJalan: 3.2,      // jarak maksimum dari tengah jalan
    kemiringan: 0.42,     // miring badan saat belok (radian)
    responSetir: 9,       // makin kecil = setir makin halus/berat
    responGeser: 7,       // makin kecil = makin terasa punya bobot
    kecepatanMiring: 8,   // seberapa cepat badan miring/balik tegak
    saatWheelie: 0.45,    // sisa kendali belok saat roda depan di udara
  },

  lompat: {
    tenaga: 7.5,          // kekuatan lompat ke atas
    gravitasi: 22,        // tarikan turun saat di udara
    anggukNaik: -0.18,    // dongak hidung Vespa saat naik
    anggukTurun: 0.22,    // nunduk hidung Vespa saat turun
    condongUdara: 0.25,   // tambahan dongak/nunduk dari W/S di udara
  },

  rem: {
    kekuatan: 18,         // seberapa mendadak berhenti
    kecepatanMinimum: 2,  // kecepatan paling pelan saat rem ditahan
  },

  wheelie: {
    sudut: 0.55,          // tinggi angkatan roda depan (radian, ±31°)
    goyang: 0.035,        // goyang keseimbangan saat ditahan
  },

  stoppie: {
    sudut: 0.45,          // tinggi angkatan roda belakang (±26°)
    kecepatanMin: 5,      // di bawah ini roda belakang turun lagi
  },

  pegas: {
    kaku: 70,             // makin besar = angkat/turun makin cepat
    redam: 12,            // makin kecil = makin memantul
    pantulMendarat: 0.25, // pantulan roda saat menghantam aspal
  },

  badan: {
    sumbuRodaBelakang: 0.65, // jarak tengah Vespa ke roda belakang
    sumbuRodaDepan: 0.71,    // jarak tengah Vespa ke roda depan
    skala: 1,                // samakan dengan scale model di game
    arahAngguk: -1,           // ganti -1 kalau roda yang terangkat terbalik
  },
};
// ============================================================
// Di bawah ini mesin geraknya. Edit hanya kalau perlu.
// ============================================================

// Peredam halus yang hasilnya sama di 30, 60, atau 120 FPS.
const redam = (dari, ke, laju, dt) => ke + (dari - ke) * Math.exp(-laju * dt);
const jepit = (v, min, maks) => Math.max(min, Math.min(maks, v));
const dekati = (dari, ke, langkah) =>
  dari < ke ? Math.min(ke, dari + langkah) : Math.max(ke, dari - langkah);

export class GerakVespa {
  constructor(aturan = ATURAN) {
    this.a = aturan;
    this.x = 0;                 // posisi samping
    this.y = 0;                 // position.y rider (lompat + angkatan roda)
    this.tinggiLompat = 0;      // tinggi lompat murni (pakai untuk tabrakan)
    this.vx = 0;                // kecepatan samping
    this.vy = 0;                // kecepatan vertikal
    this.diUdara = false;
    this.kecepatan = aturan.kecepatanDasar;
    this.setir = 0;             // setir yang sudah dihaluskan, -1..1
    this.miring = 0;            // rotation.z rider
    this.angguk = 0;            // rotation.x rider
    this.wheelie = false;       // bisa dipakai untuk skor/efek suara
    this.stoppie = false;       // bisa dipakai untuk efek asap/decit
    this._pitch = 0;            // + nunduk, - dongak
    this._vPitch = 0;
    this._waktu = 0;
    this._analog = { setir: 0, gas: false, rem: false, lompat: false };
    this.tombol = { kiri: false, kanan: false, gas: false, rem: false };
    this._pasangKontrol();
  }

  _pasangKontrol() {
    const peta = {
      arrowleft: 'kiri', a: 'kiri',
      arrowright: 'kanan', d: 'kanan',
      arrowup: 'gas', w: 'gas',
      arrowdown: 'rem', s: 'rem',
    };
    addEventListener('keydown', e => {
      const t = peta[e.key.toLowerCase()];
      if (t) { this.tombol[t] = true; e.preventDefault(); }
      if (e.key === ' ') { if (!e.repeat) this.lompat(); e.preventDefault(); }
    });
    addEventListener('keyup', e => {
      const t = peta[e.key.toLowerCase()];
      if (t) this.tombol[t] = false;
    });
    // Pindah tab saat tombol ditahan: jangan sampai "nyangkut".
    addEventListener('blur', () => {
      for (const k in this.tombol) this.tombol[k] = false;
    });
    this._tombolSentuh();
  }

  _tombolSentuh() {
    const gaya = 'position:fixed;width:64px;height:64px;' +
      'border-radius:50%;border:2px solid rgba(255,255,255,.55);' +
      'background:rgba(20,16,48,.45);color:#fff;font-size:26px;' +
      'display:flex;align-items:center;justify-content:center;' +
      'touch-action:none;user-select:none;-webkit-user-select:none;z-index:5';
    const buat = (label, css, aksi, lepas) => {
      const b = document.createElement('div');
      b.textContent = label;
      b.style.cssText = gaya + css;
      b.addEventListener('pointerdown', e => { e.preventDefault(); aksi(); });
      b.addEventListener('contextmenu', e => e.preventDefault());
      if (lepas) {
        b.addEventListener('pointerup', lepas);
        b.addEventListener('pointercancel', lepas);
        b.addEventListener('pointerleave', lepas);
      }
      document.body.appendChild(b);
    };
    const tahan = (label, css, nama) => buat(label, css,
      () => this.tombol[nama] = true, () => this.tombol[nama] = false);
    tahan('◀', ';left:16px;bottom:18px', 'kiri');
    tahan('▶', ';left:96px;bottom:18px', 'kanan');
    tahan('⛔', ';right:96px;bottom:18px;font-size:22px', 'rem');
    tahan('GAS', ';right:16px;bottom:18px;font-size:18px', 'gas');
    buat('⬆', ';right:16px;bottom:98px', () => this.lompat());
  }

  _bacaGamepad() {
    const p = globalThis.navigator?.getGamepads?.()[0];
    const g = this._analog;
    if (!p) { g.setir = 0; g.gas = g.rem = g.lompat = false; return; }
    const sx = p.axes[0] || 0;
    g.setir = Math.abs(sx) < 0.15 ? 0 : sx;
    g.gas = (p.buttons[7]?.value || 0) > 0.6;
    g.rem = (p.buttons[6]?.value || 0) > 0.4;
    const a = !!p.buttons[0]?.pressed;
    if (a && !g.lompat) this.lompat();
    g.lompat = a;
  }

  lompat() {
    if (this.diUdara) return;
    this.diUdara = true;
    this.vy = this.a.lompat.tenaga;
  }

  // Panggil tiap frame. Mengembalikan kecepatan jalan saat ini.
  update(dt, boost = 1) {
    dt = Math.min(dt, 0.05);    // tahan lonjakan saat frame tersendat
    if (!(dt > 0)) return this.kecepatan;
    const a = this.a;
    this._waktu += dt;
    this._bacaGamepad();

    const gas = this.tombol.gas || this._analog.gas;
    const rem = this.tombol.rem || this._analog.rem;
    const tombolArah = (this.tombol.kanan ? 1 : 0) - (this.tombol.kiri ? 1 : 0);
    const arah = tombolArah || this._analog.setir;

    // ---- Kecepatan ----
    const target = (gas ? a.gas.kecepatanMaks : a.kecepatanDasar) * boost;
    if (rem && !this.diUdara) {
      this.kecepatan = Math.max(a.rem.kecepatanMinimum,
        this.kecepatan - a.rem.kekuatan * dt);
    } else if (this.kecepatan < target) {
      const laju = gas && this.kecepatan >= a.kecepatanDasar
        ? a.gas.tarikan : a.gas.kembali;
      this.kecepatan = Math.min(target, this.kecepatan + laju * dt);
    } else {
      this.kecepatan = dekati(this.kecepatan, target,
        Math.max(a.gas.lepas, (this.kecepatan - target) * 2) * dt);
    }

    // ---- Belok: setir halus, Vespa punya bobot ----
    this.setir = redam(this.setir, arah, a.belok.responSetir, dt);
    let kendali = jepit(this.kecepatan / 8, 0.35, 1); // pelan = setir berat
    if (this.wheelie) kendali *= a.belok.saatWheelie;
    if (this.diUdara) kendali *= 0.6;
    this.vx = redam(this.vx, this.setir * a.belok.kecepatanGeser * kendali,
      a.belok.responGeser, dt);
    this.x += this.vx * dt;
    if (Math.abs(this.x) >= a.belok.batasJalan) {
      this.x = Math.sign(this.x) * a.belok.batasJalan;
      this.vx = 0;
    }
    // Miring mengikuti setir + gerak samping yang benar-benar terjadi.
    const porsi = jepit(0.5 * this.setir +
      0.5 * this.vx / a.belok.kecepatanGeser, -1, 1);
    this.miring = redam(this.miring, -porsi * a.belok.kemiringan,
      a.belok.kecepatanMiring, dt);

    // ---- Lompat ----
    let mendarat = false;
    if (this.diUdara) {
      this.vy -= a.lompat.gravitasi * dt;
      this.tinggiLompat += this.vy * dt;
      if (this.tinggiLompat <= 0) {
        this.tinggiLompat = 0; this.vy = 0; this.diUdara = false; mendarat = true;
      }
    }

    // ---- Angguk, wheelie, stoppie ----
    let tujuan = 0;
    this.wheelie = this.stoppie = false;
    if (this.diUdara) {
      tujuan = this.vy > 0 ? a.lompat.anggukNaik : a.lompat.anggukTurun;
      tujuan += ((rem ? 1 : 0) - (gas ? 1 : 0)) * a.lompat.condongUdara;
    } else if (rem) {                         // rem menang atas gas
      const k = jepit((this.kecepatan - a.stoppie.kecepatanMin) / 4, 0, 1);
      tujuan = a.stoppie.sudut * k;
      this.stoppie = k > 0.1;
    } else if (gas) {
      tujuan = -a.wheelie.sudut +
        Math.sin(this._waktu * 5) * a.wheelie.goyang;
      this.wheelie = true;
    }

    // Pegas, dihitung dalam langkah kecil supaya stabil.
    const n = Math.ceil(dt / 0.008);
    const h = dt / n;
    for (let i = 0; i < n; i++) {
      this._vPitch += ((tujuan - this._pitch) * a.pegas.kaku -
        this._vPitch * a.pegas.redam) * h;
      const baru = this._pitch + this._vPitch * h;
      // Roda yang turun menghantam aspal memantul, tidak tembus ke sisi lain.
      if (!this.diUdara && tujuan === 0 && this._pitch * baru < 0) {
        this._pitch = 0;
        this._vPitch *= -a.pegas.pantulMendarat;
      } else {
        this._pitch = baru;
      }
    }
    if (mendarat) this._vPitch *= 0.3;

    // Putar dengan tumpuan di ban: titik tengah Vespa harus ikut naik.
    const p = this._pitch;
    const sumbu = p < 0 ? a.badan.sumbuRodaBelakang : a.badan.sumbuRodaDepan;
    const menapak = jepit(1 - this.tinggiLompat / 0.4, 0, 1);
    const angkat = Math.sin(Math.abs(p)) * sumbu * a.badan.skala * menapak;

    this.angguk = p * a.badan.arahAngguk;
    this.y = this.tinggiLompat + angkat;
    return this.kecepatan;
  }
}
