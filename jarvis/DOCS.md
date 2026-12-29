# JARVIS 1.1 • konfiguracja

## Parowanie QR • JARVIS Home 1.1

1. Zaktualizuj dodatek w tej samej instalacji i odśwież panel Ingress. Użytkownicy mający dostęp do tego panelu mogą dodawać i odłączać telefony. Ogranicz jego dostęp do zaufanych domowników.
2. Przygotuj adres HTTPS API zgodnie z sekcją poniżej. Telefon musi docierać do POST /sync dodatku, z zachowaniem Authorization (schemat Pair przy rejestracji, Bearer później). Wyłącz rejestrowanie tego nagłówka i ciał odpowiedzi w proxy. Nie wystawiaj portu 8099 bezpośrednio w internecie. Strona logowania HA pod tym samym adresem nie wystarczy.
3. W HA wybierz Telefony • QR. Sprawdź podpowiedziany adres, wpisz nazwę telefonu i utwórz kod. Kod ważny 120 sekund, jednorazowy. Nowy kod unieważnia poprzedni. Zamknięcie okna tylko ukrywa kod. Aby go natychmiast wyłączyć, wybierz Unieważnij kod.
4. Na telefonie wybierz Sparuj telefon • skanuj QR. Zezwól na aparat, zeskanuj kod ze swojego panelu i zweryfikuj adres przed potwierdzeniem. Wybierz Dashboard • synchronizacja. Sprawdź wpis na liście w HA. Dla kolejnego telefonu wygeneruj nowy kod.
5. Sparowany telefon ma dostęp do wspólnej bazy, MCP, pytań Gemini i funkcji głosowych. Odłącz w HA cofa dostęp przy następnym żądaniu. Usunięcie ustawień na samym telefonie nie cofa klucza po stronie serwera. Usuń nieużywane wpisy, także po ponownym parowaniu. Po odtworzeniu starej kopii HA sprawdź listę urządzeń.
6. Przy korzystaniu tylko z QR możesz pozostawić phone_token pusty. Jeśli był ustawiony i stare telefony nie korzystają już z niego, wyczyść go w konfiguracji i uruchom dodatek ponownie. Cofnięcie tokenu QR nie blokuje wspólnego tokenu ręcznego.

## Aktualizacja

Wykonaj kopię dodatku. W sklepie aplikacji HA wybierz ⋮ → Sprawdź aktualizacje. Na karcie JARVIS Server wybierz Aktualizuj. Pozostaw tę samą instalację i jej /data/jarvis.db. W razie problemu przywróć kopię. Po aktualizacji odśwież panel. Widok wypełnia obszar Ingress. Pełny ekran zależy od uprawnień przeglądarki do iframe. Na komputerze możesz użyć F11.

Panel działa bez Gemini. Wszystkie osoby z dostępem do niego mają pełny dostęp do wpisów. Pusta kwota oznacza wydarzenie. Zapis i zmiana statusu trafiają do wspólnej bazy. Widoczny panel pobiera zmiany co 20 sekund. Bez połączenia nie można zapisywać. Kwota obejmuje wszystkie otwarte wpisy z kwotą, bez prognoz i automatycznego naliczania kolejnych rat.

## Gemini i MCP

