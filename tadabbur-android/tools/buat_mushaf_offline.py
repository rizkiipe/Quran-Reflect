#!/usr/bin/env python3
"""Membuat data mushaf offline (www/mushaf/1.json ... 604.json + indeks.json) dari edisi tajwid alquran.cloud.

Sumber: https://api.alquran.cloud/v1/quran/quran-tajweed (seluruh Al-Qur'an dalam satu permintaan; riwayat Hafs, penomoran
604 halaman mushaf Madinah). Tiap ayat berisi teks dengan penanda hukum tajwid, mis. [q[ق]; aplikasi mewarnainya.

Verifikasi (gagal = tidak ada berkas yang ditulis):
  - 114 surah, jumlah ayat per surah sesuai standar, total 6.236 ayat, urutan ayat benar
  - halaman 1..604, tidak turun, tiap halaman terisi
  - jangkar mushaf Madinah: 1:1=hal.1, 2:1=hal.2, 2:255=hal.42, 3:1=hal.50, 18:1=hal.293, 36:1=hal.440,
    55:1=hal.531, 67:1=hal.562, 112:1=hal.604, ayat terakhir=hal.604
  - penanda tajwid utuh (tanda kurung seimbang), teks Arab tidak kosong
  - bila www/quran/N.json (data offline Al-Qur'an) ada: kerangka huruf tiap ayat dicocokkan dengannya

Pemakaian (dari folder tadabbur-android):  python3 tools/buat_mushaf_offline.py
Uji lokal:  python3 tools/buat_mushaf_offline.py --api http://127.0.0.1:8802/quran-tajweed --keluar /tmp/mushaf
"""
import argparse, datetime, hashlib, json, os, re, sys, time, urllib.error, urllib.request

COUNTS = [7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6]
assert len(COUNTS) == 114 and sum(COUNTS) == 6236
JANGKAR = {(1, 1): 1, (2, 1): 2, (2, 255): 42, (3, 1): 50, (18, 1): 293, (36, 1): 440, (55, 1): 531, (67, 1): 562, (112, 1): 604}
BASMALAH = 'بِسْمِ ٱللَّهِ ٱلرَّحْمَـٰنِ ٱلرَّحِيمِ'
MARK = re.compile(r'\[([a-z])(?::\d+)?\[([^\]]*)\]')


def skel(t):
    t = re.sub('[\u0640\u064B-\u065F\u0670\u06D6-\u06ED\u200C-\u200F]', '', t)
    t = re.sub('[\u0671\u0623\u0625\u0622]', '\u0627', t).replace('\u0649', '\u064A').replace('\u066E', '\u064A').replace('\u0629', '\u0647')
    # alif dibuang: ejaan Utsmani memakai alif kecil (ـٰ) yang dibuang di atas, sedangkan ejaan biasa menulis alif penuh
    return re.sub('[^\u0621-\u064A]', '', t).replace('\u0627', '')


def lev(a, b):
    if not a: return len(b)
    if not b: return len(a)
    p = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        c = [i]
        for j in range(1, len(b) + 1):
            c.append(min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (a[i - 1] != b[j - 1])))
        p = c
    return p[-1]


OPEN = re.compile(r'\[([a-z])(?::\d+)?\[')
BARE = re.compile(r'\[([^\[\]]+)\]')   # penanda tanpa kode aturan, mis. [ٮٰ] (cacat di data sumber)


def segmen(raw, catat=None):
    """Parser penanda tajwid yang mengenal penanda bersarang, mis. [o[X[s[ٱ]\u200c]. Aturan terdalam dipakai."""
    segs, stack, buf, i = [], [], [], 0

    def tutup():
        if buf:
            segs.append((''.join(buf), stack[-1] if stack else None)); del buf[:]
    while i < len(raw):
        m = OPEN.match(raw, i)
        if m: tutup(); stack.append(m.group(1)); i = m.end(); continue
        c = raw[i]
        if c == '[':
            b = BARE.match(raw, i)
            if b:                                   # kurung tanpa kode aturan: ambil isinya sebagai teks biasa (aturan induk bila ada)
                buf.append(b.group(1)); i = b.end()
                if catat is not None: catat.append(b.group(0))
                continue
        if c == ']':
            if not stack: raise ValueError("tanda ']' berlebih pada posisi %d" % i)
            tutup(); stack.pop(); i += 1; continue
        if c == '[': raise ValueError("tanda '[' tidak dikenal pada posisi %d" % i)
        buf.append(c); i += 1
    tutup()
    if stack: raise ValueError('penanda tidak ditutup (%d terbuka)' % len(stack))
    return segs


