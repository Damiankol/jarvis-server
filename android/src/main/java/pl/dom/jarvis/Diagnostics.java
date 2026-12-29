package pl.dom.jarvis;

import android.app.*;
import android.app.job.JobScheduler;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.File;
import java.util.Date;
import org.json.JSONObject;

public class Diagnostics extends Activity {
 LinearLayout layout;
 int ink,accent,card,muted;
 final String[] names={"Synchronizacja","Home Assistant","Powiadomienia","Aparat","Gemini","Android Auto"};
 final TextView[] results=new TextView[6];
 final String[] notes=new String[6];
 Button sync,ai;
 TextView background;
 File photo;
 int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
 TextView label(String value,int size,int color){
  TextView t=new TextView(this);t.setText(value);t.setTextSize(size);t.setTextColor(color);
  t.setPadding(0,dp(9),0,dp(6));layout.addView(t);return t;
 }
 Button button(String name,Runnable action){
  Button b=new Button(this);b.setText(name);b.setAllCaps(false);b.setTextColor(ink);
  GradientDrawable shape=new GradientDrawable();shape.setColor(card);shape.setCornerRadius(dp(15));
  b.setBackground(new android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(0x33e7bc82),shape,null));
  b.setOnClickListener(v->action.run());
  LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.topMargin=dp(6);layout.addView(b,lp);return b;
 }
 void result(int i,String s){
  notes[i]=s;results[i].setText(s);results[i].setTextColor(s.startsWith("OK")?accent:ink);
 }
 protected void onCreate(Bundle state){
  super.onCreate(state);
  boolean light=getSharedPreferences("ui",0).getBoolean("dawn",true);
  ink=light?0xff172a2a:0xfff3f6f3;accent=light?0xff176c60:0xff9fddce;
  card=light?0xfffffdf8:0xff20211e;muted=light?0xff5e706d:0xffa3b3b0;
  ScrollView sc=new ScrollView(this);sc.setFitsSystemWindows(true);sc.setBackgroundColor(light?0xfff8f9f6:0xff101819);
  layout=new LinearLayout(this);layout.setOrientation(1);layout.setPadding(dp(21),dp(26),dp(21),dp(48));sc.addView(layout);
  label("J A R V I S    /    2.4.1",13,accent);label("Diagnostyka",30,ink);
  label("Testy uruchamiasz osobno. Raport nie zawiera adresu, tokenu, zdjęć ani wpisów rodziny.",14,muted);
  if(state!=null&&state.containsKey("file"))photo=new File(getCacheDir(),"capture/"+state.getString("file"));
  for(int i=0;i<6;i++){
   label("0"+(i+1)+"    "+names[i],18,accent).setPadding(0,dp(26),0,0);
   results[i]=label("",15,ink);
   String old=state==null?null:state.getString("r"+i);
   result(i,old==null?"Nie sprawdzono":old.startsWith("Trwa")?"Powtórz test po zmianie ekranu":old);
   switch(i){
    case 1:sync=button("Sprawdź synchronizację i HA",()->network(false));break;
    case 2:
     background=label("",14,muted);
     button("Wyślij lokalny test",this::notifyTest);
     button("Ustawienia powiadomień",()->startActivity(new Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(android.provider.Settings.EXTRA_APP_PACKAGE,getPackageName())));break;
    case 3:label("Zrób zdjęcie neutralnego przedmiotu. JARVIS usunie kopię testową bez wysyłania.",14,muted);
     button("Otwórz aparat",this::camera);break;
    case 4:label("Jedno zapytanie tekstowe „Odpowiedz tylko JARVIS_OK” bez danych domu. Może zużyć limit API.",14,muted);
     ai=button("Wyślij test do Gemini",()->network(true));break;
    case 5:label("Na postoju otwórz JARVIS w samochodzie. Wybierz Stan domu i sprawdź dźwięk. Po powrocie sprawdź czas żądania ekranu.",14,muted);
     button("Odśwież stan Android Auto",this::car);break;
   }
  }
  button("Kopiuj raport",()->{
   String s="JARVIS 2.4.1 • Android "+Build.VERSION.RELEASE+" • "+stamp(System.currentTimeMillis());
   for(int i=0;i<6;i++)s+="\n"+names[i]+" • "+notes[i]+(i==2?" • "+background.getText():"");
   getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("JARVIS",s));
   Toast.makeText(this,"Raport skopiowany",0).show();
  });
  button("Wróć",this::finish);setContentView(sc);
 }
 protected void onSaveInstanceState(Bundle b){
  super.onSaveInstanceState(b);for(int i=0;i<6;i++)b.putString("r"+i,notes[i]);
  if(photo!=null)b.putString("file",photo.getName());
 }
 String stamp(long t){return new java.text.SimpleDateFormat("dd.MM.yyyy HH:mm:ss",java.util.Locale.US).format(new Date(t));}
 protected void onResume(){
  super.onResume();car();
  background.setText((Alerts.allowed(this)?"Kanał dozwolony":"Kanał lub zgoda wyłączone")+" • zadanie w tle "+(getSystemService(JobScheduler.class).getPendingJob(Alerts.ID)!=null?"zaplanowane":"niezaplanowane"));
 }
 void car(){
  String state;
  try{state=getPackageManager().getApplicationInfo("com.google.android.projection.gearhead",0).enabled?"Pakiet aktywny":"Pakiet wyłączony";}
  catch(Exception e){state="Nie wykryto pakietu";}
  long when=getSharedPreferences("diagnostics",0).getLong("car",0);
  result(5,state+" • mikrofon "+(checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)==0?"dozwolony":"bez zgody")+"\n"+(when==0?"Brak żądania ekranu od aktualizacji":"Ostatnie żądanie ekranu • "+stamp(when)));
 }
 JSONObject call(String payload)throws Exception{
  return new JSONObject(Voice.exchange(this,"sync",payload.getBytes("UTF-8")));
 }
 String probe(int i){
  if(Voice.url(this).isEmpty())return "Najpierw sparuj telefon kodem QR";
  long start=SystemClock.elapsedRealtime();
  try{
   JSONObject r=call(i==0?"{\"op\":\"list\"}":i==1?"{\"op\":\"diagnostics\"}":"{\"op\":\"ask\",\"share\":false,\"text\":\"Odpowiedz tylko JARVIS_OK\"}");
   String ms=" • "+(SystemClock.elapsedRealtime()-start)+" ms";
   if(i==0)return r.optJSONArray("items")!=null&&r.optJSONArray("plans")!=null?"OK • pobrano wpisy i plany"+ms:"Niepełna odpowiedź /sync";
   if(i==1)return !r.has("ha")?"Sprawdź wersję dodatku":(r.optBoolean("ha")?"OK • API odpowiada":"Brak potwierdzenia API HA")+ms+(r.optBoolean("geminiConfigured")?"":" • brak klucza lub modelu Gemini");
   String a=r.optString("answer","").trim();
   if(a.startsWith("Wpisz klucz"))return "Ustaw klucz i model Gemini w dodatku";
   return a.equals("JARVIS_OK")?"OK • potwierdzono odpowiedź"+ms:a.isEmpty()?"Brak odpowiedzi • sprawdź model i limit":"Odpowiedź bez oczekiwanego tekstu";
  }catch(Voice.HttpFailure e){return "HTTP "+e.code+(e.code==403||e.code==401?" • sprawdź parowanie":e.code==404?" • sprawdź trasę /sync":e.code==400?" • sprawdź wersję dodatku":" • sprawdź serwer");}
  catch(java.net.SocketTimeoutException e){return "Przekroczono czas oczekiwania";}
  catch(javax.net.ssl.SSLException e){return "Sprawdź HTTPS i certyfikat";}
  catch(java.net.UnknownHostException e){return "Nie znaleziono hosta • sprawdź DNS i sieć";}
  catch(Exception e){return "Nie potwierdzono • sprawdź sieć i parowanie";}
 }
 void network(boolean gemini){
  Button b=gemini?ai:sync;b.setEnabled(false);
  int first=gemini?4:0,last=gemini?4:1;
  for(int i=first;i<=last;i++)result(i,"Trwa sprawdzanie…");
  new Thread(()->{
   for(int j=first;j<=last;j++){
    if(isDestroyed()||isFinishing())return;
    int i=j;String value=probe(i);
    runOnUiThread(()->{if(!isDestroyed()){result(i,value);if(i==last)b.setEnabled(true);}});
   }
  }).start();
 }
 void notifyTest(){
  if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=0){
   requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},2);return;
  }
  if(!Alerts.allowed(this)){result(2,"Włącz kanał Przypomnienia rodzinne");return;}
  NotificationManager m=Alerts.manager(this);
  m.notify("diagnostics",192,new Notification.Builder(this,Alerts.CHANNEL).setSmallIcon(R.drawable.bell)
   .setContentTitle("JARVIS • Diagnostyka").setContentText("Test lokalny • "+stamp(System.currentTimeMillis())).setTimeoutAfter(60000).build());
  result(2,"Wysłano • sprawdź zasobnik");
  layout.postDelayed(()->{
   for(android.service.notification.StatusBarNotification n:m.getActiveNotifications())
    if("diagnostics".equals(n.getTag())&&n.getId()==192){result(2,"OK • aktywne w systemie. Sprawdź widoczność i dźwięk.");return;}
   result(2,"Brak potwierdzenia • powiadomienie mogło zostać usunięte");
  },800);
 }
 void camera(){
  if(checkSelfPermission(android.Manifest.permission.CAMERA)!=0){requestPermissions(new String[]{android.Manifest.permission.CAMERA},3);return;}
  try{
   File dir=new File(getCacheDir(),"capture");dir.mkdirs();photo=File.createTempFile("diag_",".jpg",dir);
   android.net.Uri uri=androidx.core.content.FileProvider.getUriForFile(this,getPackageName()+".documents",photo);
   Intent i=new Intent(android.provider.MediaStore.ACTION_IMAGE_CAPTURE).putExtra(android.provider.MediaStore.EXTRA_OUTPUT,uri);
   i.setClipData(ClipData.newRawUri("Test",uri));i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
   startActivityForResult(i,3);
  }catch(Exception e){cleanup();result(3,"Nie można otworzyć aparatu");}
 }
 void cleanup(){if(photo!=null){photo.delete();photo=null;}}
 public void onRequestPermissionsResult(int code,String[] p,int[] g){
  super.onRequestPermissionsResult(code,p,g);
  if(g.length==0||g[0]!=0){result(code,"Brak zgody • sprawdź uprawnienia aplikacji");return;}
  if(code==2)notifyTest();else if(code==3)camera();
 }
 protected void onActivityResult(int code,int outcome,Intent data){
  super.onActivityResult(code,outcome,data);if(code!=3)return;
  try{
   if(outcome!=RESULT_OK){result(3,"Anulowano");return;}
   BitmapFactory.Options o=new BitmapFactory.Options();o.inJustDecodeBounds=true;
   String path=photo.getPath();BitmapFactory.decodeFile(path,o);
   int w=o.outWidth,h=o.outHeight;o.inJustDecodeBounds=false;o.inSampleSize=Math.max(1,Math.max(w,h)/256);
   Bitmap image=BitmapFactory.decodeFile(path,o);
   if(image==null)throw new IllegalStateException();
   image.recycle();result(3,"OK • odczytano zdjęcie "+w+" × "+h);
  }catch(Exception e){result(3,"Nie udało się odczytać zdjęcia");}finally{cleanup();}
 }
}
