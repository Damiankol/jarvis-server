import tempfile,unittest,subprocess
from pathlib import Path
class Speech(unittest.TestCase):
 def test_callback(self):
  root=Path(__file__).resolve().parents[1]
  with tempfile.TemporaryDirectory() as d:
   subprocess.run(['javac','-d',d,root/'android/src/main/java/pl/dom/jarvis/Dialogue.java',root/'tests/DialogueCheck.java'],check=True)
   subprocess.run(['java','-ea','-cp',d,'pl.dom.jarvis.DialogueCheck'],check=True)
