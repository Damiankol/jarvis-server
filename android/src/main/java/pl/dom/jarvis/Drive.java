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
  String status="Zapytaj o światło lub temperaturę";
  boolean busy;
  final Voice v;
  Home(CarContext c){super(c);
   v=new Voice(c,(m,b)->{status=m;busy=b;invalidate();});
   getLifecycle().addObserver(new LifecycleEventObserver(){
    public void onStateChanged(LifecycleOwner o,Lifecycle.Event e){
     if(e==Lifecycle.Event.ON_STOP){v.cancel();busy=false;status="Sterowanie domem";}
     if(e==Lifecycle.Event.ON_DESTROY)v.close();
    }});
  }
  public Template onGetTemplate(){
   getCarContext().getSharedPreferences("diagnostics",0).edit().putLong("car",System.currentTimeMillis()).apply();
   ItemList.Builder rows=new ItemList.Builder();
   rows.addItem(new Row.Builder().setTitle(busy?"Anuluj":"Polecenie głosowe").addText(status).setOnClickListener(()->{
    if(busy){v.cancel();busy=false;status="Przerwano odsłuch odpowiedzi";invalidate();}else v.run("voice");
   }).build());
   if(!busy)rows.addItem(new Row.Builder().setTitle("Stan domu").setOnClickListener(()->v.run("status")).build());
   return new ListTemplate.Builder().setTitle("JARVIS • Dom").setHeaderAction(Action.APP_ICON).setSingleList(rows.build()).build();
  }
 }
}