- W konfiguracji dodatku wprowadź gemini_key z Google AI Studio. Wybierz dostępny model obsługujący generateContent i audio WAV. Zapisz i uruchom ponownie. Przycisk Zapytaj wysyła pytanie do Google. Google może naliczyć opłaty. Nie wpisuj sekretów. Dane z tabeli SQLite nie są automatycznie dołączane.
- W HA dodaj integrację Model Context Protocol Server. Udostępnij tylko wybrane encje asystentom głosowym. Kliknij Odczytaj MCP. Bez mcp_token Jarvis próbuje odczytu przez proxy Supervisora. Jeśli żądanie zostanie odrzucone, ustaw mcp_token na długoterminowy token dedykowanego użytkownika HA bez uprawnień administratora oraz mcp_url na adres swojej instalacji zakończony /api/mcp/assist. Preferuj zaufany HTTPS. Domyślne http://homeassistant:8123/api/mcp/assist dotyczy wewnętrznej sieci HA OS, w której token jest przesyłany bez szyfrowania. Nie wysyłaj go do obcego serwera.
- Jarvis odczytuje zasób homeassistant://assist/context-snapshot. Widzą go osoby z dostępem do panelu i tokenu telefonu. Zaznaczenie pola przy pytaniu dołącza do Gemini bieżący odczyt, maksymalnie 16 000 znaków, tylko na jedno pytanie.
- Stan domu i Android Auto korzystają z REST. Ustaw lamp na light.twoja_lampa i temperature na sensor.twoj_czujnik w °C. Pozostaw allow_light wyłączone na czas testów. Włączenie pozwala sterować wskazaną lampą głosem bez dodatkowego potwierdzenia. Rozpoznanie może być błędne. Nie przypisuj urządzeń związanych z bezpieczeństwem. Nagranie do 8 sekund jest przekazywane do Gemini.

## Android 1.0 i 1.1 • połączenie ręczne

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

## Katalog opłat

W panelu HA wybierz **Opłaty • import** i wczytaj CSV w UTF-8 (do 100 kB i 200 pozycji). Wymagany nagłówek

```
Nazwa;Odpowiada;Cykl;Ostatnia kwota;Rodzaj kwoty;Sprzedawca;Wystawca;Podstawa;Ważne do;Uwagi;Terminy odczytu
```

Wypełnij nazwę, osobę i cykl (miesięcznie, kwartalnie, półrocznie lub rocznie). Kwota w zł bez symbolu waluty. Daty w formacie RRRR-MM-DD, odczyty oddziel przecinkami. Sprawdź podgląd przed zatwierdzeniem. Powtórzone nazwy są pomijane bez aktualizacji danych. Daty tworzą jednorazowe wydarzenia w synchronizowanym kalendarzu. Katalog jest dostępny tylko w panelu HA. Cykl ma charakter informacyjny. Wybierz **Dodaj płatność**, sprawdź kwotę i wpisz termin.

## Finanse 1.3

Po wykonaniu kopii zapasowej zaktualizuj dodatek, następnie aplikację. W **Opłaty • import** przy zapisanej pozycji użyj **Ustaw cykl** albo wybierz **Nowy cykl** w panelu. Wskaż datę pierwszego rachunku od bieżącego miesiąca i kwotę. Sam import nie aktywuje cykli.

Serwer sprawdza harmonogram co 15 minut i przy synchronizacji. Obowiązuje czas polski. W miesiącu wystawienia powstaje jeden rachunek na nazwę, również po przerwie w działaniu. Dzień 31 przesuwa się w krótszym miesiącu na ostatni dzień. Ręczny rachunek o tej samej nazwie w danym miesiącu zastępuje plan. Edycja i wstrzymanie dotyczą przyszłych wpisów. Wznowienie wymaga potwierdzenia daty.

Prognoza sumuje planowane kwoty i niezapłacone wpisy na kolejny miesiąc. Kwoty zmienne są szacunkowe. Przy zapłacie potwierdź płatnika, datę i kwotę. Wybrany miesiąc określa też rok raportu. Wspólne wydatki pozostają osobno. Starsze wpisy bez daty można uzupełnić przez **Zamknięte wpisy → Koryguj**.

## Przypomnienia 1.4

1. Sparuj każde urządzenie osobnym kodem QR. Dotychczasowe parowanie QR pozostaje ważne. Wspólny token ręczny nie identyfikuje odbiorcy.
2. Na telefonie włącz **Powiadomienia • włącz i przetestuj** i zezwól na powiadomienia.
3. W panelu HA wybierz **Przypomnienia**. Dodaj osobną regułę dla każdej potrzebnej kategorii. Zaznacz telefony i zapisz. Początkowo lista reguł jest pusta. Nowe urządzenia trzeba dopisać do reguł.
4. Dla płatności, urodzin i wydarzeń wpisz dni wyprzedzenia od 0 do 31, np. 7, 1, 0. Zaległości są przypominane od dnia po terminie co wybraną liczbę dni do oznaczenia wpłaty. Nazwa opcjonalnie zawęża regułę do konkretnej pozycji. Na dany telefon trafia jedno przypomnienie dziennie o danej nazwie, rodzaju i terminie.
5. Przy dodawaniu wydarzenia zaznacz **Urodziny co roku**. Można też oznaczyć istniejące otwarte wydarzenie. Po upływie daty termin przesuwa się na kolejny rok. Dla 29 lutego w roku zwykłym obowiązuje 28 lutego.

