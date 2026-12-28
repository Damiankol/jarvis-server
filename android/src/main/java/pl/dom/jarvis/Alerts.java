package pl.dom.jarvis;
import android.app.*;
import android.app.job.*;
import android.content.*;
import org.json.*;
import java.util.*;

public class Alerts extends JobService {
 static final int ID=14001;
 static final String CHANNEL="family";
 static NotificationManager manager(Context c){
  NotificationManager m=c.getSystemService(NotificationManager.class);
  m.createNotificationChannel(new NotificationChannel(CHANNEL,"Przypomnienia rodzinne",NotificationManager.IMPORTANCE_DEFAULT));
  return m;
 }
 static boolean allowed(Context c){
  NotificationManager m=manager(c);
  return m.areNotificationsEnabled() && m.getNotificationChannel(CHANNEL).getImportance()!=0;
 }
 static void schedule(Context c){
  JobScheduler js=c.getSystemService(JobScheduler.class);
  if(js.getPendingJob(ID)==null && js.schedule(new JobInfo.Builder(ID,new ComponentName(c,Alerts.class))
   .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPeriodic(900000L).setPersisted(true).build())!=JobScheduler.RESULT_SUCCESS)throw new IllegalStateException();
 }
 static void disable(Context c){
  c.getSystemService(JobScheduler.class).cancel(ID);
  manager(c).cancelAll();
  c.getSharedPreferences("alerts",0).edit().clear().apply();
 }
 static synchronized int check(Context c,boolean test)throws Exception{
  if(!allowed(c)||Voice.url(c).isEmpty())throw new IllegalStateException();
  JSONObject response=new JSONObject(Voice.exchange(c,"sync","{\"op\":\"poll\"}".getBytes("UTF-8")));
  String date=response.getString("date");
  SharedPreferences prefs=c.getSharedPreferences("alerts",0);
  Set<String> seen=new HashSet<>(prefs.getStringSet(date,Collections.emptySet()));
  JSONArray list=response.getJSONArray("alerts");
  ArrayList<String> lines=new ArrayList<>();
  for(int i=0;i<list.length();i++){
   JSONObject a=list.getJSONObject(i);
   String key=android.util.Base64.encodeToString(java.security.MessageDigest.getInstance("SHA-256").digest(a.getString("key").getBytes("UTF-8")),2);
   if(seen.add(key))lines.add(a.getString("heading")+" — "+a.getString("body"));
  }
  if(!test&&c.getSystemService(JobScheduler.class).getPendingJob(ID)==null)return 0;
  if(test)schedule(c);
  if(lines.isEmpty()&&!test)return 0;
  Intent intent=new Intent(c,Main.class).putExtra("dashboard",true);
  PendingIntent open=PendingIntent.getActivity(c,1,intent,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
  String heading=lines.isEmpty()?"JARVIS • Test połączenia":"JARVIS • Przypomnienia ("+lines.size()+")";
  String body=lines.isEmpty()?"Telefon połączony. Brak nowych przypomnień.":android.text.TextUtils.join("\n",lines);
  Notification n=new Notification.Builder(c,CHANNEL).setSmallIcon(R.drawable.bell)
   .setContentTitle(heading).setContentText(body).setStyle(new Notification.BigTextStyle().bigText(body))
   .setVisibility(Notification.VISIBILITY_PRIVATE).setContentIntent(open).setAutoCancel(true).build();
  manager(c).notify(lines.isEmpty()?1:lines.get(0).hashCode(),n);
  prefs.edit().clear().putStringSet(date,seen).apply();
  return lines.size();
 }
 volatile boolean stopped;
 public boolean onStartJob(JobParameters p){
  stopped=false;
  new Thread(()->{
   boolean retry=false;
   try{if(allowed(this))check(this,false);}catch(Exception ex){retry=true;}
   if(!stopped)jobFinished(p,retry);
  }).start();
  return true;
 }
 public boolean onStopJob(JobParameters p){stopped=true;return true;}
}
