package pl.dom.jarvis;

import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.Build;
import android.view.*;
import android.widget.*;
import java.net.*;
import java.io.*;
import org.json.JSONObject;

final class PhoneUI {
 static void show(Activity a,View child){
  FrameLayout root=new FrameLayout(a);
  root.setBackgroundColor(0xff101819);
  root.addView(child,new FrameLayout.LayoutParams(-1,-1));
  if(Build.VERSION.SDK_INT>=30){
   a.getWindow().setDecorFitsSystemWindows(false);
   root.setOnApplyWindowInsetsListener((v,in)->{
    android.graphics.Insets edges=in.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime()|WindowInsets.Type.mandatorySystemGestures());
    v.setPadding(edges.left,edges.top,edges.right,edges.bottom);
    return WindowInsets.CONSUMED;
   });
  }else root.setFitsSystemWindows(true);
  a.setContentView(root);
  root.requestApplyInsets();
 }
 private static final String PKG="pl.dom.jarvis.autotest";
 private static final String STORE="https://play.google.com/store/apps/details?id="+PKG;
 private static final String TEST="https://play.google.com/apps/internaltest/4701145842521150472";
 private static void open(Activity a,String url){
  try{a.startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url)));}
  catch(ActivityNotFoundException e){Toast.makeText(a,"Brak aplikacji do otwarcia linku.",Toast.LENGTH_LONG).show();}
 }
 static void check(Activity a){
  boolean play=PKG.equals(a.getPackageName());
  AlertDialog dialog=new AlertDialog.Builder(a).setTitle("Aktualizacje JARVIS")
   .setMessage("Sprawdzam wersję w repozytorium…")
   .setNegativeButton("Zamknij",null)
   .setPositiveButton(play?"Google Play":"Dołącz do testów",(d,i)->open(a,play?STORE:TEST)).show();
  new Thread(()->{
   String message;
   HttpURLConnection conn=null;
   try{
    android.content.pm.PackageInfo info=a.getPackageManager().getPackageInfo(a.getPackageName(),0);
    conn=(HttpURLConnection)new URL("https://raw.githubusercontent.com/Damiankol/jarvis-server/main/android/latest.json").openConnection();
    conn.setConnectTimeout(6000);conn.setReadTimeout(6000);conn.setUseCaches(false);conn.setInstanceFollowRedirects(false);
    if(conn.getResponseCode()!=200)throw new IOException();
    JSONObject latest;
    try(BufferedReader br=new BufferedReader(new InputStreamReader(conn.getInputStream(),"UTF-8"))){
     StringBuilder json=new StringBuilder();int ch;
     while((ch=br.read())!=-1){if(json.length()>2048)throw new IOException();json.append((char)ch);}
     latest=new JSONObject(json.toString());
    }
    int code=latest.getInt("versionCode");
    if(!PKG.equals(latest.getString("package"))||code<1)throw new IOException();
    message="Zainstalowano "+info.versionName+" ("+info.versionCode+")\n"+
     (code>info.versionCode?"Nowsza wersja testowa "+latest.getString("versionName")+" ("+code+"). Sprawdź dostępność w Google Play.":"Repozytorium nie zawiera nowszej wersji testowej.");
   }catch(Exception e){message="Nie udało się sprawdzić wersji. Sprawdź połączenie lub otwórz Google Play.";}
   final String text=message+(play?"":"\nWersja z Google Play instaluje się osobno i wymaga parowania.");
   a.runOnUiThread(()->{if(!a.isDestroyed()&&!a.isFinishing()&&dialog.isShowing())dialog.setMessage(text);});
  }).start();
 }
}