Reguły działają według czasu polskiego. Android planuje sprawdzenie /sync co około 15 minut przy dostępie do sieci. System może opóźniać sprawdzanie. Po całym dniu offline przypomnienia za miniony dzień nie są odtwarzane. Otwarcie powiadomienia prowadzi do dashboardu. Test ręczny sprawdza aktualne przypomnienia, także gdy lista jest pusta. Wybór odbiorców dotyczy powiadomień. Sparowane urządzenia nadal mają dostęp do wspólnego kalendarza.

## Skanowanie dokumentów 1.5

Zaktualizuj dodatek i APK. Użyj panelu HA albo telefonu sparowanego kodem QR. Do analizy potrzebny jest gemini_key i model dostępny na Twoim koncie Gemini obsługujący obrazy oraz odpowiedzi JSON. Analiza korzysta z istniejącego /sync i może zużywać płatny limit Gemini.

1. Wybierz **Skanuj dokument** w HA lub **Skanuj fakturę lub pismo** na telefonie. Zrób zdjęcie albo wskaż plik JPG lub PNG do 30 MB. Przygotuj jedną stronę na raz i zasłoń zbędne dane.
2. Sprawdź podgląd. **Wyślij do Gemini i odczytaj** przekazuje całe przeskalowane zdjęcie przez serwer do Google. Analiza nie zapisuje zdjęcia w bazie i nie uruchamia sterowania domem. **Wpisz ręcznie** pozwala pominąć Google.
3. Dla każdej propozycji osobno sprawdź nazwę, datę, kwotę PLN i osobę odpowiedzialną. Odczyt może być błędny. Brakujący termin trzeba uzupełnić. Wydarzenia w kalendarzu są całodniowe. Uwagę z godziną w razie potrzeby przepisz do nazwy.
4. Opcjonalnie zaznacz **Zapisz zdjęcie przy wpisie w bazie HA**. Dopiero **Zapisz** dodaje daną pozycję. Jeśli ten sam obraz zapiszesz przy dwóch wpisach, każdy będzie miał własną kopię.
5. Przy wpisie wybierz **Zdjęcie**, aby wyświetlić lub usunąć załącznik. Usunięcie zachowuje wpis. Wcześniejsze kopie zapasowe mogą zawierać zdjęcie. Dostęp do zdjęć mają użytkownicy panelu HA oraz wszystkie telefony sparowane przez QR. Wybór odbiorców przypomnień nie ogranicza dostępu do dokumentów.

## Faktury 1.6

W panelu HA lub aplikacji sparowanej przez QR wybierz **Wybierz PDF**. Obsługiwany jest jeden PDF bez hasła do 5 MB i 20 stron. Serwer domowy tworzy podgląd, a po wyborze analizy wysyła wszystkie strony do Gemini. Potrzebny jest model z obsługą PDF i JSON. Przed wysłaniem sprawdź, czy dokument nie zawiera zbędnych danych. Zaznaczenie opcji załącznika zapisze oryginalny PDF w bazie. Dostęp mają wszyscy użytkownicy panelu i sparowane telefony.

Po wybraniu propozycji opłaty sprawdź termin płatności. Dla zdjęć i PDF JARVIS szuka aktywnych harmonogramów w miesiącu tego terminu. Porównuje nazwę, sprzedawcę lub wystawcę z katalogu, kwotę i termin. Przy wyraźnej zgodności wybiera cykl, przy niepewnej poprosi o decyzję. Możesz wskazać inny cykl albo osobną opłatę. Powiązanie zachowuje nazwę i osobę z istniejącego rachunku. Aktualizacja dotyczy jednego miesiąca. Kwota bazowa cyklu pozostaje bez zmian.

