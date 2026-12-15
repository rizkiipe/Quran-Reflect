#!/usr/bin/env python3
"""Tambah 2 widget sholat (Garis Waktu & Kotak). Jalankan SESUDAH setup_android.py."""
import pathlib, re, sys

MAIN = pathlib.Path("android/app/src/main")
plugins = list(MAIN.glob("java/**/TadabburWidgetPlugin.java"))
if not plugins:
    sys.exit("TadabburWidgetPlugin.java tidak ditemukan; jalankan setelah setup_android.py")
plugin = plugins[0]
PKG = re.search(r"^package\s+([\w.]+);", plugin.read_text(), re.M).group(1)

def tulis(path, isi):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(isi, encoding="utf-8")

# font tetap (Poppins), tidak mengikuti font HP
font = pathlib.Path(__file__).with_name("sh_font.ttf")
if not font.exists():
    sys.exit("sh_font.ttf harus ada di folder yang sama dengan script")
(MAIN / "res/font").mkdir(parents=True, exist_ok=True)
(MAIN / "res/font/sh_font.ttf").write_bytes(font.read_bytes())

def gabung_arab(latin, arab, hasil):
    """Satukan huruf Arab (Amiri Quran) ke dalam font Latin, supaya keduanya terkunci."""
    try:
        import fontTools
    except ImportError:
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--break-system-packages", "-q", "fonttools"])
    import tempfile
    from fontTools import subset
    from fontTools.merge import Merger
    from fontTools.ttLib import TTFont
    from fontTools.ttLib.scaleUpem import scale_upem

    a = TTFont(arab)
    o = subset.Options()
    o.layout_features = ["*"]
    o.notdef_outline = True
    o.drop_tables += ["COLR", "CPAL", "SVG", "DSIG", "FFTM", "meta"]
    sub = subset.Subsetter(o)
    u = [c for r in [(0x600, 0x6FF), (0x750, 0x77F), (0x8A0, 0x8FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF), (0x200C, 0x200F)]
         for c in range(r[0], r[1] + 1)]
    sub.populate(unicodes=u + [0x20, 0x25CC])
    sub.subset(a)
    scale_upem(a, TTFont(latin)["head"].unitsPerEm)
    with tempfile.TemporaryDirectory() as d:
        # Poppins cukup huruf Latin (bagian Devanagari membuat penggabungan gagal)
        l = TTFont(latin)
        sl = subset.Subsetter(o)
        sl.populate(unicodes=list(range(0x20, 0x250)) + list(range(0x2000, 0x2070)))
        sl.subset(l)
        # penggabung tidak mendukung "required feature": jadikan fitur biasa
        for f in (a, l):
            for tag in ("GSUB", "GPOS"):
                if tag not in f or not f[tag].table.ScriptList:
                    continue
                for rec in f[tag].table.ScriptList.ScriptRecord:
                    for ls in [rec.Script.DefaultLangSys] + [x.LangSys for x in rec.Script.LangSysRecord]:
                        if ls and ls.ReqFeatureIndex != 0xFFFF:
                            ls.FeatureIndex.append(ls.ReqFeatureIndex)
                            ls.FeatureCount = len(ls.FeatureIndex)
                            ls.ReqFeatureIndex = 0xFFFF
        a.save(d + "/a.ttf")
        l.save(d + "/l.ttf")
        g = Merger().merge([d + "/l.ttf", d + "/a.ttf"])
    # ruang atas/bawah mengikuti font tertinggi agar harakat tidak terpotong
    h, w = g["hhea"], g["OS/2"]
    h.ascent = w.sTypoAscender = w.usWinAscent = max(h.ascent, a["hhea"].ascent)
    h.descent = w.sTypoDescender = min(h.descent, a["hhea"].descent)
    w.usWinDescent = -h.descent
    g.save(hasil)

amiri = pathlib.Path("www/fonts/AmiriQuran-Regular.ttf")
try:
    gabung_arab(font, amiri, MAIN / "res/font/sh_font.ttf")
    print("Font Arab Amiri Quran digabung")
except Exception as e:
    print("::warning::Font Arab gagal digabung, hanya Poppins yang dipakai:", e)

