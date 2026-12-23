package __APPID__;

import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.widget.RemoteViews;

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

    /** Ikon gerigi di widget: ketuk untuk membuka slider opacity. */
    static void tombol(Context c, RemoteViews v, int warna) {
        Intent i = new Intent(c, KacaActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
        v.setOnClickPendingIntent(R.id.kaca_btn, PendingIntent.getActivity(c, 9, i,
            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT));
        v.setTextColor(R.id.kaca_btn, warna);
    }
}
