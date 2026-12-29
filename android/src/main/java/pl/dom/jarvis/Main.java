package pl.dom.jarvis;
import android.app.*;
import android.content.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import android.graphics.*;
import android.webkit.*;
import android.text.InputType;
import android.net.Uri;
public class Main extends Activity {
 LinearLayout box;TextView status;EditText endpoint,token;Voice v;WebView web;ValueCallback<Uri[]> choose;
 boolean dawn(){return getSharedPreferences("ui",0).getBoolean("dawn",true);}
 int ink(){return dawn()?0xff172a2a:0xfff3f6f3;}
 int muted(){return dawn()?0xff5e706d:0xffa3b3b0;}
 int accent(){return dawn()?0xff176c60:0xff9fddce;}
 int surface(){return dawn()?0xfff8f9f6:0xff101819;}
 int dp(int x){return (int)(getResources().getDisplayMetrics().density*x);}
 TextView text(String s,int size,int color){
  TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);t.setPadding(0,dp(9),0,dp(8));box.addView(t);return t;
 }
 void button(String s,Runnable action){
  Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextColor(ink());
  android.graphics.drawable.GradientDrawable bg=new android.graphics.drawable.GradientDrawable();
  bg.setColor(dawn()?0xffffffff:0xff182324);bg.setStroke(1,dawn()?0xffded8cb:0xff34342e);bg.setCornerRadius(dp(15));
  b.setBackground(new android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(0x33e7bc82),bg,null));b.setOnClickListener(x->action.run());
  LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,dp(52));lp.topMargin=dp(8);box.addView(b,lp);
 }
 protected void onCreate(Bundle b){
  super.onCreate(b);java.io.File[] old=new java.io.File(getCacheDir(),"capture").listFiles();if(old!=null)for(java.io.File f:old)if(f.lastModified()<System.currentTimeMillis()-3600000L)f.delete();getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
  v=new Voice(this,(m,busy)->{
   status.setText(m);listening=busy;
   if(web!=null)web.evaluateJavascript("window.voiceResult&&window.voiceResult("+org.json.JSONObject.quote(m)+","+busy+")",null);
  });panel();if(!Voice.url(this).isEmpty())family(true);
 }
 void panel(){
  ScrollView sc=new ScrollView(this);sc.setBackgroundColor(surface());
  box=new LinearLayout(this);box.setOrientation(1);box.setPadding(dp(20),dp(28),dp(20),dp(48));sc.addView(box);
  text("J A R V I S    /    2.5.0",24,accent());
  status=text(Voice.url(this).isEmpty()?"Tryb lokalny • skonfiguruj serwer":"Zapisano adres • sprawdź połączenie",17,ink());
  button("Sprawdź aktualizacje",()->PhoneUI.check(this));
  button("Diagnostyka telefonu",()->startActivity(new Intent(this,Diagnostics.class)));
  button("Sparuj telefon • skanuj QR",()->Pairing.scan(this));
  button("Dashboard • synchronizacja",()->{if(Voice.url(this).isEmpty())Toast.makeText(this,"Zapisz adres serwera i token telefonu",1).show();else family(true);});
  button("Faktura PDF lub zdjęcie",()->{
   if(Voice.url(this).isEmpty()){status.setText("Najpierw sparuj telefon kodem QR.");return;}
   scanOnLoad=true;family(true);
  });
  button("Powiadomienia • włącz i przetestuj",this::enableAlerts);
  if(getSystemService(android.app.job.JobScheduler.class).getPendingJob(Alerts.ID)!=null)button("Wyłącz przypomnienia",()->{Alerts.disable(this);panel();});
  text("Ustaw odbiorców i godziny w HA → Przypomnienia. Telefon sprawdza reguły w tle. Android może opóźnić dostarczenie.",14,muted());
  button("Stan domu / test głosu",()->v.run("status"));
  button("Mów do domu",()->{if(checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)!=0)requestPermissions(new String[]{android.Manifest.permission.RECORD_AUDIO},10);else v.run("voice");});
  button("Zatrzymaj odsłuch",()->{v.cancel();status.setText("Odsłuch zatrzymany. Sprawdź stan wysłanego polecenia.");});
  text("Jedno polecenie • do 8 s. Dźwięk trafia do rozpoznawania mowy w HA. Przykład: „Jaka jest temperatura?”.",14,muted());
  button("Panel rodzinny • dane lokalne",()->family(false));
  text("Serwer domowy",20,ink());
  endpoint=new EditText(this);endpoint.setTextColor(ink());endpoint.setHintTextColor(muted());endpoint.setHint("https://jarvis.…ts.net");endpoint.setSingleLine();endpoint.setText(Voice.url(this));box.addView(endpoint);
  token=new EditText(this);token.setTextColor(ink());token.setHintTextColor(muted());token.setHint("Token telefonu");token.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);token.setSaveEnabled(false);box.addView(token);
  button("Zapisz połączenie",()->{try{Voice.save(this,endpoint.getText().toString().trim().replaceAll("/+$",""),token.getText().toString().trim());token.setText("");status.setText("Zapisano. Wybierz Stan domu.");sc.smoothScrollTo(0,0);}catch(Exception e){Toast.makeText(this,"Sprawdź adres HTTPS bez ścieżki i token (min. 32 znaki)",1).show();}});
  button("Odłącz serwer",()->{v.cancel();Alerts.disable(this);Voice.reset(this);panel();});
  text("Dostęp do serwera chroni blokada telefonu. Hasło panelu rodzinnego dotyczy tylko lokalnych wpisów. Ustawienia demo w panelu nie zmieniają połączenia.",14,muted());
  PhoneUI.show(this,sc);
 }
 void enableAlerts(){
  if(Voice.url(this).isEmpty()){status.setText("Najpierw sparuj telefon przez QR.");return;}
  if(Build.VERSION.SDK_INT>=33 && checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=0){
   requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},14);return;
  }
  if(!Alerts.allowed(this)){notificationSettings();return;}
  status.setText("Sprawdzam połączenie…");
  new Thread(()->{
   try{int count=Alerts.check(this,true);runOnUiThread(()->{if(web==null){panel();status.setText("Powiadomienia włączone • nowe: "+count);}});}
   catch(Exception ex){runOnUiThread(()->status.setText("Sprawdź połączenie, serwer 1.4 i parowanie QR."));}
  }).start();
 }
 void startBillAlerts(){
  try{
   if(!Alerts.allowed(this))throw new IllegalStateException();
   Alerts.schedule(this);
   Toast.makeText(this,"Zapisano cykl. Przypomnienia w tle włączone.",Toast.LENGTH_LONG).show();
  }catch(Exception e){Toast.makeText(this,"Cykl zapisany. Włącz powiadomienia w panelu telefonu.",Toast.LENGTH_LONG).show();}
 }
 void notificationSettings(){
  startActivity(new Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(android.provider.Settings.EXTRA_APP_PACKAGE,getPackageName()));
 }
 public void onRequestPermissionsResult(int code,String[] perms,int[] results){
  super.onRequestPermissionsResult(code,perms,results);
  if(code==202){startBillAlerts();return;}
  if(code==201&&web!=null){if(results.length>0&&results[0]==0){if(foreground)mic();else awaitMic=true;}else web.evaluateJavascript("voiceResult('Brak zgody na mikrofon.',false)",null);return;}
  if(code==150){if(results.length>0&&results[0]==0)takePhoto();else picked(null);return;}
  if(code==14){if(results.length>0&&results[0]==0)enableAlerts();else notificationSettings();}
 }
 boolean listening,continuous,foreground,awaitMic;
 void mic(){
  if(web==null)return;
  if(!foreground&&!listening)return;
  if(listening){v.cancel();listening=false;web.evaluateJavascript("voiceResult('Przerwano. Sprawdź stan wysłanego polecenia.',false)",null);return;}
  if(checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)!=0){requestPermissions(new String[]{android.Manifest.permission.RECORD_AUDIO},201);return;}
  if(continuous)v.converse();else v.run("voice");
 }
 boolean scanOnLoad;
 Uri cameraUri;
 java.io.File capture;
 void clearPhoto(){
  if(cameraUri!=null)revokeUriPermission(cameraUri,Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
  cameraUri=null;
  if(capture!=null)capture.delete();
  capture=null;
 }
 void picked(Uri uri){
  ValueCallback<Uri[]> cb=choose;choose=null;
  if(cb!=null)cb.onReceiveValue(uri==null?null:new Uri[]{uri});
 }
 void takePhoto(){
  try{
   clearPhoto();
   java.io.File dir=new java.io.File(getCacheDir(),"capture");dir.mkdirs();
   capture=java.io.File.createTempFile("scan_",".jpg",dir);
   cameraUri=androidx.core.content.FileProvider.getUriForFile(this,getPackageName()+".documents",capture);
   Intent i=new Intent(android.provider.MediaStore.ACTION_IMAGE_CAPTURE);
   i.putExtra(android.provider.MediaStore.EXTRA_OUTPUT,cameraUri);
   i.setClipData(ClipData.newRawUri("Zdjęcie",cameraUri));
   i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
   startActivityForResult(i,151);
  }catch(Exception e){clearPhoto();picked(null);Toast.makeText(this,"Aparat niedostępny. Wybierz zdjęcie z galerii.",1).show();}
 }
 void family(boolean sync){
  v.cancel();listening=false;web=new WebView(this);web.setBackgroundColor(surface());
  web.getSettings().setJavaScriptEnabled(true);web.getSettings().setDomStorageEnabled(true);web.getSettings().setAllowFileAccess(false);web.getSettings().setAllowContentAccess(false);web.getSettings().setBlockNetworkLoads(true);
  web.setWebViewClient(new WebViewClient(){public void onPageFinished(WebView w,String url){if(scanOnLoad&&sync){scanOnLoad=false;w.evaluateJavascript("scanStart()",null);}} public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){return true;}});
  web.setWebChromeClient(new WebChromeClient(){
   public boolean onShowFileChooser(WebView w,ValueCallback<Uri[]> cb,FileChooserParams p){
    if(choose!=null)choose.onReceiveValue(null);choose=cb;
    if(sync&&p.isCaptureEnabled()){
     if(checkSelfPermission(android.Manifest.permission.CAMERA)!=0)requestPermissions(new String[]{android.Manifest.permission.CAMERA},150);
     else takePhoto();
     return true;
    }
    try{startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType(java.util.Arrays.asList(p.getAcceptTypes()).contains("application/pdf")?"application/pdf":"image/*").addCategory(Intent.CATEGORY_OPENABLE),11);}catch(Exception ex){picked(null);}return true;}
  });
  if(sync){
   WebView view=web;
   view.addJavascriptInterface(new Object(){
    @JavascriptInterface public void billAlerts(){runOnUiThread(()->{
     if(web!=view)return;
     if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=0){requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},202);return;}
     startBillAlerts();
    });}
    @JavascriptInterface public void converse(){runOnUiThread(()->{if(web==view){continuous=true;mic();}});}
    @JavascriptInterface public void endTalk(){runOnUiThread(()->{if(web==view&&listening)mic();});}
    @JavascriptInterface public void speak(){runOnUiThread(()->{if(web==view){continuous=false;mic();}});}
    @JavascriptInterface public void appearance(boolean light){runOnUiThread(()->{
     if(web==view){getSharedPreferences("ui",0).edit().putBoolean("dawn",light).apply();view.setBackgroundColor(surface());}
    });}
    @JavascriptInterface public void updates(){runOnUiThread(()->{if(web==view)PhoneUI.check(Main.this);});}
    @JavascriptInterface public void diagnostics(){runOnUiThread(()->{if(web==view)startActivity(new Intent(Main.this,Diagnostics.class));});}
    @JavascriptInterface public void panelHome(){runOnUiThread(()->{if(web==view)onBackPressed();});}
    @JavascriptInterface public void releasePhoto(){runOnUiThread(()->{if(web==view&&choose==null)clearPhoto();});}
    @JavascriptInterface public void post(int id,String payload){
     if(payload==null||payload.length()>6800000)return;
     new Thread(()->{
      String response;
      try{
       response=new org.json.JSONObject(v.exchange("sync",payload.getBytes("UTF-8"))).toString();
      }catch(Exception ex){response="{\"error\":\"Sprawdź adres, token, HTTPS i dostęp do /sync.\"}";}
      String js="window.receive("+id+",JSON.parse("+org.json.JSONObject.quote(response)+"))";
      runOnUiThread(()->{if(web==view)view.evaluateJavascript(js,null);});
     }).start();
    }
   },"JarvisSync");
  }
  PhoneUI.show(this,web);web.loadUrl("file:///android_asset/"+(sync?"dashboard.html":"index.html"));
 }
 protected void onActivityResult(int request,int result,Intent i){super.onActivityResult(request,result,i);if(request==151){
   Uri uri=result==RESULT_OK&&capture!=null&&capture.length()>0?cameraUri:null;
   picked(uri);
   if(uri==null)clearPhoto();
   return;
  }if(request==Pairing.SCAN){if(result==RESULT_OK&&i!=null)Pairing.result(this,i);else status.setText("Skanowanie przerwane. Sprawdź zgodę na aparat.");return;}if(choose!=null){choose.onReceiveValue(result==RESULT_OK&&i!=null&&i.getData()!=null&&"content".equals(i.getData().getScheme())?new Uri[]{i.getData()}:null);choose=null;}}
 public void onBackPressed(){if(web!=null){v.cancel();listening=false;picked(null);clearPhoto();scanOnLoad=false;panel();web.destroy();web=null;}else super.onBackPressed();}
 protected void onResume(){
  super.onResume();foreground=true;
  if(awaitMic){awaitMic=false;mic();}
 }
 protected void onPause(){
  foreground=false;
  if(continuous&&listening&&web!=null)mic();
  super.onPause();
 }
 protected void onStop(){super.onStop();awaitMic=false;v.cancel();if(listening&&web!=null)web.evaluateJavascript("voiceResult('Przerwano odsłuch.',false)",null);listening=false;}
 protected void onDestroy(){picked(null);clearPhoto();v.close();if(web!=null)web.destroy();super.onDestroy();}
}
