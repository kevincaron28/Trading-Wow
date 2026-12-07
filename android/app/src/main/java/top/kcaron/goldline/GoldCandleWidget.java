package top.kcaron.goldline;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.widget.RemoteViews;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Home-screen widget (7 Dec 2026): the first four items of the active watchlist with their price and change.
 *
 * The rows come ready to show from two places, and the newer one wins:
 * - the app, each time its watchlist or prices change (WidgetPlugin, preferences "goldcandle.widget", key "rows");
 * - the background alert runner, about every 30 minutes while the app is closed (public/runners/alerts.js writes
 *   key "widgetRows" in its own preferences, named after its label).
 * Android asks the widget to redraw every 30 minutes (res/xml/goldcandle_widget_info.xml) and the app asks after it
 * writes new rows. The widget reads nothing from the network itself.
 */
public class GoldCandleWidget extends AppWidgetProvider {
    static final String PREFS = "goldcandle.widget";
    static final String RUNNER_PREFS = "top.kcaron.goldline.alerts";
    private static final int[][] ROWS = {
        {R.id.widget_name_0, R.id.widget_price_0, R.id.widget_change_0},
        {R.id.widget_name_1, R.id.widget_price_1, R.id.widget_change_1},
        {R.id.widget_name_2, R.id.widget_price_2, R.id.widget_change_2},
        {R.id.widget_name_3, R.id.widget_price_3, R.id.widget_change_3},
    };

    @Override
    public void onUpdate(Context context, AppWidgetManager manager, int[] ids) {
        for (int id : ids) manager.updateAppWidget(id, build(context));
    }

    /** Redraw every GoldCandle widget on the home screen (after the app wrote new rows). */
    static void refreshAll(Context context) {
        AppWidgetManager manager = AppWidgetManager.getInstance(context);
        int[] ids = manager.getAppWidgetIds(new ComponentName(context, GoldCandleWidget.class));
        if (ids.length == 0) return;
        RemoteViews views = build(context);
        for (int id : ids) manager.updateAppWidget(id, views);
    }

    /** The newer of the app's rows and the background runner's rows, or null. */
    static JSONObject newestRows(Context context) {
        JSONObject app = read(context.getSharedPreferences(PREFS, Context.MODE_PRIVATE), "rows");
        JSONObject runner = read(context.getSharedPreferences(RUNNER_PREFS, Context.MODE_PRIVATE), "widgetRows");
        if (app == null) return runner;
        if (runner == null) return app;
        return runner.optLong("updated") > app.optLong("updated") ? runner : app;
    }

    private static JSONObject read(SharedPreferences prefs, String key) {
        try {
            String text = prefs.getString(key, null);
            return text == null ? null : new JSONObject(text);
        } catch (Exception e) {
            return null;
        }
    }

    static RemoteViews build(Context context) {
        RemoteViews views = new RemoteViews(context.getPackageName(), R.layout.widget_goldcandle);
        JSONObject data = newestRows(context);
        JSONArray rows = data == null ? null : data.optJSONArray("rows");
        views.setTextViewText(R.id.widget_title, data == null ? context.getString(R.string.widget_empty_title) : data.optString("title", "GoldCandle"));
        views.setTextViewText(R.id.widget_house, data == null ? context.getString(R.string.widget_empty_text) : data.optString("house", ""));
        for (int i = 0; i < ROWS.length; i++) {
            JSONObject row = rows == null ? null : rows.optJSONObject(i);
            views.setTextViewText(ROWS[i][0], row == null ? "" : row.optString("name"));
            views.setTextViewText(ROWS[i][1], row == null ? "" : row.optString("price"));
            views.setTextViewText(ROWS[i][2], row == null ? "" : row.optString("change"));
            int dir = row == null ? 0 : row.optInt("dir");
            views.setTextColor(ROWS[i][2], dir > 0 ? 0xFF22C55E : dir < 0 ? 0xFFEF4444 : 0xFF9AA3B2);
        }
        Intent open = new Intent(context, MainActivity.class);
        open.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent tap = PendingIntent.getActivity(context, 0, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        views.setOnClickPendingIntent(R.id.widget_root, tap);
        return views;
    }
}