def urai(raw, catat=None):
    """Daftar kata, tiap kata berisi potongan (teks, aturan). Penanda bersarang diratakan."""
    segs = segmen(raw, catat)
    kata = [[]]
    for t, r in segs:
        for pt in re.split(r'(\s+)', t):
            if pt == '': continue
            if pt.isspace(): kata.append([]); continue
            kata[-1].append((pt, r))
    return [k for k in kata if k]


def polos(kata):
    return ' '.join(''.join(t for t, _ in k) for k in kata)


def serial(kata):
    return ' '.join(''.join(('[%s[%s]' % (r, t)) if r else t for t, r in k) for k in kata)


def ambil(url, percobaan=6):
    tunggu = 30
    for i in range(percobaan):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'quran-reflect-mushaf-builder/1.0', 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                print('  server menjawab %d, menunggu %d detik (%d/%d)' % (e.code, tunggu, i + 1, percobaan), flush=True)
                time.sleep(tunggu); tunggu = min(tunggu * 2, 240); continue
            raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            print('  gagal (%s), menunggu %d detik (%d/%d)' % (e, tunggu, i + 1, percobaan), flush=True)
            time.sleep(tunggu); tunggu = min(tunggu * 2, 240)
    raise RuntimeError('gagal mengambil ' + url)


def olah(j):
    d = j.get('data', j)
    sur = d.get('surahs')
    if not sur or len(sur) != 114:
        raise ValueError('jumlah surah %s, seharusnya 114' % (len(sur) if sur else 0))
    halaman, nama_ar, kode, ayat_hal, surah_hal, juz_hal = {}, [], set(), [], [], {}
    bsm = skel(BASMALAH)
    total, prev, masalah, cacat = 0, 0, [], []
    for n, s in enumerate(sur, 1):
        if s.get('number') != n: raise ValueError('urutan surah salah pada %d' % n)
        ay = s.get('ayahs') or []
        if len(ay) != COUNTS[n - 1]: raise ValueError('surah %d: %d ayat, seharusnya %d' % (n, len(ay), COUNTS[n - 1]))
        nama_ar.append(s.get('name') or '')
        for i, a in enumerate(ay, 1):
            if a.get('numberInSurah') != i: raise ValueError('surah %d: urutan ayat salah pada %d' % (n, i))
            p = a.get('page')
            if not isinstance(p, int) or p < 1 or p > 604: raise ValueError('surah %d ayat %d: halaman tidak valid (%r)' % (n, i, p))
            if p < prev: raise ValueError('surah %d ayat %d: nomor halaman turun (%d setelah %d)' % (n, i, p, prev))
            prev = p
            raw = a.get('text')
            if not isinstance(raw, str) or not raw.strip(): raise ValueError('surah %d ayat %d: teks kosong' % (n, i))
            cacat_bare = []
            try: kata = urai(raw, cacat_bare)
            except ValueError as e:
                mm = re.search(r'posisi (\d+)', str(e)); pos = int(mm.group(1)) if mm else 0
                masalah.append('surah %d ayat %d: %s | sekitar: %s' % (n, i, e, ascii(raw[max(0, pos - 25):pos + 25])))
                continue
            if not kata or not re.search('[\u0600-\u06FF]', polos(kata)): raise ValueError('surah %d ayat %d: bukan teks Arab' % (n, i))
            if cacat_bare: cacat.append('%d:%d %s' % (n, i, ' '.join(ascii(x) for x in cacat_bare)))
            for k in kata:
                for _, r in k:
                    if r: kode.add(r)
            item = {'s': n, 'a': i, 't': serial(kata)}
            if i == 1 and n not in (1, 9):
                item['b'] = 1                                   # basmalah dicetak sebagai baris tersendiri
                if len(kata) > 4 and skel(''.join(t for k in kata[:4] for t, _ in k)) == bsm:
                    item['t'] = serial(kata[4:])                # sumber menyertakan basmalah di awal ayat 1: buang
            if i == 1: surah_hal.append(p)
            ayat_hal.append(p)
            juz = a.get('juz')
            if isinstance(juz, int) and juz not in juz_hal: juz_hal[juz] = p
            halaman.setdefault(p, {'p': p, 'j': juz if isinstance(juz, int) else 0, 'v': []})['v'].append(item)
            total += 1
    if masalah:
        raise ValueError('penanda tajwid tidak utuh pada %d ayat (maks. 15 ditampilkan):\n  %s' % (len(masalah), '\n  '.join(masalah[:15])))
    if len(cacat) > 20: raise ValueError('terlalu banyak penanda tanpa kode aturan (%d ayat): %s' % (len(cacat), '; '.join(cacat[:10])))
    for c in cacat: print('Catatan: penanda tanpa kode aturan diperlakukan sebagai teks biasa di %s' % c, flush=True)
    if total != 6236: raise ValueError('total ayat %d, seharusnya 6236' % total)
    if sorted(halaman) != list(range(1, 605)): raise ValueError('halaman tidak lengkap: ada %d dari 604' % len(halaman))
    for (s, a), p in JANGKAR.items():
        got = ayat_hal[sum(COUNTS[:s - 1]) + a - 1]
        if got != p: raise ValueError('jangkar mushaf Madinah gagal: %d:%d di halaman %d, seharusnya %d' % (s, a, got, p))
    if ayat_hal[-1] != 604: raise ValueError('ayat terakhir tidak di halaman 604')
    if sorted(juz_hal) != list(range(1, 31)): raise ValueError('juz tidak lengkap')
    return halaman, {'nama_ar': nama_ar, 'surah_halaman': surah_hal, 'juz_halaman': [juz_hal[k] for k in range(1, 31)], 'ayat_halaman': ayat_hal, 'kode_tajwid': sorted(kode)}


