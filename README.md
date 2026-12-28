# JARVIS Server • Home Assistant OS

[Dodaj repozytorium do Home Assistanta](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FDamiankol%2Fjarvis-server)

W Home Assistant wybierz Ustawienia → Aplikacje → Zainstaluj aplikację → ⋮ → Repozytoria. Dodaj https://github.com/Damiankol/jarvis-server i zainstaluj JARVIS Server. Włącz autostart, uruchom i otwórz interfejs WWW. Budowa obrazu odbywa się lokalnie i wymaga internetu.

[Konfiguracja](jarvis/DOCS.md) · [Historia zmian](jarvis/CHANGELOG.md)

Przed aktualizacją wykonaj kopię zapasową. Nowe wersje pojawiają się po zwiększeniu pola version w jarvis/config.yaml w domyślnej gałęzi i odświeżeniu sklepu. Wersja lokalna i wersja z repozytorium mają osobne katalogi danych. Nie usuwaj istniejącej instalacji lokalnej przed przeniesieniem i sprawdzeniem danych.

Do repozytorium nie dodawaj danych użytkowników, kopii zapasowych ani sekretów. Ustawienia wprowadź w panelu aplikacji HA.
