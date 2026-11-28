package __APPID__;

import android.content.Intent;
import android.webkit.ValueCallback;
import androidx.activity.ComponentActivity;
import androidx.activity.OnBackPressedCallback;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/** Menerima perintah "buka menu tertentu" dari widget, dan mengatur tombol Kembali Android: halaman web diberi kesempatan menangani dulu (kembali satu layar), baru aplikasi ditutup. */
@CapacitorPlugin(name = "TadabburNav")
public class NavPlugin extends Plugin {
    static final String EXTRA = "tadabbur_tab";
    private String tertunda = null;

    @Override
    public void load() {
        try {
            Intent i = getActivity().getIntent();
            if (i != null) {
                tertunda = i.getStringExtra(EXTRA);
                i.removeExtra(EXTRA);
            }
        } catch (Exception ignored) {
        }
        try {
            if (getActivity() instanceof ComponentActivity) {
                ((ComponentActivity) getActivity()).getOnBackPressedDispatcher().addCallback(getActivity(), new OnBackPressedCallback(true) {
                    @Override
                    public void handleOnBackPressed() {
                        tanganiKembali();
                    }
                });
            }
        } catch (Throwable ignored) {
        }
    }

    /** Tanyakan ke halaman: true bila halaman sudah menangani (kembali satu layar atau meminta tekan sekali lagi). */
    private void tanganiKembali() {
        try {
            getBridge().getWebView().evaluateJavascript(
                "(function(){try{return window.navKembali?window.navKembali():'x'}catch(e){return 'x'}})()",
                new ValueCallback<String>() {
                    @Override
                    public void onReceiveValue(String v) {
                        if (v != null && v.contains("ok")) return;
                        tutup();
                    }
                });
        } catch (Exception e) {
            tutup();
        }
    }

    private void tutup() {
        try {
            getActivity().finish();
        } catch (Exception ignored) {
        }
    }

    /** Dipakai halaman untuk memastikan APK ini sudah menangani tombol Kembali sendiri. */
    @PluginMethod
    public void info(PluginCall call) {
        JSObject r = new JSObject();
        r.put("kembali", true);
        call.resolve(r);
    }

    /** Aplikasi sudah berjalan lalu widget ditekan. */
    @Override
    protected void handleOnNewIntent(Intent intent) {
        super.handleOnNewIntent(intent);
        try {
            String t = intent == null ? null : intent.getStringExtra(EXTRA);
            if (t != null) {
                intent.removeExtra(EXTRA);
                tertunda = null;
                JSObject o = new JSObject();
                o.put("tab", t);
                notifyListeners("tab", o);
            }
        } catch (Exception ignored) {
        }
    }

    /** Dipanggil JavaScript saat aplikasi baru dibuka: menu yang diminta widget, atau kosong. */
    @PluginMethod
    public void ambil(PluginCall call) {
        JSObject o = new JSObject();
        o.put("tab", tertunda == null ? "" : tertunda);
        tertunda = null;
        call.resolve(o);
    }
}
