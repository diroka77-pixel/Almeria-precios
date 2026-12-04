package es.diroka.pizarraalmeria;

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

/** Widget de la pantalla de inicio con los productos favoritos. */
public class WidgetFavoritos extends AppWidgetProvider {

    @Override
    public void onUpdate(Context ctx, AppWidgetManager mgr, int[] ids) {
        pinta(ctx, mgr, ids);
        Comprobador.ahora(ctx);
    }

    static void refrescar(Context ctx) {
        AppWidgetManager mgr = AppWidgetManager.getInstance(ctx);
        int[] ids = mgr.getAppWidgetIds(new ComponentName(ctx, WidgetFavoritos.class));
        if (ids.length > 0) pinta(ctx, mgr, ids);
    }

    static void pinta(Context ctx, AppWidgetManager mgr, int[] ids) {
        SharedPreferences p = Comprobador.prefs(ctx);
        RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_favoritos);
        v.removeAllViews(R.id.filas);
        String titulo = "Pizarra Almería";
        int puestas = 0;
        try {
            JSONObject res = new JSONObject(p.getString("resumen", "{}"));
            JSONObject prods = res.optJSONObject("productos");
            if (res.has("fecha")) titulo = "Subasta del " + Comprobador.bonita(res.optString("fecha"));
            JSONArray favs = new JSONArray(p.getString("favoritos", "[]"));
            for (int i = 0; i < favs.length() && puestas < 6; i++) {
                String id = favs.getJSONObject(i).optString("p");
                JSONObject pr = prods == null ? null : prods.optJSONObject(id);
                if (pr == null) continue;
                RemoteViews f = new RemoteViews(ctx.getPackageName(), R.layout.widget_fila);
                f.setTextViewText(R.id.nombre, favs.getJSONObject(i).optString("n", pr.optString("n", id)));
                double m = Comprobador.valor(ctx, pr, 0), a = Comprobador.valor(ctx, pr, 1);
                if (Double.isNaN(m)) continue;
                f.setTextViewText(R.id.precio, Comprobador.eur(m) + " €");
                if (!Double.isNaN(a) && a > 0) {
                    double d = (m - a) / a * 100;
                    f.setTextViewText(R.id.cambio, Math.abs(d) < 0.5 ? "=" : (d > 0 ? "▲ " : "▼ ") + String.format(java.util.Locale.US, "%.0f%%", Math.abs(d)));
                    f.setTextColor(R.id.cambio, Math.abs(d) < 0.5 ? 0xFFB9CCC2 : d > 0 ? 0xFF6FDC92 : 0xFFFF8E78);
                } else {
                    f.setTextViewText(R.id.cambio, "");
                }
                v.addView(R.id.filas, f);
                puestas++;
            }
        } catch (Exception ignored) {
        }
        v.setTextViewText(R.id.titulo, titulo);
        v.setTextViewText(R.id.vacio, puestas == 0 ? "Marca productos con la estrella en la app para verlos aquí." : "");
        Intent abrir = new Intent(ctx, MainActivity.class);
        v.setOnClickPendingIntent(R.id.raiz, PendingIntent.getActivity(ctx, 1, abrir, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
        mgr.updateAppWidget(ids, v);
    }
}
