package __APPID__;

import android.content.Context;

/** Opacity kaca untuk semua widget, diatur lewat KacaActivity (tekan lama widget). */
public class WidgetKaca {
    static final String KEY = "kaca_op";

    static int op(Context c) {
        return c.getSharedPreferences(WidgetTema.PREFS, Context.MODE_PRIVATE).getInt(KEY, 75);
    }

    static void simpan(Context c, int op) {
        c.getSharedPreferences(WidgetTema.PREFS, Context.MODE_PRIVATE).edit().putInt(KEY, op).apply();
    }

    /** Versi latar sesuai opacity, mis. widget_bg_pagi_50; bila tidak ada, latar asli. */
    static int latar(Context c, int asli) {
        String nama = c.getResources().getResourceEntryName(asli) + "_" + op(c);
        int r = c.getResources().getIdentifier(nama, "drawable", c.getPackageName());
        return r != 0 ? r : asli;
    }
}
