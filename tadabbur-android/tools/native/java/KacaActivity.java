package __APPID__;

import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.SeekBar;
import android.widget.TextView;

/** Dialog kecil pengaturan opacity kaca, dibuka dari ikon pengaturan widget. */
public class KacaActivity extends Activity {
    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        int id = getIntent().getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, AppWidgetManager.INVALID_APPWIDGET_ID);
        setResult(RESULT_OK, new Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id));
        setTitle("Efek kaca widget");

        int p = Math.round(20 * getResources().getDisplayMetrics().density);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(p, p, p, p);

        final TextView label = new TextView(this);
        label.setText("Opacity " + WidgetKaca.op(this) + "%");
        SeekBar bar = new SeekBar(this);
        bar.setMax(4);
        bar.setProgress(WidgetKaca.op(this) / 25);
        bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override
            public void onProgressChanged(SeekBar s, int v, boolean user) {
                label.setText("Opacity " + (v * 25) + "%");
                WidgetKaca.simpan(KacaActivity.this, v * 25);
                AyatWidget.updateAll(KacaActivity.this);
                SholatWidget.updateAll(KacaActivity.this);
                HariIniWidget.updateAll(KacaActivity.this);
                SholatGaris.updateAll(KacaActivity.this);
            }
            @Override
            public void onStartTrackingTouch(SeekBar s) {}
            @Override
            public void onStopTrackingTouch(SeekBar s) {}
        });
        TextView info = new TextView(this);
        info.setText("0% bening, 100% pekat. Berlaku untuk semua widget.");
        Button ok = new Button(this);
        ok.setText("Selesai");
        ok.setOnClickListener(v -> finish());

        box.addView(label);
        box.addView(bar);
        box.addView(info);
        box.addView(ok);
        setContentView(box);
    }
}
