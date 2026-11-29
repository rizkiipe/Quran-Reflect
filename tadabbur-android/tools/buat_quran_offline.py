#!/usr/bin/env python3
"""Membuat data Al-Qur'an offline untuk aplikasi (www/quran/1.json ... 114.json).

Sumber: API yang sama dengan yang dipakai aplikasi (https://api.quran.gading.dev/surah/N): teks Arab,
terjemahan Indonesia, dan tafsir ringkas/lengkap. Tiap surah diverifikasi dengan aturan yang sama dengan aplikasi
(jumlah ayat standar, urutan ayat, teks tidak kosong; total 6.236 ayat). Surah yang gagal verifikasi TIDAK disimpan.

Server gratis itu membatasi sekitar 10 permintaan per 5 menit, jadi skrip memberi jeda ~31 detik per surah
(sekitar 1 jam untuk 114 surah) dan bisa dilanjutkan: surah yang sudah ada dan lolos verifikasi dilewati.

Pemakaian:  python3 tools/buat_quran_offline.py            (dijalankan dari folder tadabbur-android)
            python3 tools/buat_quran_offline.py --jeda 0 --api http://127.0.0.1:8000/surah/   (uji lokal)
"""
import argparse, datetime, hashlib, json, os, re, sys, time, urllib.error, urllib.request

COUNTS = [7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6]
assert len(COUNTS) == 114 and sum(COUNTS) == 6236, 'daftar jumlah ayat bawaan skrip tidak valid'
ARAB = re.compile('[\u0600-\u06FF]')


def ambil(url, percobaan=8):
    tunggu = 45
    for i in range(percobaan):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'quran-reflect-offline-builder/1.0', 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                try:
                    w = int(e.headers.get('Retry-After') or 0)
                except ValueError:
                    w = 0
                w = max(w, tunggu)
                print('  server menjawab %d, menunggu %d detik (percobaan %d/%d)' % (e.code, w, i + 1, percobaan), flush=True)
                time.sleep(w)
                tunggu = min(tunggu * 2, 300)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            print('  gagal mengambil (%s), menunggu %d detik (percobaan %d/%d)' % (e, tunggu, i + 1, percobaan), flush=True)
            time.sleep(tunggu)
            tunggu = min(tunggu * 2, 300)
    raise RuntimeError('gagal mengambil ' + url)


def ringkas(n, j):
    """Verifikasi (aturan sama dengan parse() di aplikasi) lalu ringkas ke bentuk yang dibaca aplikasi."""
    d = j.get('data', j)
    vs = d.get('verses')
    if not vs or len(vs) != COUNTS[n - 1]:
        raise ValueError('surah %d: jumlah ayat %s, seharusnya %d' % (n, len(vs) if vs else 0, COUNTS[n - 1]))
    out = []
    for i, x in enumerate(vs):
        if x['number']['inSurah'] != i + 1:
            raise ValueError('surah %d: urutan ayat salah pada indeks %d' % (n, i + 1))
        arab = x['text']['arab']
        if not isinstance(arab, str) or not arab.strip() or not ARAB.search(arab):
            raise ValueError('surah %d ayat %d: teks Arab kosong atau bukan huruf Arab' % (n, i + 1))
        tr = x['translation']['id']
        if not isinstance(tr, str) or not tr.strip():
            raise ValueError('surah %d ayat %d: terjemahan kosong' % (n, i + 1))
        t = ((x.get('tafsir') or {}).get('id')) or {}
        out.append({'number': {'inSurah': i + 1}, 'text': {'arab': arab}, 'translation': {'id': tr},
                    'tafsir': {'id': {'short': t.get('short') or '', 'long': t.get('long') or ''}}})
    nama = (((d.get('name') or {}).get('transliteration')) or {}).get('id') or ''
    return {'data': {'name': {'transliteration': {'id': nama}}, 'verses': out}}


def tulis(path, data):
    s = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(s)
    os.replace(tmp, path)
    return s.encode('utf-8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--api', default='https://api.quran.gading.dev/surah/')
    ap.add_argument('--keluar', default=os.path.join('www', 'quran'))
    ap.add_argument('--jeda', type=float, default=31.0, help='detik antar permintaan (server gratis: ~10 permintaan/5 menit)')
    a = ap.parse_args()
    os.makedirs(a.keluar, exist_ok=True)
    gagal, sha, baru, lewat = [], {}, 0, 0
    for n in range(1, 115):
        path = os.path.join(a.keluar, '%d.json' % n)
        if os.path.isfile(path):
            try:
                raw = open(path, 'rb').read()
                ringkas(n, json.loads(raw.decode('utf-8')))
                sha[n] = hashlib.sha256(raw).hexdigest()
                lewat += 1
                continue
            except Exception as e:
                print('surah %d: berkas lama tidak valid (%s), diunduh ulang' % (n, e), flush=True)
        try:
            print('surah %d/114 …' % n, flush=True)
            data = ringkas(n, ambil(a.api + str(n)))
            sha[n] = hashlib.sha256(tulis(path, data)).hexdigest()
            baru += 1
        except Exception as e:
            print('GAGAL surah %d: %s' % (n, e), flush=True)
            gagal.append(n)
        if a.jeda and n < 114:
            time.sleep(a.jeda)
    if gagal:
        print('\nSelesai dengan kegagalan pada surah: %s. Jalankan lagi; surah yang sudah lolos akan dilewati.' % gagal)
        return 1
    total = 0
    for n in range(1, 115):
        total += len(json.load(open(os.path.join(a.keluar, '%d.json' % n), encoding='utf-8'))['data']['verses'])
    if total != 6236:
        print('Total ayat %d, seharusnya 6236' % total)
        return 1
    indeks = {'sumber': a.api, 'dibuat': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'jumlah_surah': 114, 'jumlah_ayat': total, 'sha256': sha}
    tulis(os.path.join(a.keluar, 'indeks.json'), indeks)
    print('\nSelesai: 114 surah, %d ayat. Diunduh baru: %d, dilewati (sudah ada): %d.' % (total, baru, lewat))
    return 0


if __name__ == '__main__':
    sys.exit(main())