Przy zapisie JARVIS sprawdza oznaczenia pliku i propozycji oraz skrót numeru faktury ze sprzedawcą, jeśli są dostępne. Skróty zostają w bazie również po usunięciu załącznika. Mechanizm nie rozpozna każdej kopii, np. ponownego zdjęcia bez numeru faktury. Sprawdź propozycję szczególnie przy przesunięciu terminu na sąsiedni miesiąc. Dla cyklu przypadającego w przyszłości powstanie jeden wpis, który serwer uwzględni przy generowaniu rachunków. Opłacone wpisy oraz wcześniejsze załączniki są chronione przed nadpisaniem.

## Dom i nawigacja 1.8

Pasek na dole przełącza pięć widoków. Dom pokazuje do sześciu automatycznie dobranych odczytów, najbliższe otwarte wpisy oraz skróty. Opłaty zawierają pełną listę otwartych rachunków. Kalendarz filtruje wpisy według terminu. W Raportach znajdziesz historię, prognozę i harmonogramy.

W panelu dodatku w HA otwórz **Ustawienia → Encje w Stanie domu i fotowoltaice**. Wyszukaj czujniki po nazwie lub identyfikatorze i wybierz do 12. Pusta lista przywraca automat. Ustawienie jest wspólne dla panelu i telefonów sparowanych kodem QR. Dostęp do całej listy obsługiwanych encji i jej konfiguracji ma wyłącznie panel HA.

Serwer odczytuje stany przez API Home Assistanta. Nie wymaga Gemini ani MCP. Stan domu odświeża się co 30 sekund na widocznym ekranie Dom. Godzina pokazuje pobranie danych z HA, nie czas pomiaru czujnika. Ostrzeżenia pojawiają się także dla nieprzypiętych urządzeń, m.in. dla aktywnych czujników dymu, gazu, czadu, wilgoci, otwarcia i baterii do 15%. To informacja na dashboardzie. Funkcja nie wysyła powiadomień alarmowych na telefon.

## Dom 1.9

W panelu HA wybierz **Ustawienia → Encje w Stanie domu i fotowoltaice → Temperatura i fotowoltaika**. Przypisz temperaturę wewnętrzną i zewnętrzną (°C lub °F), aktualną moc produkcji PV (W lub kW) oraz produkcję dzienną (Wh lub kWh). Dla ostatniego pola wybierz licznik resetowany codziennie. Ustawienia są wspólne dla sparowanych urządzeń. Bez wyboru pierwsza temperatura korzysta z konfiguracji temperature. Pozostałe wartości wymagają przypisania. Temperatura i fotowoltaika bez przypisanego czujnika są ukryte na ekranie Dom. Wykres odczytuje dzisiejszą historię czujnika mocy z HA w strefie Europe/Warsaw, z pamięcią podręczną do trzech minut. Wymaga rejestrowania historii i co najmniej dwóch punktów w różnych minutach. Brak odczytu nie oznacza zerowej produkcji.

Kafelek światła ma przycisk tylko dla lampy skonfigurowanej w lamp, gdy allow_light jest włączone. Motyw zmienisz w Ustawieniach. Wybór pozostaje na danym urządzeniu. Skrót Ctrl+K lub Cmd+K otwiera pole asystenta. Dolny pasek zachowuje wszystkie pięć zakładek.

## Gmina Dąbrowa 1.10

Funkcja dotyczy Gminy Dąbrowa w województwie opolskim. W konfiguracji dodatku ustaw **gmina_rejon** na numer swojego rejonu odbioru odpadów (1–9) i uruchom dodatek ponownie. Numer znajdziesz na https://gminadabrowa.pl/6875/harmonogram-odbioru.html. Wartość brak wyłącza funkcję i połączenia ze stroną gminy.

Serwer pobiera harmonogram co 6 godzin, a ostrzeżenia co 30 minut. Nie wysyła danych domu. Strona gminy podaje dla każdej frakcji najbliższy i następny termin, dlatego kalendarz nie pokazuje całego roku. Przy braku połączenia widoczne są ostatnie pobrane terminy, a po 48 godzinach informacja, że mogą być nieaktualne. Zmiana strony gminy może przerwać odczyt.

