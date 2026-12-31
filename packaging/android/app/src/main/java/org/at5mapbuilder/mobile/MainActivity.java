package org.at5mapbuilder.mobile;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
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
    private static final int IMPORT = 41, EXPORT = 42, IMAGERY = 43;
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private WebView web;
    private PyObject runtime;
    private String origin = "", home = "";
    private File pendingZip;
    private boolean busy = false;
    private boolean japanese;

    private String tr(String ja, String en) { return japanese ? ja : en; }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        japanese = Locale.getDefault().getLanguage().equals("ja");
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        // Android 15のedge-to-edgeでも操作がシステムバーに隠れない。
        web = new WebView(this);
        web.setOnApplyWindowInsetsListener((v, insets) -> {
            if (android.os.Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets bars = insets.getInsets(android.view.WindowInsets.Type.systemBars());
                v.setPadding(bars.left,bars.top,bars.right,bars.bottom);
            }
            return insets;
        });
        setContentView(web);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setMixedContentMode(android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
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
                String url = runtime.callAttr("start",getFilesDir().getAbsolutePath()).toString();
                Uri u = Uri.parse(url);
                origin = u.getScheme()+"://"+u.getHost()+":"+u.getPort();
                home = origin+"/";
                runOnUiThread(() -> web.loadUrl(url));
            } catch (Exception e) { runOnUiThread(() -> showError(e)); }
        });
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
        if(request==IMAGERY) {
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
        super.onDestroy();
        executor.shutdown();
        if(web!=null) web.destroy();
    }
}
