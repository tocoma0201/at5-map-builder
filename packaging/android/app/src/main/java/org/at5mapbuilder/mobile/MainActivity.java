package org.at5mapbuilder.mobile;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.PackageInfo;
import android.content.pm.Signature;
import android.provider.Settings;
import androidx.core.content.FileProvider;
import androidx.core.app.LocaleManagerCompat;
import androidx.core.os.LocaleListCompat;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.OpenableColumns;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import android.widget.FrameLayout;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.util.ArrayList;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.atomic.AtomicBoolean;

public class MainActivity extends Activity {
    private static final int IMPORT = 41, EXPORT = 42, IMAGERY = 43, GPS_PERMISSION = 44, UPDATE_PERMISSION = 45, UPDATE_INSTALL = 46;
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private WebView web;
    private PyObject runtime;
    private String origin = "", home = "";
    private File pendingZip;
    private File pendingUpdate;
    private AtomicBoolean updateCancelled;
    private boolean updateJapanese;
    private boolean busy = false;
    private boolean japanese;
    private LocationManager gpsManager;
    private final Handler gpsHandler = new Handler(Looper.getMainLooper());
    private LocationListener gpsListener, fusedListener;
    private Runnable gpsTimeout;
    private int gpsRequest = 0;
    private boolean gpsPermissionPending = false;
    private boolean gpsResumed = false;
    private Runnable gpsDeferredResult;