Aby dostać powiadomienie, w **Przypomnienia** dodaj regułę **Odpady**, np. 1 dzień przed, od godziny 18:00. Nazwa frakcji opcjonalnie zawęża regułę. Ostrzeżenia gminy są tylko informacją na ekranie Dom i nie wysyłają powiadomień. Nie zastępują Alertu RCB ani numeru 112.

Zaznaczenie pola udostępniania przy pytaniu do Gemini dołącza także terminy odpadów, numer rejonu i ostrzeżenia.

## Edytor ekranu Dom 1.12

W panelu HA wybierz **Dostosuj** na ekranie Dom albo **Ustawienia → Układ ekranu Dom**.

- **Układ:** strzałkami zmień kolejność i kolumnę, przyciskiem Ukryj schowaj okienko. Dotyczy to też wbudowanych sekcji: Podsumowanie, Stan domu, Gmina, Fotowoltaika, Opłaty i Wydarzenia.
- **Dodaj okienko:** gotowe zestawy same wyszukują pasujące czujniki. Puste okienko pozwala wybrać encje ręcznie.
- **Szablony:** Lista, Duże wartości, Pomieszczenie (pierwsza encja jest główna), Wskaźnik, Paski i Wykres (6 godzin, 24 godziny, 3 lub 7 dni). Szablon można zmienić w każdej chwili bez utraty wybranych encji.
- **Encja:** rozwiń jej nazwę, aby ustawić własną nazwę, miejsca po przecinku, progi ostrzeżeń oraz skalę wskaźnika i paska. Próg zmienia kolor na ekranie i nie wysyła powiadomienia.

Okienko mieści 12 encji, a wykres 6. Można mieć do 30 okienek razem z wbudowanymi. Układ jest wspólny dla panelu i telefonów sparowanych kodem QR, a zmienia się go tylko w panelu HA. Encje dodane do okienek, na przykład obecność domowników, widzą wszystkie sparowane telefony. Wykres wymaga rejestrowania historii encji w HA. Sterować można nadal tylko lampą wskazaną w konfiguracji.

## 1.13.0

Dom → Wszystkie encje HA pobiera po 50 wyników z API stanów. Filtruj po domenie, nazwie lub ID. Limit 12 dotyczy pojedynczego okienka. Sparowane przez QR telefony widzą również osoby i lokalizatory. Nie umieszczaj sekretów w nazwach ani stanach czujników. Wartości text i input_text są ukryte. Zmiana nie rozszerza dostępu MCP ani możliwości sterowania.

W czacie wpisz „encja sensor.temperatura_salon”, podstawiając właściwe ID. Głosowo powiedz „Odczytaj encję” oraz nazwę. Gemini rozpoznaje nagranie, a dopasowanie i odczyt odbywają się na serwerze domowym. W Ustawieniach przycisk Styl przełącza między wariantem klasycznym a Luną lokalnie na urządzeniu.

## 2.0.0 • Pierwsze uruchomienie