def cocokkan_quran(halaman, folder):
    """Bila data offline Al-Qur'an ada, kerangka huruf tiap ayat harus mirip (aturan sama dengan aplikasi)."""
    if not os.path.isdir(folder): print('Catatan: %s tidak ada, pencocokan dengan data offline Al-Qur\'an dilewati.' % folder); return
    ada, beda = 0, []
    for n in range(1, 115):
        pth = os.path.join(folder, '%d.json' % n)
        if not os.path.isfile(pth): continue
        v = json.load(open(pth, encoding='utf-8'))['data']['verses']
        ada += 1
        peta = {}
        for pg in halaman.values():
            for x in pg['v']:
                if x['s'] == n: peta[x['a']] = x['t']
        for i, x in enumerate(v, 1):
            a, b = skel(x['text']['arab']), skel(polos(urai(peta[i])))
            L = max(len(a), len(b))
            if L and lev(a, b) / L > 0.2:
                beda.append('surah %d ayat %d: selisih %d/%d | offline=%s | mushaf=%s' % (n, i, lev(a, b), L, ascii(a), ascii(b)))
    if beda:
        raise ValueError('teks mushaf tidak cocok dengan data offline Al-Qur\'an pada %d ayat (maks. 10 ditampilkan):\n  %s' % (len(beda), '\n  '.join(beda[:10])))
    print('Pencocokan dengan data offline Al-Qur\'an: %d surah dicek, semua cocok.' % ada)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--api', default='https://api.alquran.cloud/v1/quran/quran-tajweed')
    ap.add_argument('--keluar', default=os.path.join('www', 'mushaf'))
    ap.add_argument('--quran', default=os.path.join('www', 'quran'))
    a = ap.parse_args()
    print('Mengunduh seluruh Al-Qur\'an dengan tajwid …', flush=True)
    try:
        halaman, ix = olah(ambil(a.api))
        cocokkan_quran(halaman, a.quran)
    except Exception as e:
        print('GAGAL, tidak ada berkas yang ditulis: %s' % e)
        return 1
    os.makedirs(a.keluar, exist_ok=True)
    sha = {}
    for p in range(1, 605):
        s = json.dumps(halaman[p], ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        sha[p] = hashlib.sha256(s).hexdigest()
        with open(os.path.join(a.keluar, '%d.json' % p), 'wb') as f: f.write(s)
    ix.update({'sumber': a.api, 'dibuat': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'halaman': 604, 'ayat': 6236, 'sha256': sha})
    with open(os.path.join(a.keluar, 'indeks.json'), 'w', encoding='utf-8') as f: json.dump(ix, f, ensure_ascii=False, separators=(',', ':'))
    print('Selesai: 604 halaman, 6236 ayat. Kode tajwid di data: %s' % ' '.join(ix['kode_tajwid']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
