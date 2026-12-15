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
 * Second home-screen widget, "Market movers" (15 Dec 2026): the selected house's three biggest 24-hour risers and
 * fallers, picked by the Market tab's rule (src/lib/widget.ts widgetMovers).
 *
 * Like GoldCandleWidget, the rows come ready to show from two places, and the newer one wins:
 * - the app, each time the house or prices change (WidgetPlugin.updateMovers, preferences "goldcandle.widget", key
 *   "movers");
 * - the background runner, about every 30 minutes while the app is closed (public/runners/alerts.js writes key
 *   "widgetMovers" in its own preferences).
 * The widget reads nothing from the network itself.
 */
public class GoldCandleMoversWidget extends AppWidgetProvider {
    private static final int[][] UP = {
        {R.id.movers_up_name_0, R.id.movers_up_change_0},
        {R.id.movers_up_name_1, R.id.movers_up_change_1},
        {R.id.movers_up_name_2, R.id.movers_up_change_2},
    };
    private static final int[][] DOWN = {
        {R.id.movers_down_name_0, R.id.movers_down_change_0},
        {R.id.movers_down_name_1, R.id.movers_down_change_1},
        {R.id.movers_down_name_2, R.id.movers_down_change_2},
    };

    @Override
    public void onUpdate(Context context, AppWidgetManager manager, int[] ids) {
        for (int id : ids) manager.updateAppWidget(id, build(context));
    }

    /** Redraw every movers widget on the home screen (after the app wrote new rows). */
    static void refreshAll(Context context) {
        AppWidgetManager manager = AppWidgetManager.getInstance(context);
        int[] ids = manager.getAppWidgetIds(new ComponentName(context, GoldCandleMoversWidget.class));
        if (ids.length == 0) return;
        RemoteViews views = build(context);
        for (int id : ids) manager.updateAppWidget(id, views);
    }

    /** The newer of the app's movers and the background runner's, or null. */
    static JSONObject newest(Context context) {
        JSONObject app = read(context.getSharedPreferences(GoldCandleWidget.PREFS, Context.MODE_PRIVATE), "movers");
        JSONObject runner = read(context.getSharedPreferences(GoldCandleWidget.RUNNER_PREFS, Context.MODE_PRIVATE), "widgetMovers");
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

    private static void fill(RemoteViews views, int[][] ids, JSONArray rows) {
        for (int i = 0; i < ids.length; i++) {
            JSONObject row = rows == null ? null : rows.optJSONObject(i);
            views.setTextViewText(ids[i][0], row == null ? (i == 0 && rows != null ? "–" : "") : row.optString("name"));
            views.setTextViewText(ids[i][1], row == null ? "" : row.optString("change"));
            int dir = row == null ? 0 : row.optInt("dir");
            views.setTextColor(ids[i][1], dir > 0 ? 0xFF22C55E : dir < 0 ? 0xFFEF4444 : 0xFF9AA3B2);
        }
    }

    static RemoteViews build(Context context) {
        RemoteViews views = new RemoteViews(context.getPackageName(), R.layout.widget_movers);
        JSONObject data = newest(context);
        views.setTextViewText(R.id.movers_title, data == null ? context.getString(R.string.widget_movers_label) : data.optString("title", "GoldCandle"));
        views.setTextViewText(R.id.movers_house, data == null ? context.getString(R.string.widget_empty_text) : data.optString("house", ""));
        fill(views, UP, data == null ? null : data.optJSONArray("up"));
        fill(views, DOWN, data == null ? null : data.optJSONArray("down"));
        Intent open = new Intent(context, MainActivity.class);
        open.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent tap = PendingIntent.getActivity(context, 1, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        views.setOnClickPendingIntent(R.id.movers_root, tap);
        return views;
    }
}
