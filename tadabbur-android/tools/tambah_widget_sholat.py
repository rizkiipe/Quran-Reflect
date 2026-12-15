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

HITUNG = f'<Chronometer android:id="@+id/w_hitung" {C} {PUTIH} android:textSize="18dp" android:textStyle="bold"/>'
KEPALA = (f'<LinearLayout {W} android:gravity="center_vertical">'
          + teks("w_nama", 18, 'android:textStyle="bold" android:ellipsize="end"',
                 'android:layout_width="0dp" android:layout_height="wrap_content" android:layout_weight="1"')
          + HITUNG + '</LinearLayout>')

garis = KEPALA + teks("w_info", 11, 'android:alpha="0.85"') + f'<LinearLayout {W} android:layout_marginTop="8dp">'
for i in range(6):
    garis += (f'<LinearLayout {KOL}><FrameLayout android:layout_width="match_parent" android:layout_height="16dp">'
              '<ImageView android:layout_width="match_parent" android:layout_height="2dp" android:layout_gravity="center" android:background="#66FFFFFF"/>'
              + teks(f"w_d{i}", 11, 'android:layout_gravity="center" android:includeFontPadding="false"')
              + '</FrameLayout>' + teks(f"w_n{i}", 10) + teks(f"w_t{i}", 10, 'android:alpha="0.85"') + '</LinearLayout>')
garis += '</LinearLayout>'

kotak = KEPALA + f'<LinearLayout {W} android:layout_marginTop="6dp" android:baselineAligned="false">'
for i in range(6):
    kotak += (f'<LinearLayout android:id="@+id/w_k{i}" {KOL} android:layout_marginLeft="1dp" android:layout_marginRight="1dp" '
              'android:paddingTop="3dp" android:paddingBottom="3dp" android:background="@drawable/sh_sel">'
              + teks(f"w_n{i}", 9) + teks(f"w_i{i}", 15) + teks(f"w_t{i}", 11, 'android:textStyle="bold"') + '</LinearLayout>')
kotak += '</LinearLayout>'

tulis(MAIN / "res/layout/widget_sh_garis.xml", layout("sh_bg_garis", garis))
tulis(MAIN / "res/layout/widget_sh_kotak.xml", layout("sh_bg_kotak", kotak))

def bentuk(nama, isi, r):
    tulis(MAIN / f"res/drawable/{nama}.xml",
          f'<shape {NS} android:shape="rectangle"><corners android:radius="{r}dp"/>{isi}</shape>\n')

bentuk("sh_bg_garis", '<gradient android:angle="0" android:startColor="#B5651D" android:centerColor="#8A6A3A" android:endColor="#2F5D55"/>', 22)
bentuk("sh_bg_kotak", '<gradient android:angle="0" android:startColor="#9C4F52" android:centerColor="#C9776A" android:endColor="#A45A5C"/>', 22)
bentuk("sh_sel", '<solid android:color="#22FFFFFF"/>', 9)
bentuk("sh_sel_on", '<solid android:color="#44FFFFFF"/><stroke android:width="1.5dp" android:color="#FFFFFF"/>', 9)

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

    static void gambar(Context c, Class<?> cls, int layout, boolean kotak) {
        AppWidgetManager m = AppWidgetManager.getInstance(c);
        int[] ids = m.getAppWidgetIds(new ComponentName(c, cls));
        if (ids.length == 0) return;
        RemoteViews v = new RemoteViews(c.getPackageName(), layout);
        Intent buka = c.getPackageManager().getLaunchIntentForPackage(c.getPackageName());
        v.setOnClickPendingIntent(R.id.w_root, PendingIntent.getActivity(c, 0, buka, PendingIntent.FLAG_IMMUTABLE));
        try {
            JSONObject o = new JSONObject(c.getSharedPreferences(AyatWidget.PREFS, Context.MODE_PRIVATE).getString("sholat", ""));
            SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
            long now = System.currentTimeMillis();
            JSONArray hari = o.getJSONObject("days").getJSONArray(f.format(new Date(now)));
            int nx = -1;
            for (int i = 0; i < 6 && nx < 0; i++) if (hari.getLong(i + 1) > now) nx = i;
            long target;
            if (nx >= 0) target = hari.getLong(nx + 1);
            else {
                nx = 0;
                target = o.getJSONObject("days").getJSONArray(f.format(new Date(now + 86400000L))).getLong(1);
            }
            v.setTextViewText(R.id.w_nama, NAMA[nx] + " " + jam(target));
            if (Build.VERSION.SDK_INT >= 24) {
                v.setChronometerCountDown(R.id.w_hitung, true);
                v.setChronometer(R.id.w_hitung, SystemClock.elapsedRealtime() + target - now, null, true);
            } else v.setViewVisibility(R.id.w_hitung, View.GONE);
            if (!kotak) v.setTextViewText(R.id.w_info, o.optString("nama") + "  "
                    + new SimpleDateFormat("EEEE, d MMMM", new Locale("id", "ID")).format(new Date(now)));
            for (int i = 0; i < 6; i++) {
                v.setTextViewText(id(c, "w_n" + i), NAMA[i]);
                v.setTextViewText(id(c, "w_t" + i), jam(hari.getLong(i + 1)));
                if (kotak) {
                    v.setTextViewText(id(c, "w_i" + i), IKON[i] + "\uFE0E");
                    v.setInt(id(c, "w_k" + i), "setBackgroundResource", i == nx ? R.drawable.sh_sel_on : R.drawable.sh_sel);
                } else v.setTextViewText(id(c, "w_d" + i), i == nx ? "\u2B24" : "\u25CF");
            }
            PendingIntent lagi = PendingIntent.getBroadcast(c, 7, new Intent(c, cls)
                    .setAction(AppWidgetManager.ACTION_APPWIDGET_UPDATE)
                    .putExtra(AppWidgetManager.EXTRA_APPWIDGET_IDS, ids),
                    PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
            ((AlarmManager) c.getSystemService(Context.ALARM_SERVICE)).set(AlarmManager.RTC, target + 1000, lagi);
        } catch (Exception e) {
            v.setTextViewText(R.id.w_nama, "Buka aplikasi dulu");
            v.setViewVisibility(R.id.w_hitung, View.GONE);
        }
        m.updateAppWidget(ids, v);
    }
}
'''
tulis(plugin.parent / "SholatGaris.java", JAVA.replace("__PKG__", PKG))
tulis(plugin.parent / "SholatKotak.java", f"package {PKG};\n\npublic class SholatKotak extends SholatGaris {{}}\n")

penerima = ""
for cls, res, label in [("SholatGaris", "garis", "Sholat: Garis Waktu"), ("SholatKotak", "kotak", "Sholat: Kotak Jadwal")]:
    tulis(MAIN / f"res/xml/sh_info_{res}.xml",
          f'<appwidget-provider {NS} android:minWidth="250dp" android:minHeight="110dp" android:minResizeWidth="180dp" android:minResizeHeight="100dp" android:targetCellWidth="4" '
          f'android:targetCellHeight="2" android:updatePeriodMillis="1800000" android:initialLayout="@layout/widget_sh_{res}" '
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
        else re.sub(r'\s+android:fontFamily="[^"]*"', "", m.group(0)).replace(
            "<" + m.group(1), "<" + m.group(1) + ' android:fontFamily="@font/sh_font"', 1), x)
    lay.write_text(baru, encoding="utf-8")

print("2 widget sholat ditambahkan:", PKG)
