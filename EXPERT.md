# BARNET – EXPERT

W katalogu instalacji na gałęzi deploy/loopback wykonaj `sudo git pull --ff-only && sudo bash update-expert.sh`.
Skrypt przebudowuje aplikację i uruchamia czytnik pamięci. Przerwie aktywną rozmowę, więc poczekaj na jej zakończenie.
Pozostawia istniejący wolumen danych i nie zmienia konfiguracji Cognee. Wymaga działającego kontenera
barnet-auth-proxy. Dla instalacji bez pamięci wystarczy zwykła aktualizacja compose.local.yaml.
Przy kolejnych aktualizacjach z pamięcią używaj skryptu, aby zachować gniazdo i odtworzyć czytnik po zmianie proxy.

## Użycie

Po odświeżeniu strony wybierz nową radę i zestaw BARNET – EXPERT.
W panelu WWW funkcję włącza dokładny skład modeli, niezależnie od nazwy zestawu.
Wybierz pełną dyskusję, tryb swobodny, jedną rundę. Pasek EXPERT powinien być widoczny przed wysłaniem.
Skład obejmuje anthropic/claude-sonnet-5.6, google/gemini-4-neon i moonshotai/kimi-k3.2-flash.
Moderator to anthropic/claude-opus-5.6. Dodatkowy krytyk google/gemini-4-carbon ocenia anonimowe odpowiedzi
i głosuje w etapie 2. Jego udział i koszty widać w ocenach i podziale kosztów.
Przy komplecie odpowiedzi plan obejmuje osiem wywołań modeli. Powtórzenia dostawcy mogą zwiększyć liczbę żądań.
Tytuł powstaje lokalnie. Pojedyncza odpowiedź pozostaje bez rankingu i syntezy.
Limity zależą od aktywnego klucza OpenRouter. Zestaw nie ma własnego budżetu.

## Dokumentacja i prywatność

Aplikacja pobiera strony z zamkniętej listy producentów dla CCR2216, EdgeRouter Infinity oraz BIRD.
Dla pozostałych tematów wprowadź publiczną frazę w sekcji źródeł. DDGS dostaje tylko tę frazę.
Wyniki wyszukiwarki są skrótami, a nie potwierdzeniem w dokumentacji. Strony dynamiczne,
przekierowania i błędy sieci mogą ograniczyć dostępność treści. Dopasowanie cytatu w podsumowaniu
sprawdza obecność tekstu w pobranym materiale. Nie rozstrzyga jego znaczenia ani aktualności.
Oznaczenia braku cytatu są heurystyczne. Sprawdzaj linki i parametry przed podjęciem decyzji.

Czytnik współdzieli przestrzeń sieciową lokalnego proxy i używa domyślnie http://127.0.0.1:8080/mcp
(Streamable HTTP). Adres ścieżki można zmienić w .env przez BRAIN_LOCAL_MCP w ramach tego samego hosta i portu.
Nie publikuj portu MCP. Czytnik udostępnia tylko recall CHUNKS przez gniazdo uniksowe.
Otwórz panel przez http://127.0.0.1:8010 lub http://localhost:8010. Wybierz zbiór i podgląd.
Usuń identyfikatory klientów, hasła i inne poufne informacje przed wstawieniem fragmentu do pytania.
Po wysłaniu pytanie i wstawiony tekst trafią do historii oraz zewnętrznych modeli.
Podgląd sam nie jest przekazywany do rady. Nie korzystaj z niezaufanych współdzielonych profili przeglądarki.