NS = 'xmlns:android="http://schemas.android.com/apk/res/android"'
W = 'android:layout_width="match_parent" android:layout_height="wrap_content"'
C = 'android:layout_width="wrap_content" android:layout_height="wrap_content"'
KOL = 'android:layout_width="0dp" android:layout_height="wrap_content" android:layout_weight="1" android:orientation="vertical" android:gravity="center_horizontal"'
PUTIH = 'android:textColor="#FFFFFF" android:maxLines="1" android:fontFamily="@font/sh_font"'

def teks(i, size, extra="", dim=C):
    return f'<TextView android:id="@+id/{i}" {dim} {PUTIH} android:textSize="{size}dp" {extra}/>'

def layout(bg, isi):
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<LinearLayout {NS} android:id="@+id/w_root" '
            'android:layout_width="match_parent" android:layout_height="match_parent" android:orientation="vertical" '
            f'android:gravity="center_vertical" android:padding="10dp" android:background="@drawable/{bg}">{isi}</LinearLayout>\n')

HITUNG = f'<Chronometer android:id="@+id/w_hitung" {C} {PUTIH} android:textSize="18dp" android:textStyle="bold" android:includeFontPadding="false"/>'
SISA = 'android:layout_width="0dp" android:layout_height="wrap_content" android:layout_weight="1"'
RAPAT = 'android:includeFontPadding="false"'
NAMA = teks("w_nama", 18, f'android:textStyle="bold" {RAPAT}')

# Garis Waktu (1x4): nama, lokasi/tanggal, hitung mundur dalam satu baris
garis = (f'<LinearLayout {W}>' + NAMA
         + teks("w_info", 11, f'android:alpha="0.85" android:ellipsize="end" android:layout_marginLeft="6dp" android:layout_marginRight="6dp" {RAPAT}', SISA)
         + HITUNG + '</LinearLayout>'
         '<ImageView android:id="@+id/w_track" android:layout_width="match_parent" android:layout_height="14dp" '
         'android:layout_marginTop="2dp" android:scaleType="fitXY"/>'
         f'<LinearLayout {W}>')
for i in range(6):
    garis += (f'<LinearLayout {KOL}>' + teks(f"w_n{i}", 10, RAPAT)
              + teks(f"w_t{i}", 10, f'android:alpha="0.85" {RAPAT}') + '</LinearLayout>')
garis += '</LinearLayout>'

# Kotak (2x4): judul mepet kiri atas, hitung mundur mepet kanan atas, kotak mengisi sisa ruang
kotak = (f'<LinearLayout {W}>' + teks("w_nama", 18, f'android:textStyle="bold" android:ellipsize="end" {RAPAT}', SISA)
         + HITUNG + '</LinearLayout><LinearLayout android:layout_width="match_parent" android:layout_height="0dp" '
         'android:layout_weight="1" android:gravity="center_vertical" android:layout_marginTop="4dp" android:layout_marginBottom="2dp" android:baselineAligned="false">')
for i in range(6):
    kotak += (f'<LinearLayout android:id="@+id/w_k{i}" android:layout_width="0dp" android:layout_height="66dp" android:layout_weight="1" '
              'android:orientation="vertical" android:gravity="center" android:layout_marginLeft="1dp" android:layout_marginRight="1dp" android:background="@drawable/sh_sel">'
              + teks(f"w_n{i}", 12, RAPAT) + teks(f"w_i{i}", 19, RAPAT) + teks(f"w_t{i}", 15, f'android:textStyle="bold" {RAPAT}') + '</LinearLayout>')
kotak += '</LinearLayout>' + teks("w_sunnah", 11, f'android:gravity="center" {RAPAT}', W)

def rapikan(isi):
    return isi.replace("@font/sh_font", "@font/sh_latin")

def pasang(nama, bg, isi, atas):
    x = layout(bg, rapikan(isi)).replace('android:gravity="center_vertical" android:padding="10dp"',
        f'android:paddingLeft="10dp" android:paddingRight="10dp" android:paddingTop="{atas}dp" android:paddingBottom="{atas}dp" android:gravity="center_vertical"')
    tulis(MAIN / f"res/layout/{nama}.xml", x)

