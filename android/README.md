# JARVIS Android 1.10.0

Gradle 8.9, JDK 17 lub 21, SDK 35. Z katalogu android uruchom `gradle assembleDebug`. Dashboard pobierany jest z sąsiedniego katalogu jarvis. Publiczna kompilacja pomija rodzinny zestaw danych demonstracyjnych z prywatnego index.html. Klucz podpisu APK pozostaje poza repozytorium.

Po aktualizacji serwera otwórz Ustawienia → Diagnostyka telefonu. Sprawdź odczyt danych oraz HA. Test lokalny używa kanału rodzinnego bez zmiany harmonogramu. Test aparatu odczytuje tymczasowe zdjęcie i usuwa kopię. Test Gemini wysyła wyłącznie stałe pytanie bez kontekstu domu. Na postoju otwórz aplikację w Android Auto i sprawdź Stan domu. Wróć do diagnostyki i sprawdź czas żądania ekranu. Nie potwierdza on działania mikrofonu ani głośników. Skopiuj raport ręcznie.