1. Wykonaj kopię zapasową dodatku. Upewnij się, że tylko osoby zaufane mają dostęp do panelu HA. Osoba zarządzająca profilem w panelu może przypisać do niego inny telefon i w ten sposób uzyskać dostęp do jego notatek.
2. W HA wybierz preferowanego asystenta Ai z polskim STT. Udostępnij wyłącznie urządzenia, na których sterowanie się zgadzasz. Polecenia działają z kontekstem dodatku. Nie udostępniaj zamków, alarmów ani bram, jeśli wymagają osobnego potwierdzenia. JARVIS nie dodaje autoryzacji głosowej.
3. Ustawienia JARVIS → Telefony • QR. Dotychczasowe telefony QR pozostają na liście. Sam ręcznie ustawiony phone_token nie daje dostępu do nowych funkcji. Następnie w Domownicy dodaj profile i przypisz każdemu telefon. Sprawdź identyfikatory urządzeń. Zezwól na Ai wybranym profilom. Profile rozdzielają notatki, nie rozdzielają dotychczasowych rodzinnych danych, finansów i katalogu encji.
4. Na Androidzie otwórz Dom. Dotknij rdzenia lub Mów, zezwól na mikrofon. Powiedz „Jaka jest temperatura w salonie?”. Po odczycie możesz przetestować światło. Naciśnięcie Przerwij nie cofa polecenia już przesłanego. Gdy zabraknie odpowiedzi, sprawdź stan urządzenia przed kolejną próbą.
5. „Zapamiętaj: filtr jest w garażu”, „Znajdź w notatkach filtr”, „Zapamiętaj dla rodziny: wyjazd o ósmej”, „Dodaj do zakupów mleko i chleb”, „Co mamy kupić?”, „Kupiłam mleko”. Te same komendy działają w czacie telefonu bez zaznaczenia udostępniania kontekstu MCP. Lista odświeża się co 10 sekund przy otwartym oknie. Wyszukiwanie słów zwraca do trzech ostatnich dopasowań. Pamięć i lista są w SQLite dodatku. Nie są synchronizowane z encjami todo.
6. Głos na telefonie i w Android Auto korzysta z /voice. Rozpoznawanie (STT) odbywa się w preferowanym Assist. Skonfigurowany Google AI STT otrzymuje także dyktowane notatki. Rozpoznane polecenia pamięci i zakupów obsługuje dodatek. Pozostałe wypowiedzi uprawnionych osób trafiają do Assist. W razie błędnego rozpoznania słów również treść dyktowana może trafić do agenta. Do prywatnych wpisów bez chmurowego STT użyj formularza Pamięć. Odpowiedź czyta syntezator Androida. Polecenia są jednorazowe.

## 2.1.0 • Mój ekran Dom

Zaktualizuj aplikację i serwer. Na telefonie sparowanym kodem QR dotknij ołówka obok Dodaj albo otwórz Ustawienia → Edytuj ekran Dom na telefonie. Strzałki zmieniają kolejność, Ukryj i Pokaż zmieniają widoczność na ekranie Dom. Wybierz Dodaj okienko, szablon i encje. Wykresy korzystają z historii po zapisaniu. Zapisz układ, aby zachować zmiany dla tego sparowania. Pozostałe telefony i panel HA pozostaną bez zmian.

Przed pierwszym zapisem telefon korzysta ze wspólnego układu. Użyj wspólnego układu HA na dole edytora usuwa własną wersję i wznawia synchronizację. Ponowne parowanie jako nowy telefon zaczyna od układu HA. Edytor dotyczy sekcji i okienek, bez zmiany dolnej nawigacji, nagłówka i przycisków asystenta. Nie ukrywa danych przed użytkownikiem.

### JARVIS 2.2 na sparowanym telefonie

Otwórz ołówek obok „Dodaj”. Przytrzymaj uchwyt z kropkami i przesuń sekcję lub użyj strzałek. Dotknij opisu szerokości, aby przełączyć między całą a połową szerokości. Na dole edytora zmienisz kolejność i widoczność zakładek. Dom i Ustawienia są obowiązkowe, łącznie można wybrać do pięciu pozycji. Wybierz „Zapisz układ”.

W „Dodaj” wybierz opłatę, podaj pierwszy termin od bieżącego miesiąca i kwotę. W polu „Powtarzaj” wybierz cykl co 1, 3, 6 lub 12 miesięcy. Jeśli w miesiącu brakuje danego dnia, termin przypada na ostatni dzień miesiąca. Opłacenie jednej raty nie kończy cyklu.

Na Androidzie zaznacz przypomnienia i zezwól na powiadomienia. Telefon sprawdza termin od godziny 8 czasu polskiego na 3 dni i dzień przed terminem, w dniu płatności i codziennie po terminie do opłacenia. Harmonogram Androida i brak połączenia mogą opóźnić dostarczenie. Na pozostałych urządzeniach skonfiguruj przypomnienia osobno.

### 2.4 • Rozmowa ciągła na telefonie