# font Latin saja untuk widget sholat: jarak barisnya rapat (tanpa huruf Arab)
(MAIN / "res/font/sh_latin.ttf").write_bytes(font.read_bytes())
pasang("widget_sh_garis", "sh_bg_garis", garis, 4)
pasang("widget_sh_kotak", "sh_bg_kotak", kotak, 6)

def bentuk(nama, isi, r):
    tulis(MAIN / f"res/drawable/{nama}.xml",
          f'<shape {NS} android:shape="rectangle"><corners android:radius="{r}dp"/>{isi}</shape>\n')

bentuk("sh_bg_garis", '<gradient android:angle="0" android:startColor="#B5651D" android:centerColor="#8A6A3A" android:endColor="#2F5D55"/>', 22)
bentuk("sh_bg_kotak", '<gradient android:angle="0" android:startColor="#9C4F52" android:centerColor="#C9776A" android:endColor="#A45A5C"/>', 22)
bentuk("sh_sel", '<solid android:color="#22FFFFFF"/>', 9)
bentuk("sh_sel_on", '<solid android:color="#44FFFFFF"/><stroke android:width="1.5dp" android:color="#FFFFFF"/>', 9)

# latar: 4 tingkat opacity, biasa dan gaya kaca
def warna(hexrgb, a):
    return f"#{round(a * 255):02X}{hexrgb}"

for op in (100, 75, 50, 25, 0):
    k = op / 100
    for nama, (w1, w2, w3) in {"garis": ("B5651D", "8A6A3A", "2F5D55"), "kotak": ("9C4F52", "C9776A", "A45A5C")}.items():
        bentuk(f"sh_bg_{nama}_{op}", f'<gradient android:angle="0" android:startColor="{warna(w1, k)}" '
               f'android:centerColor="{warna(w2, k)}" android:endColor="{warna(w3, k)}"/>', 22)
    bentuk(f"sh_kaca_{op}", f'<gradient android:angle="315" android:startColor="{warna("FFFFFF", .50 * k)}" '
           f'android:centerColor="{warna("18222E", .45 * k)}" android:endColor="{warna("FFFFFF", .28 * k)}"/>'
           + (f'<stroke android:width="1dp" android:color="{warna("FFFFFF", .35 + .35 * k)}"/>' if op else ''), 26)

