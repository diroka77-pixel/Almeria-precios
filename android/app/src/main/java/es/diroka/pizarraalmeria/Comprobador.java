package es.diroka.pizarraalmeria;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

/** Comprueba cada media hora si hay pizarra nueva o si salta algún aviso de precio. */
public class Comprobador extends JobService {
    static final String RESUMEN = "https://raw.githubusercontent.com/diroka77-pixel/Almeria-precios/main/data/resumen.json";
    static final String API = "https://pizarraalmeria.es/api/precios?naturaleza=cotizacion&orden=desc&limite=400";
    static final int JOB_PERIODICO = 1, JOB_YA = 2;

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("pizarra", MODE_PRIVATE);
    }

    static void programar(Context c) {
        try {
            programarSinRiesgo(c);
        } catch (Exception ignored) {
            // Si Android no deja programar las comprobaciones, la app sigue funcionando igual
        }
    }

    private static void programarSinRiesgo(Context c) {
        JobScheduler js = (JobScheduler) c.getSystemService(JOB_SCHEDULER_SERVICE);
        if (js == null) return;
        boolean hay = false;
        for (JobInfo j : js.getAllPendingJobs()) if (j.getId() == JOB_PERIODICO) hay = true;
        if (!hay) {
            js.schedule(new JobInfo.Builder(JOB_PERIODICO, new ComponentName(c, Comprobador.class))
                    .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                    .setPeriodic(30 * 60 * 1000L)
                    .setPersisted(true)
                    .build());
        }
    }

    static void ahora(Context c) {
        JobScheduler js = (JobScheduler) c.getSystemService(JOB_SCHEDULER_SERVICE);
        if (js == null) return;
        try {
            js.schedule(new JobInfo.Builder(JOB_YA, new ComponentName(c, Comprobador.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setOverrideDeadline(5000)
                .build());
        } catch (Exception ignored) {
        }
    }

    @Override
    public boolean onStartJob(JobParameters params) {
        new Thread(() -> {
            try {
                comprobar(getApplicationContext());
            } catch (Exception ignored) {
            }
            jobFinished(params, false);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters params) {
        return true;
    }

    static String descarga(String url) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url + (url.contains("?") ? "&" : "?") + "t=" + System.currentTimeMillis()).openConnection();
        c.setConnectTimeout(15000);
        c.setReadTimeout(20000);
        c.setRequestProperty("User-Agent", "pizarra-personal-android");
        try (InputStream in = c.getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] b = new byte[8192];
            int n;
            while ((n = in.read(b)) > 0) out.write(b, 0, n);
            return out.toString("UTF-8");
        } finally {
            c.disconnect();
        }
    }

    static void comprobar(Context ctx) throws Exception {
        SharedPreferences p = prefs(ctx);
        SharedPreferences.Editor e = p.edit();

        // 1. ¿Ha salido pizarra nueva? (directo de la API)
        try {
            JSONArray datos = new JSONObject(descarga(API)).getJSONArray("datos");
            String ultima = "";
            java.util.HashSet<String> coops = new java.util.HashSet<>();
            for (int i = 0; i < datos.length(); i++) {
                String f = datos.getJSONObject(i).optString("fecha", "");
                if (f.compareTo(ultima) > 0) ultima = f;
            }
            for (int i = 0; i < datos.length(); i++) {
                JSONObject r = datos.getJSONObject(i);
                if (ultima.equals(r.optString("fecha"))) coops.add(r.optString("fuente_id"));
            }
            String vista = p.getString("ultimaFecha", null);
            if (!ultima.isEmpty() && vista != null && ultima.compareTo(vista) > 0) {
                avisa(ctx, 100, "Ya está la pizarra del " + bonita(ultima),
                        coops.size() + (coops.size() == 1 ? " cooperativa ha publicado" : " cooperativas han publicado") + " precios. Toca para verlos.", null);
            }
            if (!ultima.isEmpty() && (vista == null || ultima.compareTo(vista) > 0)) e.putString("ultimaFecha", ultima);
        } catch (Exception ignored) {
        }

        // 2. Avisos de precio y widget (con el resumen que prepara GitHub)
        JSONObject res = new JSONObject(descarga(RESUMEN));
        String fecha = res.optString("fecha");
        JSONObject prods = res.optJSONObject("productos");
        if (prods == null) return;
        JSONArray avisos = new JSONArray(p.getString("avisos", "[]"));
        for (int i = 0; i < avisos.length(); i++) {
            JSONObject a = avisos.getJSONObject(i);
            String id = a.optString("p");
            JSONObject pr = prods.optJSONObject(id);
            if (pr == null) continue;
            double m = valor(ctx, pr, 0);
            if (Double.isNaN(m)) continue;
            String nombre = a.optString("n", id);
            if (!a.isNull("sube") && m >= a.optDouble("sube") && !p.getBoolean("av|" + id + "|s|" + fecha, false)) {
                avisa(ctx, 200 + i * 2, nombre + " sube a " + eur(m) + " €/kg",
                        "Media de la subasta del " + bonita(fecha) + ". Tu aviso era a partir de " + eur(a.optDouble("sube")) + " €.", id);
                e.putBoolean("av|" + id + "|s|" + fecha, true);
            }
            if (!a.isNull("baja") && m <= a.optDouble("baja") && !p.getBoolean("av|" + id + "|b|" + fecha, false)) {
                avisa(ctx, 201 + i * 2, nombre + " baja a " + eur(m) + " €/kg",
                        "Media de la subasta del " + bonita(fecha) + ". Tu aviso era por debajo de " + eur(a.optDouble("baja")) + " €.", id);
                e.putBoolean("av|" + id + "|b|" + fecha, true);
            }
        }
        e.putString("resumen", res.toString());
        e.apply();
        WidgetFavoritos.refrescar(ctx);
    }

    /** Precio de un producto con las cooperativas elegidas en la app (idx 0 = hoy, 1 = sesión anterior). */
    static double valor(Context ctx, JSONObject pr, int idx) {
        try {
            JSONArray sel = new JSONArray(prefs(ctx).getString("coops", "[]"));
            JSONObject c = pr.optJSONObject("c");
            if (sel.length() > 0 && c != null) {
                double suma = 0;
                int n = 0;
                for (int i = 0; i < sel.length(); i++) {
                    JSONArray v = c.optJSONArray(sel.getString(i));
                    if (v != null && !v.isNull(idx)) {
                        suma += v.getDouble(idx);
                        n++;
                    }
                }
                return n > 0 ? suma / n : Double.NaN;
            }
        } catch (Exception ignored) {
        }
        return pr.optDouble(idx == 0 ? "m" : "a", Double.NaN);
    }

    static String eur(double v) {
        return String.format(new Locale("es", "ES"), "%.2f", v);
    }

    static String bonita(String iso) {
        try {
            Date d = new SimpleDateFormat("yyyy-MM-dd", Locale.US).parse(iso);
            return new SimpleDateFormat("EEEE d 'de' MMMM", new Locale("es", "ES")).format(d);
        } catch (Exception ex) {
            return iso;
        }
    }

    static void avisa(Context ctx, int id, String titulo, String texto, String producto) {
        NotificationManager nm = (NotificationManager) ctx.getSystemService(NOTIFICATION_SERVICE);
        if (nm == null) return;
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new NotificationChannel("avisos", "Avisos de precios", NotificationManager.IMPORTANCE_DEFAULT));
        }
        Intent abrir = new Intent(ctx, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_NEW_TASK);
        if (producto != null) abrir.putExtra("producto", producto);
        PendingIntent pi = PendingIntent.getActivity(ctx, id, abrir, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(ctx, "avisos") : new Notification.Builder(ctx);
        b.setSmallIcon(R.drawable.ic_noti).setContentTitle(titulo).setContentText(texto)
                .setStyle(new Notification.BigTextStyle().bigText(texto))
                .setColor(0xFFE2412B).setAutoCancel(true).setContentIntent(pi);
        try {
            nm.notify(id, b.build());
        } catch (SecurityException ignored) {
        }
    }
}