Na sparowanym telefonie w zakładce Dom zaznacz „Rozmowa ciągła” i naciśnij „Rozmawiaj z JARVIS”. Po odpowiedzi poczekaj na „Słucham”. Powiedz „Dodaj do zakupów mleko”, następnie „I jeszcze chleb”. Po „Zapisz notatkę, basen” możesz powiedzieć „Dopisz do niej, we wtorek”. Assist dostaje identyfikator rozmowy do kolejnych pytań. Interpretacja kontekstu zależy od wybranego agenta. Wymagany jest profil z Ai do sterowania domem i działający polski głos Androida.

Zakończ przyciskiem, słowami „Koniec rozmowy”, ciszą przez około 8 sekund lub opuszczając aplikację. Przerwanie nie cofa wysłanych poleceń. Nowa rozmowa zaczyna się bez poprzedniego kontekstu. Serwer przechowuje krótkotrwałe identyfikatory kontynuacji powiązane z telefonem i profilem. Wygasają po 150 sekundach i są sprzątane przy kolejnej rozmowie. Notatki i zakupy pozostają zapisane. Od 2.4.1 w Android Auto można wybrać rozmowę ciągłą lub pojedyncze polecenie.

W Zakupach podaj dowolny sklep lub zostaw pole puste. Filtr „Bez sklepu” obejmuje także wcześniejsze wpisy. Możesz powiedzieć „Dodaj mleko do Lidla”, „I jeszcze masło”, „Co kupić w Lidlu?”, „Kupiłem mleko w Lidlu”. Dla własnych nazw użyj „Dodaj do zakupów chleb w sklepie Pod Dębem”. Gdy produkt znajduje się w kilku sklepach, podaj sklep przy odhaczaniu głosem.

### 2.4.2 • Wspólne zakupy

Lista „Do kupienia” obejmuje aktywne produkty i braki ze wszystkich sklepów. Gdy nie ma produktu, wybierz „Nie było”. Drugi domownik zobaczy brak i może go kupić gdzie indziej. Zaznaczenie pola oznacza zakup. „Wstrzymaj” wyłącza potrzebę bez usuwania. Wejdź w „Wstrzymane” i kliknij „Przywróć”, by znów była aktywna. Otwarta lista odświeża się co 10 sekund przy połączeniu z serwerem. Przy sprzecznych zmianach aplikacja pokazuje aktualny stan. Zaktualizuj oba telefony.

Polecenia „Nie było masła i mleka”, „Czego zabrakło?”, „Co jeszcze trzeba kupić?”, „Kupiłem masło i mleko”. Przy jednakowych produktach w różnych sklepach podaj sklep z listy.

## 2.5.0 · Rekuperacja WANAS Cloud (eksperymentalna)

Zrób kopię dodatku i zaktualizuj JARVIS Server. W konfiguracji włącz
`wanas_enabled`, wpisz `wanas_email` i `wanas_password` do evoNET Cloud.
Pole `wanas_serial` zostaw puste dla jednej instalacji. Przy kilku wpisz
numer seryjny modułu internetowego jako tekst. Zapisz i zrestartuj dodatek.
Nie publikuj danych logowania ani kopii opcji. Użyj spersonalizowanego dostępu
QR w aplikacji 2.5.0. Wszystkie sparowane telefony mają dostęp do odczytów.

Dom → Stan domu → Rekuperacja. Odkrywanie profilu i odczyty trwają w tle.
Odświeżanie panelu pobiera pamięć serwera, bez ponownego logowania. Po 150 s
bez odczytu parametr jest archiwalny. Sesja odnawia się co 45 min.
W razie błędu logowania, wyboru instalacji lub profilu sprawdź opcje
i ponownie uruchom dodatek. Wyłączenie integracji wymaga restartu.
Brak dodatkowych portów i lokalnego brokera MQTT.

Nieoficjalny klient econet-api-client 1.0.7. Wymaga Internetu, konta bez
dodatkowego wyzwania MFA i zgodnego profilu. Pokazywane są rozpoznane
liczbowe odczyty techniczne z polskimi etykietami. Kody trybów pozostają
liczbami, porównaj je z aplikacją producenta. Brak zapisu do urządzenia,
aktualizacji firmware, osobnych encji HA i sterowania głosem.
