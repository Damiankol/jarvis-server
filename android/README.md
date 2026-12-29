# JARVIS Android 2.4.3

Gradle 8.9, JDK 17 lub 21, SDK 35, targetSdk 36. Z katalogu android uruchom `gradle assembleDebug`. Dashboard pobierany jest z sąsiedniego katalogu jarvis. Publiczna kompilacja pomija rodzinny zestaw danych demonstracyjnych z prywatnego index.html. Klucz podpisu APK pozostaje poza repozytorium.

Po aktualizacji serwera otwórz Ustawienia → Diagnostyka telefonu. Sprawdź odczyt danych oraz HA. Test lokalny używa kanału rodzinnego bez zmiany harmonogramu. Test aparatu odczytuje tymczasowe zdjęcie i usuwa kopię. Test Gemini wysyła wyłącznie stałe pytanie bez kontekstu domu. Na postoju otwórz aplikację w Android Auto i sprawdź Stan domu. Wróć do diagnostyki i sprawdź czas żądania ekranu. Nie potwierdza on działania mikrofonu ani głośników. Skopiuj raport ręcznie.

Android Auto • Do testów przez Google Play zbuduj gradle -PautoTest bundleRelease z publicznymi zasobami. Pakiet pl.dom.jarvis.autotest ma własne dane i wymaga osobnego parowania. Na postoju sparuj go, przypisz profil i zezwól na mikrofon. Uruchom Jarvis 4 Home Assistant z ekranu auta i wybierz „Rozmowa z JARVIS”. Po odpowiedzi poczekaj na „Słucham”. Zakończ głosem lub drugim wierszem. Odłączenie lub zatrzymanie ekranu kończy nasłuch. Android Auto wymaga instalacji z zaufanego źródła, np. Google Play Internal App Sharing. Wersja standardowa nadal używa pl.dom.jarvis.

„Sprawdź aktualizacje” porównuje zainstalowany kod z android/latest.json na gałęzi main. Przy wydaniu zmień oba numery w tym pliku i w build.gradle. Dostępność aktualizacji dla konkretnego konta określa Google Play. Sprawdź na telefonie pozycję panelu, diagnostyki i formularzy w pionie, poziomie oraz przy otwartej klawiaturze, z gestami i z nawigacją trzema przyciskami.
