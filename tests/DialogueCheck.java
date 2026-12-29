package pl.dom.jarvis;
public class DialogueCheck {
 public static void main(String[] args){
  Dialogue d=new Dialogue();
  String first=d.waitForSpeech();
  assert d.consume(first);
  assert !d.consume(first);
  String old=d.waitForSpeech();
  d.clear();
  assert !d.consume(old);
  String fresh=d.waitForSpeech();
  assert !d.consume(old);
  assert d.consume(fresh);
 }
}