    private String tr(String ja, String en) { return japanese ? ja : en; }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        // アプリのリソース構成は対応言語やアプリ個別の言語設定によって変わる。
        // 初回の言語・国はAndroid本体の設定から取得し、アプリ内での明示選択はPython側で保持する。
        LocaleListCompat systemLocales = LocaleManagerCompat.getSystemLocales(this);
        final Locale deviceLocale = systemLocales.isEmpty() ? Locale.getDefault() : systemLocales.get(0);
        android.util.Log.i("AT5Locale", "System locale: " + deviceLocale.toLanguageTag()
                + "; app resources: " + getResources().getConfiguration().getLocales().toLanguageTags());
        japanese = deviceLocale.getLanguage().equals("ja");
        // 検証APKだけに、端末から取得した言語情報を記録する。位置情報などは含めない。
        final boolean testPackage = getPackageName().endsWith(".test");
        final String localeDiagnostic = testPackage ? localeDiagnostic(systemLocales, deviceLocale) : "";
        gpsManager = (LocationManager)getSystemService(LOCATION_SERVICE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        // WebView自身のpaddingではなく、親のレイアウトで実際の表示領域を確保する。
        // Android 15以降のedge-to-edgeでも時刻・ナビゲーション・切り欠きと重ならない。
        final int barColor = 0xff173c58;
        getWindow().setStatusBarColor(barColor);
        getWindow().setNavigationBarColor(barColor);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(barColor);
        web = new WebView(this);
        root.addView(web, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        if (android.os.Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener((v, insets) -> {
                android.graphics.Insets safe = insets.getInsets(
                        android.view.WindowInsets.Type.systemBars()
                        | android.view.WindowInsets.Type.displayCutout()
                        | android.view.WindowInsets.Type.ime());
                FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams)web.getLayoutParams();
                if (lp.leftMargin != safe.left || lp.topMargin != safe.top
                        || lp.rightMargin != safe.right || lp.bottomMargin != safe.bottom) {
                    lp.setMargins(safe.left, safe.top, safe.right, safe.bottom);
                    web.setLayoutParams(lp);
                }
                // WebViewへ二重に余白を適用しない。
                return android.view.WindowInsets.CONSUMED;
            });
            if (getWindow().getInsetsController() != null)
                getWindow().getInsetsController().setSystemBarsAppearance(0,
                        android.view.WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                        | android.view.WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS);
        }
        // API 24～29は従来通りAndroidがシステムバーの外に画面を配置する。
        setContentView(root);
        root.requestApplyInsets();
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setMixedContentMode(android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override public void onPageStarted(WebView view,String url,android.graphics.Bitmap favicon) {
                // 画面を開き直した場合、古いページからの測位要求を引き継がない。
                if(gpsRequest!=0)stopGps();
                gpsDeferredResult=null;
                super.onPageStarted(view,url,favicon);
            }
            @Override public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view,url);
                if (home.equals(url) && home.equals(view.getUrl())) {
                    view.evaluateJavascript("if(typeof androidGpsAvailable==='function')androidGpsAvailable("+hasGps()+")",null);
                    if (testPackage) {
                        FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams)view.getLayoutParams();
                        android.graphics.Rect frame = new android.graphics.Rect();
                        getWindow().getDecorView().getWindowVisibleDisplayFrame(frame);
                        String layout = "WebView margins L/T/R/B: " + lp.leftMargin + "/" + lp.topMargin
                                + "/" + lp.rightMargin + "/" + lp.bottomMargin
                                + "\nVisible frame: " + frame.toShortString();
                        view.evaluateJavascript("if(typeof androidLocaleLayout==='function')androidLocaleLayout("
                                + JSONObject.quote(layout) + ")", null);
                    }
                }
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                if (!request.isForMainFrame()) return true;
                Uri uri = request.getUrl();
                if ("http".equals(uri.getScheme()) && "127.0.0.1".equals(uri.getHost())
                        && origin.equals("http://127.0.0.1:"+uri.getPort())) return false;
                if ("at5app".equals(uri.getScheme())) {
                    if ("import".equals(uri.getHost())) selectAT5();
                    else if ("export".equals(uri.getHost())) chooseExport();
                    else if ("imagery".equals(uri.getHost())) selectImagery();
                    else if ("clear-imagery".equals(uri.getHost())) clearImagery();
                    else if (home.equals(view.getUrl()) && "gps".equals(uri.getHost())) {
                        int id = gpsId(uri);
                        if(id>0) requestGps(id);
                    } else if (home.equals(view.getUrl()) && "update".equals(uri.getHost())) {
                        requestUpdate(uri.getQueryParameter("version"), "ja".equals(uri.getQueryParameter("lang")));
                    } else if (home.equals(view.getUrl()) && "cancel-gps".equals(uri.getHost())) {
                        int id = gpsId(uri);
                        if(id>0 && gpsRequest==id) stopGps();
                    }
                    return true;
                }
                // 外部の出典リンクはアプリ内で実行しない。
                if ("https".equals(uri.getScheme())) {
                    try { startActivity(new Intent(Intent.ACTION_VIEW,uri)); }
                    catch (Exception e) { showError(e); }
                }
                return true;
            }
        });
        web.loadData("<p>AT5 Map Builder…</p>", "text/html", "UTF-8");
        executor.execute(() -> {
            try {
                if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
                runtime = Python.getInstance().getModule("at5_bundle.android_runtime");
                String url = runtime.callAttr("start",getFilesDir().getAbsolutePath(),
                        deviceLocale.getLanguage(),deviceLocale.getCountry(),!testPackage,localeDiagnostic).toString();
                Uri u = Uri.parse(url);
                origin = u.getScheme()+"://"+u.getHost()+":"+u.getPort();
                home = origin+"/";
                runOnUiThread(() -> web.loadUrl(url));
            } catch (Exception e) { runOnUiThread(() -> showError(e)); }
        });
    }

    private String localeDiagnostic(LocaleListCompat systemLocales, Locale selected) {
        String setting;
        try { setting = Settings.System.getString(getContentResolver(), "system_locales"); }
        catch (RuntimeException e) { setting = "(unavailable)"; }
        return "Locale diagnostic D1 (2027-01-02)"
                + "\nAndroid API: " + android.os.Build.VERSION.SDK_INT
                + "\nSystem: " + systemLocales.toLanguageTags()
                + "\nSystem resources: " + android.content.res.Resources.getSystem().getConfiguration().getLocales().toLanguageTags()
                + "\nApp resources: " + getResources().getConfiguration().getLocales().toLanguageTags()
                + "\nApp language override: " + LocaleManagerCompat.getApplicationLocales(this).toLanguageTags()
                + "\nLocale default: " + Locale.getDefault().toLanguageTag()
                + "\nLocaleList default: " + android.os.LocaleList.getDefault().toLanguageTags()
                + "\nSystem setting: " + (setting == null ? "(none)" : setting)
                + "\nPassed to Python: " + selected.toLanguageTag();
    }

    // GPS搭載端末だけで明示的な操作時に測位。Android標準の統合測位も併用し、古い位置は使わない。
    private boolean hasGps() {
        return gpsManager!=null && getPackageManager().hasSystemFeature(PackageManager.FEATURE_LOCATION_GPS)
            && gpsManager.getAllProviders().contains(LocationManager.GPS_PROVIDER);
    }

    private int gpsId(Uri uri) {
        try { return Integer.parseInt(uri.getQueryParameter("id")); }
        catch (NumberFormatException e) { return 0; }
    }

    private boolean hasPreciseLocationPermission() {
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED;
    }

    private void requestGps(int id) {
        if(gpsRequest!=0 || busy) {
            sendGpsResult(id,"gpsBusy",null);
            return;
        }
        gpsDeferredResult=null;
        gpsRequest=id;
        // 権限ダイアログからの応答が返らなくても、必ず45秒以内に要求を終了する。
        gpsTimeout=()->{if(gpsRequest==id)finishGps("gpsTimeout",null);};
        gpsHandler.postDelayed(gpsTimeout,45_000);
        try {
            if(!hasGps()) { finishGps("gpsUnavailable",null); return; }
            if(!gpsManager.isProviderEnabled(LocationManager.GPS_PROVIDER)) {
                finishGps("gpsDisabled",null); return;
            }
            if(!hasPreciseLocationPermission()) {
                gpsPermissionPending=true;
                requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION,
                    Manifest.permission.ACCESS_COARSE_LOCATION},GPS_PERMISSION);
            } else resumeGpsIfReady();
        } catch(SecurityException e) { finishGps("gpsPermission",null); }
        catch(RuntimeException e) { finishGps("gpsFailed",null); }
    }

    @Override public void onRequestPermissionsResult(int requestCode,String[] permissions,int[] grantResults) {
        super.onRequestPermissionsResult(requestCode,permissions,grantResults);
        if(requestCode!=GPS_PERMISSION || !gpsPermissionPending)return;
        gpsPermissionPending=false;
        if(gpsRequest==0)return;
        if(!hasPreciseLocationPermission())finishGps("gpsPermission",null);
        else resumeGpsIfReady();
    }

    // 権限の応答とActivityの再開は端末によって前後する。両方を満たした時だけ測位を開始する。
    private void resumeGpsIfReady() {
        if(gpsRequest==0 || !gpsResumed || gpsListener!=null)return;
        if(gpsPermissionPending) {
            // 許可済みなら、権限コールバックが遅くても再開時に測位を開始できる。
            if(!hasPreciseLocationPermission())return;
            gpsPermissionPending=false;
        }
        if(!hasPreciseLocationPermission()) { finishGps("gpsPermission",null); return; }
        startGps();
    }

    // 取得時刻と精度を検査し、統合測位では精度50m以内の結果だけを採用する。
    // 直前の測位結果も5秒以内なら現在地として利用できる（走行中でも古い位置を残さない）。
    private boolean usableFix(Location fix,boolean fused) {
        if(fix==null)return false;
        long age=SystemClock.elapsedRealtimeNanos()-fix.getElapsedRealtimeNanos();
        return age>=0 && age<=5_000_000_000L && fix.hasAccuracy()
            && Float.isFinite(fix.getAccuracy()) && fix.getAccuracy()>0
            && (!fused || fix.getAccuracy()<=50f)
            && Double.isFinite(fix.getLatitude()) && Double.isFinite(fix.getLongitude());
    }

    private LocationListener locationListener(final int id,final boolean fused) {
        return new LocationListener() {
            @Override public void onLocationChanged(Location fix) {
                if(gpsRequest==id && gpsResumed && usableFix(fix,fused))finishGps("",fix);
            }
            @Override public void onProviderDisabled(String provider) {
                if(!fused && gpsRequest==id && fusedListener==null)finishGps("gpsDisabled",null);
            }
            @Override public void onProviderEnabled(String provider) {}
            @Override public void onStatusChanged(String provider,int status,Bundle extras) {}
        };
    }

    private void startGps() {
        final int id=gpsRequest;
        if(id==0)return;
        try {
            if(!gpsManager.isProviderEnabled(LocationManager.GPS_PROVIDER)) {
                finishGps("gpsDisabled",null); return;
            }
            gpsListener=locationListener(id,false);
            gpsManager.requestLocationUpdates(LocationManager.GPS_PROVIDER,0L,0f,gpsListener,Looper.getMainLooper());

            // 衛星単独の測位が遅い場合も、Android標準の統合位置情報が得られれば利用する。
            // API 31以降はFUSED_PROVIDER。古いOSではNETWORK_PROVIDERを補助として用いる。
            final String provider=android.os.Build.VERSION.SDK_INT>=31
                    ? LocationManager.FUSED_PROVIDER : LocationManager.NETWORK_PROVIDER;
            try {
                if(gpsManager.getAllProviders().contains(provider) && gpsManager.isProviderEnabled(provider)) {
                    fusedListener=locationListener(id,true);
                    gpsManager.requestLocationUpdates(provider,0L,0f,fusedListener,Looper.getMainLooper());
                    Location recent=gpsManager.getLastKnownLocation(provider);
                    if(gpsRequest==id && usableFix(recent,true)) {
                        finishGps("",recent);
                        return;
                    }
                }
            } catch(RuntimeException e) {
                // 統合測位が利用できない機種でも衛星測位は続ける。
                if(fusedListener!=null) {
                    try { gpsManager.removeUpdates(fusedListener); } catch(RuntimeException ignored) {}
                    fusedListener=null;
                }
            }
            Location recent=gpsManager.getLastKnownLocation(LocationManager.GPS_PROVIDER);
            if(gpsRequest==id && usableFix(recent,true))finishGps("",recent);
        } catch(SecurityException e) { finishGps("gpsPermission",null); }
        catch(RuntimeException e) { finishGps("gpsFailed",null); }
    }

    private void stopGps() {
        gpsRequest=0;
        gpsPermissionPending=false;
        if(gpsTimeout!=null)gpsHandler.removeCallbacks(gpsTimeout);
        gpsTimeout=null;
        if(gpsListener!=null) {
            try { gpsManager.removeUpdates(gpsListener); } catch(RuntimeException ignored) {}
            gpsListener=null;
        }
        if(fusedListener!=null) {
            try { gpsManager.removeUpdates(fusedListener); } catch(RuntimeException ignored) {}
            fusedListener=null;
        }
    }

    private void finishGps(String error,Location fix) {
        int id=gpsRequest;
        stopGps();
        if(id!=0)sendGpsResult(id,error,fix);
    }

    private void sendGpsResult(int id,String error,Location fix) {
        String result=fix==null?"null":"["+fix.getLatitude()+","+fix.getLongitude()+","+fix.getAccuracy()+"]";
        Runnable deliver=()->{
            if(web!=null && home.equals(web.getUrl()))
                web.evaluateJavascript("if(typeof androidGpsResult==='function')androidGpsResult("+id+","+JSONObject.quote(error)+","+result+")",null);
        };
        // 権限ダイアログやバックグラウンド移行でWebViewが一時停止中なら再開後に通知する。
        if(gpsResumed)deliver.run();
        else gpsDeferredResult=deliver;
    }

    @Override protected void onResume() {
        super.onResume();
        gpsResumed=true;
        Runnable result=gpsDeferredResult;
        gpsDeferredResult=null;
        if(result!=null)result.run();
        resumeGpsIfReady();
    }

    @Override protected void onPause() {
        gpsResumed=false;
        super.onPause();
    }

    @Override protected void onStop() {
        // 権限ダイアログによる一時停止は許容するが、実際の測位はアプリを離れたら止める。
        if(gpsRequest!=0 && gpsListener!=null)finishGps("gpsInterrupted",null);
        super.onStop();
    }

    // 更新APKは公開ReleaseのSHA256に加え、インストール済みアプリのID・署名・版番号を照合。
    private String updateTr(String ja, String en) { return updateJapanese ? ja : en; }

    private void requestUpdate(String version, boolean ja) {
        if (getPackageName().endsWith(".test") || runtime==null || busy || gpsRequest!=0
                || version==null || !version.matches("[0-9]{1,9}\\.[0-9]{1,9}\\.[0-9]{1,9}")) return;
        updateJapanese=ja;
        busy=true;
        AlertDialog confirmation=new AlertDialog.Builder(this)
            .setTitle(updateTr("アプリの更新","App update"))
            .setMessage(updateTr("v"+version+" に更新しますか？\nAPKをダウンロードし、Androidのインストール画面を開きます。",
                                "Update to v"+version+"? The APK will be downloaded and Android will ask you to install it."))
            .setNegativeButton(updateTr("キャンセル","Cancel"),(dialog,which)->busy=false)
            .setPositiveButton("OK",(dialog,which)->downloadUpdate(version))
            .create();
        confirmation.setOnCancelListener(dialog->busy=false);
        confirmation.show();
    }

    private void downloadUpdate(String version) {
        AtomicBoolean cancelled=new AtomicBoolean(false);
        updateCancelled=cancelled;
        AlertDialog progress=new AlertDialog.Builder(this)
            .setTitle(updateTr("新版をダウンロード中","Downloading update"))
            .setMessage(updateTr("ダウンロードと検証が完了するまでお待ちください。","Please wait for the download and verification."))
            .setNegativeButton(updateTr("キャンセル","Cancel"),null).setCancelable(false).create();
        progress.show();
        progress.getButton(AlertDialog.BUTTON_NEGATIVE).setOnClickListener(v->{
            cancelled.set(true);
            progress.getButton(AlertDialog.BUTTON_NEGATIVE).setEnabled(false);
            progress.setMessage(updateTr("キャンセル中…","Cancelling…"));
        });
        executor.execute(()->{
            File apk=null;
            try {
                apk=new File(runtime.callAttr("download_update",version,cancelled).toString());
                verifyUpdate(apk,version);
                final File verified=apk;
                runOnUiThread(()->{
                    progress.dismiss();
                    updateCancelled=null;
                    pendingUpdate=verified;
                    if(cancelled.get() || isFinishing() || isDestroyed()) { clearUpdate(); return; }
                    try {
                        if(android.os.Build.VERSION.SDK_INT>=26 && !getPackageManager().canRequestPackageInstalls()) {
                            startActivityForResult(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                                Uri.parse("package:"+getPackageName())),UPDATE_PERMISSION);
                        } else openUpdateInstaller();
                    } catch(Exception e) { updateError(e); clearUpdate(); }
                });
            } catch(Exception e) {
                if(apk!=null)removeUpdateFile(apk);
                try { runtime.callAttr("finish_update"); } catch(Exception ignored) {}
                runOnUiThread(()->{
                    progress.dismiss();updateCancelled=null;busy=false;
                    if(!cancelled.get()&&!isDestroyed())updateError(e);
                });
            }
        });
    }

    @SuppressWarnings("deprecation")
    private void verifyUpdate(File apk,String version) throws Exception {
        PackageManager pm=getPackageManager();
        int flags=android.os.Build.VERSION.SDK_INT>=28 ? PackageManager.GET_SIGNING_CERTIFICATES : PackageManager.GET_SIGNATURES;
        PackageInfo installed=pm.getPackageInfo(getPackageName(),flags);
        PackageInfo candidate=pm.getPackageArchiveInfo(apk.getAbsolutePath(),flags);
        if(candidate==null || !getPackageName().equals(candidate.packageName) || !version.equals(candidate.versionName))
            throw new IOException("Package name or version mismatch");
        long current=android.os.Build.VERSION.SDK_INT>=28?installed.getLongVersionCode():installed.versionCode;
        long next=android.os.Build.VERSION.SDK_INT>=28?candidate.getLongVersionCode():candidate.versionCode;
        Signature[] oldCerts=android.os.Build.VERSION.SDK_INT>=28?installed.signingInfo.getApkContentsSigners():installed.signatures;
        Signature[] newCerts=android.os.Build.VERSION.SDK_INT>=28?candidate.signingInfo.getApkContentsSigners():candidate.signatures;
        if(next<=current || oldCerts==null || newCerts==null || oldCerts.length==0
            || !new java.util.HashSet<>(java.util.Arrays.asList(oldCerts)).equals(new java.util.HashSet<>(java.util.Arrays.asList(newCerts))))
            throw new IOException("APK version or signing certificate mismatch");
    }

    private void openUpdateInstaller() {
        if(pendingUpdate==null) { clearUpdate(); return; }
        Uri apk=FileProvider.getUriForFile(this,getPackageName()+".updates",pendingUpdate);
        Intent install=new Intent(Intent.ACTION_INSTALL_PACKAGE,apk)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            .putExtra(Intent.EXTRA_RETURN_RESULT,true);
        startActivityForResult(install,UPDATE_INSTALL);
    }

    private void updateError(Exception e) {
        new AlertDialog.Builder(this).setTitle(updateTr("更新できませんでした","Update failed"))
            .setMessage(updateTr("現在のアプリと地図は変更していません。\n","The installed app and maps have not been changed.\n")+e.toString())
            .setPositiveButton("OK",null).show();
    }

    private static void removeUpdateFile(File apk) {
        apk.delete();
        apk.getParentFile().delete();
    }

    private void clearUpdate() {
        if(pendingUpdate!=null) { removeUpdateFile(pendingUpdate); pendingUpdate=null; }
        if(runtime!=null)try {runtime.callAttr("finish_update");}catch(Exception ignored){}
        busy=false;
    }

    private void showError(Exception e) {
        new AlertDialog.Builder(this).setTitle(tr("処理に失敗しました","Operation failed"))
            .setMessage(e.toString()).setPositiveButton("OK",null).show();
    }

    private void selectAT5() {
        if (busy || runtime==null) return;
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true);
        startActivityForResult(intent,IMPORT);
    }

    private void selectImagery() {
        if (busy || runtime==null) return;
        Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        startActivityForResult(intent,IMAGERY);
    }

    private void clearImagery() {
        if(busy || runtime==null)return;
        busy=true;
        executor.execute(()->{
            try {
                runtime.callAttr("clear_imagery");
                runOnUiThread(()->web.evaluateJavascript("androidImageryChanged('')",null));
            } catch(Exception e){runOnUiThread(()->showError(e));}
            finally {runOnUiThread(()->busy=false);}
        });
    }

    private void importImagery(Uri tree) {
        if(busy || runtime==null)return;
        busy=true;
        AtomicBoolean cancelled=new AtomicBoolean();
        AlertDialog progress=new AlertDialog.Builder(this)
            .setTitle(tr("航空写真を取り込み中","Importing aerial imagery"))
            .setMessage(tr("元のファイルは変更しません。空き容量を確認しながらコピーします。","Original files remain unchanged. Copying with storage checks."))
            .setNegativeButton(tr("キャンセル","Cancel"),null)
            .setCancelable(false).create();
        progress.show();
        progress.getButton(AlertDialog.BUTTON_NEGATIVE).setOnClickListener(v->{
            cancelled.set(true);
            progress.getButton(AlertDialog.BUTTON_NEGATIVE).setEnabled(false);
            progress.setMessage(tr("キャンセルしています…","Cancelling…"));
        });
        executor.execute(()->{
            boolean pending=false;
            try {
                File folder=new File(runtime.callAttr("begin_imagery_import").toString());
                pending=true;
                ImageryCopy count=new ImageryCopy(tree,cancelled,progress);
                count.copyTree(DocumentsContract.getTreeDocumentId(tree),folder,0);
                if(cancelled.get())throw new InterruptedIOException("Cancelled");
                if(count.images==0)throw new IOException(tr("GeoTIFFがありません","No GeoTIFF found"));
                runOnUiThread(()->{
                    progress.getButton(AlertDialog.BUTTON_NEGATIVE).setEnabled(false);
                    progress.setMessage(tr("座標と画像を検査しています…","Checking imagery and coordinates…"));
                });
                String path=runtime.callAttr("finish_imagery_import").toString();
                pending=false;
                runOnUiThread(()->web.evaluateJavascript("androidImageryChanged("+JSONObject.quote(path)+")",null));
            } catch(Exception e) {
                if(pending)try {runtime.callAttr("cancel_imagery_import");}catch(Exception cleanup){e.addSuppressed(cleanup);}
                if(!cancelled.get())runOnUiThread(()->showError(e));
            } finally {runOnUiThread(()->{progress.dismiss();busy=false;});}
        });
    }

    // SAFのディレクトリを読み取り専用で走査。GeoTIFFとGDALのマスク/オーバービューだけをコピーする。
    private class ImageryCopy {
        final Uri tree;
        final AtomicBoolean cancelled;
        final AlertDialog progress;
        int entries=0, images=0, files=0;
        long bytes=0;
        ImageryCopy(Uri tree,AtomicBoolean cancelled,AlertDialog progress){
            this.tree=tree;this.cancelled=cancelled;this.progress=progress;
        }
        void checkCancelled() throws IOException {
            if(cancelled.get())throw new InterruptedIOException("Cancelled");
        }
        void copyTree(String id,File dest,int depth) throws IOException {
            if(depth>32)throw new IOException("Folder nesting exceeds 32");
            Uri children=DocumentsContract.buildChildDocumentsUriUsingTree(tree,id);
            String[] columns={Document.COLUMN_DOCUMENT_ID,Document.COLUMN_DISPLAY_NAME,Document.COLUMN_MIME_TYPE,Document.COLUMN_SIZE};
            try(Cursor c=getContentResolver().query(children,columns,null,null,null)){
                if(c==null)throw new IOException("Unable to read imagery folder");
                while(c.moveToNext()){
                    checkCancelled();
                    if(++entries>50000)throw new IOException("Too many folder entries");
                    String child=c.getString(0),name=c.getString(1),mime=c.getString(2);
                    if(name==null || name.isEmpty() || name.equals(".") || name.equals("..") ||
                        name.contains("/") || name.contains("\\") || name.length()>240)
                        throw new IOException("Unsupported file name");
                    File target=new File(dest,name);
                    if(Document.MIME_TYPE_DIR.equals(mime)){
                        if(!target.mkdir())throw new IOException("Duplicate folder: "+name);
                        copyTree(child,target,depth+1);continue;
                    }
                    String lower=name.toLowerCase(Locale.ROOT);
                    if(lower.endsWith(".sid"))throw new IOException("MrSID is not supported. Select a GeoTIFF-only folder.");
                    boolean tif=lower.endsWith(".tif") || lower.endsWith(".tiff");
                    if(!tif && !lower.matches(".*\\.tiff?\\.(msk|ovr|msk\\.ovr)$"))continue;
                    if(tif && ++images>10000)throw new IOException("GeoTIFF file limit: 10000");
                    long size=c.isNull(3)?0:c.getLong(3);
                    if(size>0 && size>dest.getUsableSpace()-134217728L)throw new IOException(tr("空き容量が不足しています","Not enough available storage"));
                    if(!target.createNewFile())throw new IOException("Duplicate file: "+name);
                    Uri uri=DocumentsContract.buildDocumentUriUsingTree(tree,child);
                    try(InputStream in=getContentResolver().openInputStream(uri);OutputStream out=new FileOutputStream(target)){
                        if(in==null)throw new IOException("Cannot read: "+name);
                        byte[] buffer=new byte[262144];int n;
                        while((n=in.read(buffer))!=-1){
                            checkCancelled();
                            if(dest.getUsableSpace()<134217728L+n)throw new IOException(tr("空き容量が不足しています","Not enough available storage"));
                            out.write(buffer,0,n);bytes+=n;
                        }
                    }
                    files++;
                    final String message=tr("画像 "+images+" 枚、","Images "+images+", ")+(bytes/1048576L)+" MiB";
                    runOnUiThread(()->{if(!cancelled.get())progress.setMessage(message);});
                }
            }
        }
    }

    private void chooseExport() {
        if (busy || runtime==null) return;
        busy = true;
        executor.execute(() -> {
            try {
                JSONArray values = new JSONArray(runtime.callAttr("list_charts").toString());
                String[] names = new String[values.length()];
                for(int i=0;i<names.length;i++) names[i]=values.getString(i);
                runOnUiThread(() -> {
                    busy=false;
                    if (names.length==0) {
                        Toast.makeText(this,tr("作成済みの地図がありません","No completed charts"),Toast.LENGTH_LONG).show();
                        return;
                    }
                    new AlertDialog.Builder(this).setTitle(tr("書き出す地図","Export chart"))
                        .setItems(names,(dialog,which)->prepareExport(names[which]))
                        .setNegativeButton(tr("キャンセル","Cancel"),null).show();
                });
            } catch(Exception e) { runOnUiThread(()->{busy=false;showError(e);}); }
        });
    }

    private void prepareExport(String name) {
        busy=true;
        executor.execute(()->{
            try {
                File archive = new File(runtime.callAttr("prepare_export",name).toString());
                runOnUiThread(()->{
                    pendingZip=archive;
                    Intent intent=new Intent(Intent.ACTION_CREATE_DOCUMENT);
                    intent.addCategory(Intent.CATEGORY_OPENABLE);
                    intent.setType("application/zip");
                    intent.putExtra(Intent.EXTRA_TITLE,name+".zip");
                    startActivityForResult(intent,EXPORT);
                });
            } catch(Exception e) { runOnUiThread(()->{busy=false;showError(e);}); }
        });
    }

    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);
        if(request==UPDATE_PERMISSION) {
            try {
                if(android.os.Build.VERSION.SDK_INT>=26 && getPackageManager().canRequestPackageInstalls())
                    openUpdateInstaller();
                else clearUpdate();
            } catch(Exception e) {updateError(e);clearUpdate();}
        } else if(request==UPDATE_INSTALL) {
            clearUpdate();
        } else if(request==IMAGERY) {
            if(result==RESULT_OK && data!=null && data.getData()!=null)importImagery(data.getData());
        } else if(request==EXPORT) {
            File archive=pendingZip; pendingZip=null;
            if(archive==null) {busy=false;return;}
            if(result!=RESULT_OK || data==null || data.getData()==null) {
                archive.delete();busy=false;return;
            }
            Uri destination=data.getData();
            executor.execute(()->{
                try (InputStream in=new FileInputStream(archive);
                     OutputStream out=getContentResolver().openOutputStream(destination,"wt")) {
                    if(out==null)throw new IOException("Cannot open destination");
                    copy(in,out);
                    runOnUiThread(()->Toast.makeText(this,tr("ZIPを保存しました","ZIP saved"),Toast.LENGTH_LONG).show());
                } catch(Exception e) {runOnUiThread(()->showError(e));}
                finally {archive.delete();runOnUiThread(()->busy=false);}
            });
        } else if(request==IMPORT && result==RESULT_OK && data!=null) {
            ArrayList<Uri> uris=new ArrayList<>();
            if(data.getClipData()!=null) for(int i=0;i<data.getClipData().getItemCount();i++) uris.add(data.getClipData().getItemAt(i).getUri());
            else if(data.getData()!=null) uris.add(data.getData());
            if(uris.isEmpty())return;
            busy=true;
            executor.execute(()->{
                File dir=new File(getCacheDir(),"at5-import-"+UUID.randomUUID());
                ArrayList<File> inputs=new ArrayList<>();
                try {
                    if(!dir.mkdir())throw new IOException("Cannot create import directory");
                    JSONArray paths=new JSONArray();
                    for(Uri uri:uris) {
                        String name=displayName(uri);
                        if(!name.toLowerCase(Locale.ROOT).endsWith(".at5") || name.contains("/") || name.contains("\\") || name.length()>200)
                            throw new IOException("Select .at5 files only");
                        File file=new File(dir,name);
                        if(!file.createNewFile())throw new IOException("Duplicate file name");
                        inputs.add(file);
                        try(InputStream in=getContentResolver().openInputStream(uri);OutputStream out=new FileOutputStream(file)) {
                            if(in==null)throw new IOException("Cannot open AT5");
                            copy(in,out);
                        }
                        paths.put(file.getAbsolutePath());
                    }
                    String url=runtime.callAttr("import_viewer",paths.toString()).toString();
                    runOnUiThread(()->web.loadUrl(url));
                }catch(Exception e){runOnUiThread(()->showError(e));}
                finally{for(File f:inputs)f.delete();dir.delete();runOnUiThread(()->busy=false);}
            });
        }
    }

    private String displayName(Uri uri) throws IOException {
        try(Cursor c=getContentResolver().query(uri,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)) {
            if(c!=null && c.moveToFirst())return c.getString(0);
        }
        throw new IOException("Unknown file name");
    }
    private static void copy(InputStream in,OutputStream out) throws IOException {
        byte[] buffer=new byte[65536];
        int n;while((n=in.read(buffer))!=-1)out.write(buffer,0,n);
    }

    @Override public void onBackPressed() {
        if(web!=null && web.getUrl()!=null && web.getUrl().startsWith(origin+"/viewer/")) {
            web.loadUrl(home); return;
        }
        new AlertDialog.Builder(this).setMessage(tr("変換中の場合は完了するまでアプリを閉じないでください。終了しますか？","Keep the app open while building. Exit?"))
            .setNegativeButton(tr("戻る","Cancel"),null)
            .setPositiveButton(tr("終了","Exit"),(d,w)->finish()).show();
    }

    @Override protected void onDestroy() {
        if(updateCancelled!=null)updateCancelled.set(true);
        stopGps();
        gpsDeferredResult=null;
        super.onDestroy();
        executor.shutdown();
        if(web!=null) web.destroy();
    }
}
