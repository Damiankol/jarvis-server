package pl.dom.jarvis;
import android.content.Intent;
import androidx.car.app.*;
import androidx.car.app.model.*;
import androidx.car.app.validation.HostValidator;
import androidx.lifecycle.*;

public class Drive extends CarAppService {
 public HostValidator createHostValidator(){return new HostValidator.Builder(this).addAllowedHosts(androidx.car.app.R.array.hosts_allowlist_sample).build();}
 public Session onCreateSession(){return new Session(){
  public Screen onCreateScreen(Intent i){return new Home(getCarContext());}
 };}
 static class Home extends Screen{
  String status="Dotknij, aby rozpocząć";
  boolean busy;
  final Voice v;
  Home(CarContext c){super(c);
   v=new Voice(c,(m,b)->{
    busy=b;
    status=b&&!m.startsWith("Słucham")&&!m.equals("Rozpoznaję…")?"Odpowiadam…":m;
    if(status.length()>85)status=status.substring(0,82)+"…";
    invalidate();
   });
   getLifecycle().addObserver(new LifecycleEventObserver(){
    public void onStateChanged(LifecycleOwner o,Lifecycle.Event e){
     if(e==Lifecycle.Event.ON_STOP)stopTalk();
     if(e==Lifecycle.Event.ON_DESTROY)v.close();
    }});
  }
  void stopTalk(){v.cancel();busy=false;status="Rozmowa zakończona";}
  void startTalk(boolean continuous){
   if(busy||!getLifecycle().getCurrentState().isAtLeast(Lifecycle.State.STARTED))return;
   if(Voice.url(getCarContext()).isEmpty())status="Na postoju sparuj telefon z JARVIS";
   else if(getCarContext().checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)!=0)status="Na postoju zezwól na mikrofon w telefonie";
   else {if(continuous)v.converse();else v.run("voice");return;}
   invalidate();
  }
  public Template onGetTemplate(){
   getCarContext().getSharedPreferences("diagnostics",0).edit().putLong("car",System.currentTimeMillis()).apply();
   ItemList.Builder rows=new ItemList.Builder();
   rows.addItem(new Row.Builder().setTitle("Rozmowa z JARVIS").addText(status).setOnClickListener(()->startTalk(true)).build());
   rows.addItem(new Row.Builder().setTitle("Zakończ rozmowę").setOnClickListener(()->{stopTalk();invalidate();}).build());
   rows.addItem(new Row.Builder().setTitle("Jedno polecenie").setOnClickListener(()->startTalk(false)).build());
   rows.addItem(new Row.Builder().setTitle("Stan domu").setOnClickListener(()->{if(!busy)v.run("status");}).build());
   return new ListTemplate.Builder().setTitle("JARVIS • Dom").setHeaderAction(Action.APP_ICON).setSingleList(rows.build()).build();
  }
 }
}
