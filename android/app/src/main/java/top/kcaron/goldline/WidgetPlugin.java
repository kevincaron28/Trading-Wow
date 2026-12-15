package top.kcaron.goldline;

import android.content.Context;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/** The app hands the home-screen widgets their rows (src/app/widget.ts): saved, then every widget is redrawn. */
@CapacitorPlugin(name = "GoldCandleWidget")
public class WidgetPlugin extends Plugin {
    @PluginMethod
    public void update(PluginCall call) {
        String rows = call.getString("rows");
        if (rows == null) {
            call.reject("rows missing");
            return;
        }
        getContext().getSharedPreferences(GoldCandleWidget.PREFS, Context.MODE_PRIVATE).edit().putString("rows", rows).apply();
        GoldCandleWidget.refreshAll(getContext());
        call.resolve();
    }

    /** The "Market movers" widget's rows (src/app/widget.ts updateMoversWidget). */
    @PluginMethod
    public void updateMovers(PluginCall call) {
        String movers = call.getString("movers");
        if (movers == null) {
            call.reject("movers missing");
            return;
        }
        getContext().getSharedPreferences(GoldCandleWidget.PREFS, Context.MODE_PRIVATE).edit().putString("movers", movers).apply();
        GoldCandleMoversWidget.refreshAll(getContext());
        call.resolve();
    }
}