JAVA = r'''package __PKG__;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.os.SystemClock;
import android.view.View;
import android.widget.RemoteViews;
import org.json.JSONArray;
import org.json.JSONObject;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

public class SholatGaris extends AppWidgetProvider {
    static final String[] NAMA = {"Subuh", "Terbit", "Dzuhur", "Ashar", "Maghrib", "Isya"};
    static final String[] IKON = {"\u263E", "\u263C", "\u2600", "\u2601", "\u263C", "\u263E"};

    @Override
    public void onUpdate(Context c, AppWidgetManager m, int[] ids) { updateAll(c); }

    @Override
    public void onAppWidgetOptionsChanged(Context c, AppWidgetManager m, int id, android.os.Bundle o) { updateAll(c); }

    static void updateAll(Context c) {
        gambar(c, SholatGaris.class, R.layout.widget_sh_garis, false);
        gambar(c, SholatKotak.class, R.layout.widget_sh_kotak, true);
    }

    static int id(Context c, String n) {
        return c.getResources().getIdentifier(n, "id", c.getPackageName());
    }

    static String jam(long ms) {
        return new SimpleDateFormat("HH:mm", Locale.US).format(new Date(ms));
    }

    static final String[] BULAN = {"Muharram", "Safar", "Rabiul Awal", "Rabiul Akhir", "Jumadil Awal",
            "Jumadil Akhir", "Rajab", "Sya’ban", "Ramadhan", "Syawal", "Dzulqa’dah", "Dzulhijjah"};

    // sama dengan fungsi hjri() di index.html (kalender tabular + koreksi hari)
    static String hijriah(int koreksi) {
        java.util.Calendar k = java.util.Calendar.getInstance();
        int y = k.get(java.util.Calendar.YEAR), mo = k.get(java.util.Calendar.MONTH) + 1, d = k.get(java.util.Calendar.DAY_OF_MONTH);
        int a = (14 - mo) / 12, yy = y + 4800 - a, mm = mo + 12 * a - 3;
        int jd = d + (153 * mm + 2) / 5 + 365 * yy + yy / 4 - yy / 100 + yy / 400 - 32045 + koreksi;
        int l = jd - 1948440 + 10632, n = (l - 1) / 10631;
        l = l - 10631 * n + 354;
        int j = ((10985 - l) / 5316) * ((50 * l) / 17719) + (l / 5670) * ((43 * l) / 15238);
        l = l - ((30 - j) / 15) * ((17719 * j) / 50) - (j / 16) * ((15238 * j) / 43) + 29;
        int bln = (24 * l) / 709;
        return (l - (709 * bln) / 24) + " " + BULAN[bln - 1] + " " + (30 * n + j - 30) + " H";
    }

    /** Jalur garis waktu: titik sholat + penanda yang bergerak mendekati sholat berikutnya. pos: -0.5 (ujung kiri) .. 5 (Isya) .. 5.5 (ujung kanan) */
    static android.graphics.Bitmap track(Context c, int lebarDp, double pos) {
        float d = c.getResources().getDisplayMetrics().density;
        int w = Math.round(lebarDp * d), h = Math.round(14 * d);
        android.graphics.Bitmap b = android.graphics.Bitmap.createBitmap(w, h, android.graphics.Bitmap.Config.ARGB_8888);
        android.graphics.Canvas k = new android.graphics.Canvas(b);
        android.graphics.Paint p = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
        float cy = h / 2f, slot = w / 6f;
        float mx = Math.max(6 * d, Math.min(w - 6 * d, (float) ((pos + 0.5) * slot)));
        p.setStyle(android.graphics.Paint.Style.STROKE);
        p.setStrokeCap(android.graphics.Paint.Cap.ROUND);
        p.setStrokeWidth(2 * d);
        p.setColor(0x66FFFFFF);
        k.drawLine(2 * d, cy, w - 2 * d, cy, p);
        p.setStrokeWidth(2.5f * d);
        p.setColor(0xFFFFFFFF);
        k.drawLine(2 * d, cy, mx, cy, p);
        p.setStyle(android.graphics.Paint.Style.FILL);
        for (int i = 0; i < 6; i++) {
            p.setColor(i <= pos + 0.001 ? 0xFFFFFFFF : 0xAAFFFFFF);
            k.drawCircle((i + 0.5f) * slot, cy, 3 * d, p);
        }
        p.setColor(0x55FFFFFF);
        k.drawCircle(mx, cy, 6.5f * d, p);
        p.setColor(0xFFFFFFFF);
        k.drawCircle(mx, cy, 4.5f * d, p);
        return b;
    }

    static void gambar(Context c, Class<?> cls, int layout, boolean kotak) {
        AppWidgetManager m = AppWidgetManager.getInstance(c);
        int[] ids = m.getAppWidgetIds(new ComponentName(c, cls));
        if (ids.length == 0) return;
        RemoteViews v = new RemoteViews(c.getPackageName(), layout);
        double[] pos = {-9};
        Intent buka = c.getPackageManager().getLaunchIntentForPackage(c.getPackageName());
        v.setOnClickPendingIntent(R.id.w_root, PendingIntent.getActivity(c, 0, buka, PendingIntent.FLAG_IMMUTABLE));
        try {
            JSONObject o = new JSONObject(c.getSharedPreferences(AyatWidget.PREFS, Context.MODE_PRIVATE).getString("sholat", ""));
            SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
            long now = System.currentTimeMillis();
            JSONArray hari = o.getJSONObject("days").getJSONArray(f.format(new Date(now)));
            int nx = -1;
            for (int i = 0; i < 6 && nx < 0; i++) if (hari.getLong(i + 1) > now) nx = i;
            boolean lewat = nx < 0;
            long target;
            if (nx >= 0) target = hari.getLong(nx + 1);
            else {
                nx = 0;
                target = o.getJSONObject("days").getJSONArray(f.format(new Date(now + 86400000L))).getLong(1);
            }
            double fr;
            if (lewat) {
                long a = hari.getLong(6);
                fr = (double) (now - a) / (target - a);
                pos[0] = 5 + 0.5 * fr;
            } else if (nx == 0) {
                long a = hari.getLong(6) - 86400000L;
                fr = (double) (now - a) / (hari.getLong(1) - a);
                pos[0] = -0.5 + 0.5 * fr;
            } else {
                long a = hari.getLong(nx), b = hari.getLong(nx + 1);
                fr = (double) (now - a) / (b - a);
                pos[0] = (nx - 1) + fr;
            }
            pos[0] = Math.max(-0.5, Math.min(5.5, pos[0]));
            int op = o.optInt("op", 100);
            String latar = (o.optInt("gl") == 1 ? "sh_kaca_" : kotak ? "sh_bg_kotak_" : "sh_bg_garis_") + op;
            int res = c.getResources().getIdentifier(latar, "drawable", c.getPackageName());
            if (res != 0) v.setInt(R.id.w_root, "setBackgroundResource", res);
            v.setTextViewText(R.id.w_nama, kotak ? hijriah(o.optInt("hk")) : NAMA[nx] + " " + jam(target));
            if (Build.VERSION.SDK_INT >= 24) {
                v.setChronometerCountDown(R.id.w_hitung, true);
                v.setChronometer(R.id.w_hitung, SystemClock.elapsedRealtime() + target - now, null, true);
            } else v.setViewVisibility(R.id.w_hitung, View.GONE);
            if (!kotak) v.setTextViewText(R.id.w_info, o.optString("nama") + "  "
                    + new SimpleDateFormat("EEEE, d MMMM", new Locale("id", "ID")).format(new Date(now)));
            // perkiraan: Isyraq = Terbit + 15 mnt, Istiwa = Dzuhur - 2 mnt, Isfirar = Maghrib - 20 mnt
            if (kotak) v.setTextViewText(R.id.w_sunnah, "Isyraq " + jam(hari.getLong(2) + 15 * 60000L)
                    + "   Istiwa " + jam(hari.getLong(3) - 2 * 60000L)
                    + "   Isfirar " + jam(hari.getLong(5) - 20 * 60000L));
            for (int i = 0; i < 6; i++) {
                v.setTextViewText(id(c, "w_n" + i), NAMA[i]);
                v.setTextViewText(id(c, "w_t" + i), jam(hari.getLong(i + 1)));
                if (kotak) {
                    v.setTextViewText(id(c, "w_i" + i), IKON[i] + "\uFE0E");
                    v.setInt(id(c, "w_k" + i), "setBackgroundResource", i == nx ? R.drawable.sh_sel_on : R.drawable.sh_sel);
                }
            }
            PendingIntent lagi = PendingIntent.getBroadcast(c, 7, new Intent(c, cls)
                    .setAction(AppWidgetManager.ACTION_APPWIDGET_UPDATE)
                    .putExtra(AppWidgetManager.EXTRA_APPWIDGET_IDS, ids),
                    PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
            ((AlarmManager) c.getSystemService(Context.ALARM_SERVICE)).set(AlarmManager.RTC, kotak ? target + 1000 : Math.min(target + 1000, now + 300000L), lagi);
        } catch (Exception e) {
            v.setTextViewText(R.id.w_nama, "Buka aplikasi dulu");
            v.setViewVisibility(R.id.w_hitung, View.GONE);
        }
        for (int wid : ids) {
            if (!kotak && pos[0] > -5) {
                int dp = m.getAppWidgetOptions(wid).getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 300);
                v.setImageViewBitmap(R.id.w_track, track(c, Math.max(120, dp - 20), pos[0]));
            }
            m.updateAppWidget(wid, v);
        }
    }
}
'''
tulis(plugin.parent / "SholatGaris.java", JAVA.replace("__PKG__", PKG))
tulis(plugin.parent / "SholatKotak.java", f"package {PKG};\n\npublic class SholatKotak extends SholatGaris {{}}\n")

