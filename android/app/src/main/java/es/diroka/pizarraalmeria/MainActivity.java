package es.diroka.pizarraalmeria;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.util.Log;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import org.json.JSONObject;

public class MainActivity extends Activity {
    private WebView web;
    private String productoPendiente;

    @Override
    protected void onCreate(Bundle estado) {
        super.onCreate(estado);
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        // La app se carga desde el propio móvil y lee la API de precios directamente
        s.setAllowUniversalAccessFromFileURLs(true);
        s.setAllowFileAccessFromFileURLs(true);
        web.addJavascriptInterface(new Puente(), "Android");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if ("file".equals(u.getScheme())) return false;
                startActivity(new Intent(Intent.ACTION_VIEW, u));
                return true;
            }

            @Override
            public void onPageFinished(WebView v, String url) {
                abrePendiente();
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage m) {
                Log.i("PizarraWeb", m.message() + " [" + m.sourceId() + ":" + m.lineNumber() + "]");
                return true;
            }
        });
        setContentView(web);
        productoPendiente = getIntent().getStringExtra("producto");
        if (estado != null) web.restoreState(estado);
        else web.loadUrl("file:///android_asset/index.html");
        Comprobador.programar(this);
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        productoPendiente = intent.getStringExtra("producto");
        abrePendiente();
    }

    private void abrePendiente() {
        if (productoPendiente == null) return;
        String p = JSONObject.quote(productoPendiente);
        productoPendiente = null;
        web.evaluateJavascript("window.abrir && window.abrir(" + p + ")", null);
    }

    @Override
    protected void onSaveInstanceState(Bundle salida) {
        super.onSaveInstanceState(salida);
        web.saveState(salida);
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("window.atras ? String(window.atras()) : 'false'", valor -> {
            if (!"\"true\"".equals(valor)) finish();
        });
    }

    /** Lo que la página puede pedir a la app. */
    class Puente {
        @JavascriptInterface
        public void guardarFavoritos(String json) {
            Comprobador.prefs(MainActivity.this).edit().putString("favoritos", json).apply();
            WidgetFavoritos.refrescar(MainActivity.this);
        }

        @JavascriptInterface
        public void guardarAvisos(String json) {
            Comprobador.prefs(MainActivity.this).edit().putString("avisos", json).apply();
        }

        @JavascriptInterface
        public void guardarCoops(String json) {
            Comprobador.prefs(MainActivity.this).edit().putString("coops", json).apply();
            WidgetFavoritos.refrescar(MainActivity.this);
        }

        @JavascriptInterface
        public String leerAvisos() {
            return Comprobador.prefs(MainActivity.this).getString("avisos", "[]");
        }

        @JavascriptInterface
        public void pedirPermiso() {
            runOnUiThread(() -> {
                if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                        != PackageManager.PERMISSION_GRANTED) {
                    requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 7);
                }
                Comprobador.programar(MainActivity.this);
            });
        }
    }
}
