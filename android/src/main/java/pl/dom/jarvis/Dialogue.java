package pl.dom.jarvis;

// Main thread only. Consume each TTS callback once, including delayed callbacks.
final class Dialogue {
 private String pending;
 private int serial;
 String waitForSpeech(){
  pending="turn-"+(++serial);
  return pending;
 }
 void clear(){pending=null;}
 boolean consume(String id){
  if(pending==null||!pending.equals(id))return false;
  clear();
  return true;
 }
}