penerima = ""
for cls, res, label in [("SholatGaris", "garis", "Sholat: Garis Waktu"), ("SholatKotak", "kotak", "Sholat: Kotak Jadwal")]:
    tinggi, sel, kecil = (40, 1, 40) if res == "garis" else (110, 2, 125)
    tulis(MAIN / f"res/xml/sh_info_{res}.xml",
          f'<appwidget-provider {NS} android:minWidth="250dp" android:minHeight="{tinggi}dp" android:targetCellWidth="4" '
          f'android:targetCellHeight="{sel}" android:minResizeWidth="180dp" android:minResizeHeight="{kecil}dp" '
          f'android:updatePeriodMillis="1800000" android:initialLayout="@layout/widget_sh_{res}" '
          'android:resizeMode="horizontal|vertical" android:widgetCategory="home_screen"/>\n')
    penerima += (f'<receiver android:name="{PKG}.{cls}" android:label="{label}" android:exported="false">'
                 '<intent-filter><action android:name="android.appwidget.action.APPWIDGET_UPDATE"/></intent-filter>'
                 f'<meta-data android:name="android.appwidget.provider" android:resource="@xml/sh_info_{res}"/></receiver>\n')

man = MAIN / "AndroidManifest.xml"
s = man.read_text()
if ".SholatGaris" not in s:
    man.write_text(s.replace("</application>", penerima + "</application>"))

