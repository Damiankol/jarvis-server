# JARVIS 1.0 • konfiguracja

## Aktualizacja

Wykonaj kopię dodatku. W sklepie aplikacji HA wybierz ⋮ → Sprawdź aktualizacje. Na karcie JARVIS Server wybierz Aktualizuj. Pozostaw tę samą instalację i jej /data/jarvis.db. W razie problemu przywróć kopię. Po aktualizacji odśwież panel. Widok wypełnia obszar Ingress. Pełny ekran zależy od uprawnień przeglądarki do iframe. Na komputerze możesz użyć F11.

Panel działa bez Gemini. Wszystkie osoby z dostępem do niego mają pełny dostęp do wpisów. Pusta kwota oznacza wydarzenie. Zapis i zmiana statusu trafiają do wspólnej bazy. Widoczny panel pobiera zmiany co 20 sekund. Bez połączenia nie można zapisywać. Kwota obejmuje wszystkie otwarte wpisy z kwotą, bez prognoz i automatycznego naliczania kolejnych rat.

## Gemini i MCP

- W konfiguracji dodatku wprowadź gemini_key z Google AI Studio. Wybierz dostępny model obsługujący generateContent i audio WAV. Zapisz i uruchom ponownie. Przycisk Zapytaj wysyła pytanie do Google. Google może naliczyć opłaty. Nie wpisuj sekretów. Dane z tabeli SQLite nie są automatycznie dołączane.
- W HA dodaj integrację Model Context Protocol Server. Udostępnij tylko wybrane encje asystentom głosowym. Kliknij Odczytaj MCP. Bez mcp_token Jarvis próbuje odczytu przez proxy Supervisora. Jeśli żądanie zostanie odrzucone, ustaw mcp_token na długoterminowy token dedykowanego użytkownika HA bez uprawnień administratora oraz mcp_url na adres swojej instalacji zakończony /api/mcp/assist. Preferuj zaufany HTTPS. Domyślne http://homeassistant:8123/api/mcp/assist dotyczy wewnętrznej sieci HA OS, w której token jest przesyłany bez szyfrowania. Nie wysyłaj go do obcego serwera.
- Jarvis odczytuje zasób homeassistant://assist/context-snapshot. Widzą go osoby z dostępem do panelu i tokenu telefonu. Zaznaczenie pola przy pytaniu dołącza do Gemini bieżący odczyt, maksymalnie 16 000 znaków, tylko na jedno pytanie.
- Stan domu i Android Auto korzystają z REST. Ustaw lamp na light.twoja_lampa i temperature na sensor.twoj_czujnik w °C. Pozostaw allow_light wyłączone na czas testów. Włączenie pozwala sterować wskazaną lampą głosem bez dodatkowego potwierdzenia. Rozpoznanie może być błędne. Nie przypisuj urządzeń związanych z bezpieczeństwem. Nagranie do 8 sekund jest przekazywane do Gemini.

## Android 1.0

1. Ustaw phone_token na losowy sekret (np. wynik openssl rand -hex 32). Minimum 32 znaki ASCII. Zapisz i uruchom ponownie. Ten token umożliwia odczyt i zmianę wszystkich wpisów, odczyt MCP oraz używanie Gemini. Chroń telefon blokadą. W razie utraty zmień token na serwerze.
2. Dla APK użyj prywatnego reverse proxy HTTPS z poprawnym certyfikatem. Skieruj POST /sync, /voice i /status do portu 8099 dodatku z zachowaniem ścieżki, Authorization i Content-Length. Jeśli działały polecenia w wersji 0.9, wystarczy dołączyć /sync. Użyj osobnego hosta, nie przechwytuj ścieżek HA. Nie publikuj portu 8099 w internecie. Port hosta domyślnie wyłączony. W sieci dodatków użyj nazwy hosta dodatku z HA. Dla zewnętrznego proxy udostępnij port tylko w zaufanej sieci.
3. Przykład Caddy dla prywatnego hosta z działającym DNS i zaufanym certyfikatem. Zastąp obie nazwy własnymi. Ogranicz dostęp do LAN lub VPN.

```
jarvis.example.org {
    @api {
        method POST
        path /sync /voice /status
    }
    reverse_proxy @api host-dodatku:8099
    respond 404
}
```

4. W telefonie zapisz sam adres HTTPS bez ścieżki oraz phone_token. Link do strony Ingress HA nie jest adresem API. Otwórz Dashboard • synchronizacja, dodaj wydarzenie i sprawdź je w HA. Zamknij je w HA i wybierz Odśwież na telefonie.
5. Panel lokalny APK 0.9 pozostaje oddzielny. Brak automatycznej migracji z telefonu, synchronizacji zdjęć i urodzin. Wersja Android Auto udostępnia tylko funkcje domu. Do testów w aucie zainstaluj przez Google Play i sprawdź działanie na postoju.
