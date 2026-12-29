package pl.dom.jarvis;
import android.content.*;
import android.media.*;
import android.os.*;
import android.speech.tts.TextToSpeech;
import android.security.keystore.*;
import android.util.Base64;
import androidx.car.app.CarContext;
import androidx.car.app.media.CarAudioRecord;
import java.io.*;
import java.util.*;
import java.net.*;
import java.security.*;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;
import org.json.JSONObject;

class Voice {
 interface View {void update(String msg,boolean busy);}
 private final Context c;
 private final View ui;
 private final Handler h=new Handler(Looper.getMainLooper());
 private TextToSpeech t;
 private boolean ready;
 private final Dialogue dialogue=new Dialogue();
 private void finished(String key,boolean ok){
  if(!dialogue.consume(key))return;
  if(!ok){cancel();ui.update("Przerwano odczyt. Rozmowa zakończona.",false);return;}
  int id=generation;
  h.postDelayed(()->{if(id==generation)turn("voice",true);},380);
 }
 private String session;
 private volatile int generation;
 private volatile boolean recording;
 private static SharedPreferences prefs(Context c){return c.getSharedPreferences("settings",0);}
 static String url(Context c){return prefs(c).getString("url","");}
 static Key key()throws Exception{
  KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);
  if(ks.containsAlias("jarvis09"))return ks.getKey("jarvis09",null);
  KeyGenerator gen=KeyGenerator.getInstance("AES","AndroidKeyStore");
  gen.init(new KeyGenParameterSpec.Builder("jarvis09",3).setBlockModes("GCM").setEncryptionPaddings("NoPadding").build());return gen.generateKey();
 }
 static synchronized void save(Context c,String u,String token)throws Exception{
  URI uri=new URI(u);
  if(!"https".equals(uri.getScheme())||uri.getHost()==null||uri.getUserInfo()!=null||uri.getQuery()!=null||uri.getFragment()!=null||!uri.getPath().isEmpty()||token.length()<32)throw new IOException();
  Cipher a=Cipher.getInstance("AES/GCM/NoPadding");a.init(Cipher.ENCRYPT_MODE,key());
  byte[] enc=a.doFinal(token.getBytes("UTF-8"));
  prefs(c).edit().putString("url",u).putString("iv",Base64.encodeToString(a.getIV(),2)).putString("token",Base64.encodeToString(enc,2)).apply();
 }
 static synchronized void reset(Context c){prefs(c).edit().clear().apply();}
 Voice(Context context,View v){
  c=context;ui=v;
  t=new TextToSpeech(c.getApplicationContext(),r->h.post(()->{if(t!=null&&r==0){
   t.setOnUtteranceProgressListener(new android.speech.tts.UtteranceProgressListener(){
    public void onStart(String key){}
    public void onDone(String key){h.post(()->finished(key,true));}
    public void onError(String key){h.post(()->finished(key,false));}
    public void onStop(String key,boolean interrupted){onError(key);}
   });
   ready=t.setLanguage(Locale.forLanguageTag("pl-PL"))>=0;
   t.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANT).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build());
  }}));
 }
 void cancel(){generation++;dialogue.clear();session=null;recording=false;if(t!=null)t.stop();}
 void close(){cancel();if(t!=null)t.shutdown();t=null;}
 void run(String command){cancel();turn(command,false);}
 void converse(){cancel();session="start";turn("voice",true);}
 private void turn(String command,boolean loop){
  int id=++generation;
  String token=loop?session:null;
  boolean mic=command.equals("voice");
  if(mic&&c.checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)!=0){ui.update("Zezwól na mikrofon na telefonie.",false);return;}
  if(url(c).isEmpty()&&!command.equals("status")){ui.update("Skonfiguruj serwer na telefonie.",false);return;}
  ui.update(mic?"Słucham. Powiedz polecenie.":"Sprawdzam…",true);
  new Thread(()->{
   try{
    byte[] audio=mic?capture(id):new byte[0];
    if(id!=generation)return;
    if(mic)h.post(()->{if(id==generation)ui.update("Rozpoznaję…",true);});
    if(id!=generation)return;
    if(loop){
     JSONObject result=new JSONObject(exchange(c,command,audio,token));
     String reply=result.getString("answer"),next=result.optString("session","");
     h.post(()->answer(id,reply,next));
    }else{
     String reply=url(c).isEmpty()?"Test lokalny. Synteza mowy działa. Brak połączenia z domem.":request(command,audio);
     h.post(()->answer(id,reply,""));
    }
   }catch(Exception e){
    h.post(()->{if(id==generation){
     cancel();
     ui.update(e instanceof NoSpeech?"Nie słyszę polecenia. Koniec nasłuchu.":"Brak potwierdzenia. Sprawdź stan przed ponowieniem.",false);
    }});
   }
  }).start();
 }
 private void answer(int id,String reply,String next){
  if(id!=generation)return;
  boolean again=next.matches("[a-f0-9]{32}");
  session=again?next:null;
  String key=again?dialogue.waitForSpeech():"answer";
  boolean said=ready&&t!=null&&t.speak(reply,TextToSpeech.QUEUE_FLUSH,null,key)==TextToSpeech.SUCCESS;
  if(!said){cancel();ui.update(reply+" • Sprawdź głos PL",false);return;}
  ui.update(reply,again);
  if(again)h.postDelayed(()->finished(key,false),90000);
 }
 static class NoSpeech extends Exception{}
 synchronized byte[] capture(int id)throws Exception{
  if(id!=generation)throw new NoSpeech();
  AudioManager am=(AudioManager)c.getSystemService(Context.AUDIO_SERVICE);
  AudioFocusRequest focus=new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_EXCLUSIVE)
    .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANT).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
    .setOnAudioFocusChangeListener(state->{if(state<0&&id==generation){cancel();ui.update("Przerwano nagrywanie",false);}},h).build();
  if(am.requestAudioFocus(focus)!=AudioManager.AUDIOFOCUS_REQUEST_GRANTED)throw new IOException();
  CarAudioRecord car=null; AudioRecord phone=null;boolean started=false;
  try{
   if(c instanceof CarContext){car=CarAudioRecord.create((CarContext)c);car.startRecording();}
   else{phone=new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION,16000,16,2,Math.max(8192,AudioRecord.getMinBufferSize(16000,16,2)));phone.startRecording();}
   started=true;
   ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] b=new byte[512];int quiet=0,voiced=0;long start=SystemClock.elapsedRealtime();
   while(id==generation&&out.size()<256000&&SystemClock.elapsedRealtime()-start<8500){
    int n=car!=null?car.read(b,0,b.length):phone.read(b,0,b.length);
    if(n<0)throw new NoSpeech();if(n==0){Thread.sleep(10);continue;}
    out.write(b,0,n);double power=0;
    for(int i=1;i<n;i+=2){int sample=(b[i]<<8)|(b[i-1]&255);power+=sample*sample;}
    if(Math.sqrt(power*2/n)>420){quiet=0;voiced+=n;}else quiet+=n;
    if(voiced>2400&&quiet>28800)break;
   }
   if(voiced<2400)throw new NoSpeech();return out.toByteArray();
  }finally{try{if(car!=null&&started)car.stopRecording();if(phone!=null)phone.release();}finally{am.abandonAudioFocusRequest(focus);}}
 }
 String request(String command,byte[] audio)throws Exception{
  return new JSONObject(exchange(command,audio)).getString("answer");
 }
 String exchange(String command,byte[] audio)throws Exception{
  return exchange(c,command,audio);
 }
 static class HttpFailure extends IOException {final int code;HttpFailure(int code){this.code=code;}}
 static String exchange(Context c,String command,byte[] audio)throws Exception{
  return exchange(c,command,audio,null);
 }
 static String exchange(Context c,String command,byte[] audio,String turnToken)throws Exception{
  String origin,token; synchronized(Voice.class){SharedPreferences p=prefs(c);origin=url(c);
  Cipher a=Cipher.getInstance("AES/GCM/NoPadding");a.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,Base64.decode(p.getString("iv",""),2)));
  token=new String(a.doFinal(Base64.decode(p.getString("token",""),2)),"UTF-8");
  } HttpURLConnection conn=(HttpURLConnection)new URL(origin+"/"+command).openConnection();
  try{
   if(turnToken!=null)conn.setRequestProperty("X-Jarvis-Session",turnToken);
   conn.setConnectTimeout(6000);conn.setReadTimeout(30000);conn.setInstanceFollowRedirects(false);
   conn.setRequestProperty("Authorization","Bearer "+token);conn.setRequestProperty("Content-Type","application/octet-stream");conn.setDoOutput(true);conn.setFixedLengthStreamingMode(audio.length);
   try(OutputStream os=conn.getOutputStream()){os.write(audio);}
   int code=conn.getResponseCode();if(code!=200)throw new HttpFailure(code);
   try(BufferedReader br=new BufferedReader(new InputStreamReader(conn.getInputStream(),"UTF-8"))){return br.readLine();}
  }finally{conn.disconnect();}
 }
}