p = plugin.read_text()
if "SholatGaris.updateAll" not in p:
    tanda = "SholatWidget.updateAll(c);"
    if tanda not in p:
        sys.exit("Baris SholatWidget.updateAll(c) tidak ditemukan di plugin")
    plugin.write_text(p.replace(tanda, tanda + "\n        SholatGaris.updateAll(c);"))
# font tetap juga untuk widget lama
for lay in MAIN.glob("res/layout*/widget*.xml"):
    x = lay.read_text(encoding="utf-8")
    baru = re.sub(r"<(TextView|Chronometer|TextClock|Button)\b[^>]*>",
        lambda m: m.group(0) if "android:fontFamily" in m.group(0) and "@font/sh_font" in m.group(0)
        else m.group(0) if "@font/sh_latin" in m.group(0)
        else re.sub(r'\s+android:fontFamily="[^"]*"', "", m.group(0)).replace(
            "<" + m.group(1), "<" + m.group(1) + ' android:fontFamily="@font/sh_font"', 1), x)
    if "sholat" in lay.name or lay.name.startswith("widget_sh_"):
        baru = baru.replace("@font/sh_font", "@font/sh_latin")
    lay.write_text(baru, encoding="utf-8")

# pengaturan tampilan widget di halaman Jadwal sholat
web = pathlib.Path("www/index.html")
h = web.read_text(encoding="utf-8")
if "wg_op" not in h:
    kartu = r"""+(NATIVE?'<article class="card" style="--c:var(--teal)"><div class="hd"><b>Tampilan widget sholat</b></div><p class="mk"><b>Opacity</b></p><div class="chips">'+[100,75,50,25,0].map(function(n){return ib('wgop:'+n,n+'%',ls('wg_op',100)===n)}).join('')+'</div><p class="mk"><b>Gaya</b></p><div class="chips">'+ib('wggl:0','Warna',!ls('wg_gl',0))+ib('wggl:1','Kaca',ls('wg_gl',0)===1)+'</div></article>':'')
   """
    for lama, baru in [
        ("hk:ls('hj_kor',0)}", "hk:ls('hj_kor',0),op:ls('wg_op',100),gl:ls('wg_gl',0)}"),
        ("""+'<p class="note">Waktu dihitung di HP""", kartu + """+'<p class="note">Waktu dihitung di HP"""),
        ("else if(a.indexOf('w:')===0){", "else if(a.indexOf('wg')===0){var q=a.split(':');sv('wg_'+q[0].slice(2),+q[1]);shSimpanWidget()}\n    else if(a.indexOf('w:')===0){")]:
        if lama not in h:
            sys.exit("index.html berbeda dari yang diharapkan: " + lama)
        h = h.replace(lama, baru, 1)
    web.write_text(h, encoding="utf-8")

print("2 widget sholat ditambahkan:", PKG)
