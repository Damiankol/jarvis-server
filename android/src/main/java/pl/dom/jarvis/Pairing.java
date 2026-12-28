package pl.dom.jarvis;
import android.app.*;
import android.content.*;
import java.net.*;
import java.io.*;
import org.json.JSONObject;
import com.journeyapps.barcodescanner.ScanOptions;

final class Pairing {
 static final int SCAN=71;
 static void scan(Main a){
  a.v.cancel();
  ScanOptions options=new ScanOptions().setDesiredBarcodeFormats("QR_CODE").setOrientationLocked(false)
   .setBeepEnabled(false).setBarcodeImageEnabled(false).setPrompt("Zeskanuj kod z panelu JARVIS w Home Assistant");
  a.startActivityForResult(options.createScanIntent(a),SCAN);
 }
 static void result(Main a,Intent data){
  try{
   JSONObject q=new JSONObject(data.getStringExtra("SCAN_RESULT"));
   String origin=q.getString("url"),secret=q.getString("pair");
   URI u=new URI(origin);
   if(q.getInt("jarvis")!=1||!"https".equals(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null||
    !u.getPath().isEmpty()||u.getQuery()!=null||u.getFragment()!=null||!secret.matches("[A-Za-z0-9_-]{43}"))throw new IOException();
   new AlertDialog.Builder(a).setTitle("Połączyć z serwerem?").setMessage(origin+"\n\nSprawdź adres z panelem HA. Po sparowaniu aplikacja zastąpi poprzednie połączenie. Stary dostęp możesz cofnąć w HA.")
    .setNegativeButton("Anuluj",null).setPositiveButton("Sparuj",(d,w)->connect(a,origin,secret)).show();
  }catch(Exception e){a.status.setText("Nieprawidłowy kod. Wygeneruj QR w JARVIS Server 1.1.");}
 }
 static void connect(Main a,String origin,String secret){
  a.status.setText("Łączę z serwerem…");
  ProgressDialog progress=ProgressDialog.show(a,"JARVIS","Trwa parowanie…",true,false);
  new Thread(()->{
   String result;
   try{
    HttpURLConnection conn=(HttpURLConnection)new URL(origin+"/sync").openConnection();
    try{
     conn.setConnectTimeout(7000);conn.setReadTimeout(12000);conn.setInstanceFollowRedirects(false);
     conn.setUseCaches(false);conn.setRequestProperty("Authorization","Pair "+secret);
     conn.setRequestProperty("Content-Type","application/json");
     byte[] body="{\"op\":\"redeem\"}".getBytes("UTF-8");
     conn.setDoOutput(true);conn.setFixedLengthStreamingMode(body.length);
     try(OutputStream os=conn.getOutputStream()){os.write(body);}
     int code=conn.getResponseCode();
     if(code==200){
      try(BufferedReader br=new BufferedReader(new InputStreamReader(conn.getInputStream(),"UTF-8"))){
       String key=new JSONObject(br.readLine()).getString("token");
       if(!key.matches("[A-Za-z0-9_-]{43}"))throw new IOException();
       Voice.save(a,origin,key);
      }
      result="Sparowano. Otwórz Dashboard • synchronizacja.";
     }else result=(code==403||code==401)?"Kod wygasł lub brak dostępu. Sprawdź proxy i wygeneruj nowy QR.":"HTTP "+code+" • sprawdź adres i trasę POST /sync.";
    }finally{conn.disconnect();}
   }catch(Exception ex){result="Nie udało się sparować. Sprawdź HTTPS, adres serwera i /sync. Poprzednie połączenie zachowano.";}
   final String msg=result;
   a.runOnUiThread(()->{if(!a.isDestroyed()&&!a.isFinishing()){progress.dismiss();a.panel();a.status.setText(msg);}});
  }).start();
 }
}
