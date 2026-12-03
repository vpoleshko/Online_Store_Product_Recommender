# Dokumentacja projektu: sekcje z karty pracy (26.11)

Zespół Smoki: Antoni Przyłuski (31129), Volodymyr Poleshko (31078), Arsenii Voron (31818).
Temat: System rekomendacji produktów w sklepie internetowym.

Wszystkie liczby poniżej pochodzą z plików w repozytorium: `models/ranker_metrics.json`,
`docs/pomiary/uczciwosc_wynik.json` i `docs/pomiary/latency_wynik.json`. Kod projektu nie był zmieniany.

## 5. Ewaluacja

### Zadanie ewaluacji

Losowe 30–70% ostatniego zamówienia klienta (Instacart, `order_products__train.csv`) jest „koszykiem”,
a pozostałe produkty są ukryte i system ma je odgadnąć. Miara główna: Precision@5.
Punkt odniesienia: najpopularniejsze produkty (ten sam ranking dla każdego koszyka).

### Odpowiedzi A1–A5

| Pytanie | Odpowiedź | Dowód |
|---|---|---|
| A1. Wynik obok punktu odniesienia | **TAK** | Precision@5: nasz system **0,0813**, punkt odniesienia (popularne produkty) **0,0603**, te same 3000 koszyków testowych. Dodatkowo NDCG@5: 0,166 i 0,122. Policzone w `scripts/train_ranker.py` (funkcja `metrics`), zapisane w `models/ranker_metrics.json`, przeliczone ponownie w `docs/pomiary/uczciwosc_wynik.json` (`test/hybrid`, `test/popular`) |
| A2. Weryfikacja od zera (nowy Colab, kroki z README) | **NIE** | Kroków README nie da się wykonać w Colabie bez przeróbek, więc nie próbowaliśmy: README wymaga Dockera i PostgreSQL z rozszerzeniem pgvector, których Colab nie uruchamia, oraz pobrania ok. 1 GB danych i ok. 10 minut liczenia embeddingów na CPU. Nie wiemy, czy po przeróbkach (np. instalacja PostgreSQL bez Dockera) wszystko by przeszło. Sprawdziliśmy tylko lokalnie (WSL + Docker): `docs/pomiary/uczciwosc.py` odtworzył zapisany wynik testowy co do cyfry (`reproduces_saved_test_precision@5`: 0,08127 i 0,08127) |
| A3. Test użyty raz | **TAK dla rankera, NIE dla dwóch dodatków** | Hiperparametry rankera są stałe w kodzie (`train_ranker.py`, linie 138–148), liczbę drzew wybrał early stopping na zbiorze walidacyjnym (linie 149–153, najlepsza iteracja 67), zbiór testowy użyto raz do tabeli końcowej (linie 156–166). **NIE:** waga RRF 0,3 w punkcie odniesienia „KNN + embeddingi” została ustawiona ręcznie, a reguły różnorodności w wyświetlanej liście (maks. 3 produkty z alejki, pominięcie niemal duplikatów) sprawdzaliśmy na osobnej próbce 1500 koszyków (ziarno 777), losowanej z tej samej puli, więc pojedyncze koszyki mogły się powtórzyć. Żaden z tych dwóch elementów nie wchodzi do liczby 0,081 |
| A4. Brak wycieku danych | **TAK** | (1) Wspólne zamówienia train/val/test: **0**, wspólni użytkownicy: **0**, identyczne koszyki: **0** (`uczciwosc_wynik.json`, sekcja `leakage`). Wszystkie 17 000 zamówień ma `eval_set = train`, a KNN uczy się wyłącznie na zamówieniach `prior`. (2) `.fit(`: KNN `ItemKNN().fit(train_csv, history_users=[])` (`train_ranker.py:111`) tylko na zamówieniach `prior`; ranker `LGBMRanker.fit(...)` (`train_ranker.py:149`) tylko na zbiorze uczącym, walidacja jako `eval_set`; nie ma skalowania ani słownika; embeddingi (bge-small) są gotowe, bez dostrajania; popularność liczona z `train.csv` (`prior`) |
| A5. Błąd uczący a testowy | **brak zapamiętywania** | Precision@5 na koszykach uczących **0,0849**, na testowych **0,0813** (NDCG@5: 0,180 i 0,166). Różnica 0,004. Punkt odniesienia: 0,0585 i 0,0603. Koszyki uczące: pierwsze 3000 z 12 000, te same koszyki i te same „koszyki klienta” co w uczeniu |

### Czy wynik to przypadek

Różnica Precision@5 między naszym systemem a punktem odniesienia: **+0,0209**, przedział ufności 95%
(bootstrap po koszykach, 2000 losowań): **0,0173 – 0,0246**. Przedział nie zawiera zera.
Wynik policzono dla jednego ziarna podziału (42), więc zmienności między ziarnami nie znamy (sekcja 7).

### Weryfikacja i walidacja

- **Weryfikacja** (czy zbudowaliśmy system zgodnie z kartą tematu): częściowo. Karta tematu zakładała item-based KNN
  z progiem Precision@5 ≥ 10% na zbiorze Retailrocket. Zmieniliśmy zbiór na Instacart i zadanie na uzupełnianie koszyka,
  a KNN rozbudowaliśmy do hybrydy z rankerem LightGBM. Próg 10% nie został osiągnięty (0,081 na nowym zadaniu).
- **Walidacja** (czy system jest lepszy od punktu odniesienia na danych, których nie widział): tak, 0,081 wobec 0,060 na 3000 koszykach testowych.

### Zdanie podsumowujące

Nasz wynik jest uczciwy, bo koszyki testowe nie mają wspólnych zamówień, użytkowników ani identycznych koszyków
z danymi uczącymi, KNN uczył się tylko na wcześniejszych zamówieniach, parametry rankera wybraliśmy na zbiorze
walidacyjnym, a wynik testowy (0,081) jest bliski uczącemu (0,085) i przewyższa punkt odniesienia z przedziałem ufności 0,017–0,025.
Nie wiemy tego na pewno w dwóch punktach: nie powtórzyliśmy całej procedury w czystym środowisku, bo Colab nie obsłuży wymaganego Dockera i PostgreSQL (A2), i policzyliśmy tylko jedno ziarno podziału.

## 6. Wymagania niefunkcjonalne

**Wymaganie:** czas pełnej odpowiedzi systemu na koszyk (`POST /api/recommend`: kandydaci z KNN, embeddingów i przepisów, ranking LightGBM, przepisy).

**Wynik:** mediana **46,8 ms** (p95 77,6 ms, maksimum 93,0 ms). Dodatkowo wyszukiwanie produktów: mediana 29,2 ms (p95 48,9 ms).

**Warunki:** laptop, CPU (bez GPU), PostgreSQL 16 z pgvector w Dockerze, serwer FastAPI (uvicorn) w WSL, 48 zapytań (8 różnych koszyków po 6 razy,
k = 10) po rozgrzewce, pomiar po stronie klienta na `127.0.0.1`. Skrypt: `docs/pomiary/latency.py`, wynik: `docs/pomiary/latency_wynik.json`.
Start serwera trwa ok. minuty (KNN uczy się przy starcie; orientacyjnie, nie mierzone skryptem).

## 7. Ograniczenia

Każde „NIE” i „NIE WIEMY” z zadania A oraz ograniczenia systemu:

1. **A2, NIE:** kroków README nie da się wykonać w Colabie bez przeróbek (wymagany Docker i PostgreSQL z pgvector), więc weryfikacji od zera w Colabie nie wykonano. Nie wiemy, czy po przeróbkach wszystko by przeszło. `scripts/setup_all.sh` nie był uruchamiany od zera na czystej maszynie.
2. **A3, NIE:** waga RRF 0,3 (punkt odniesienia „KNN + embeddingi”) została ustawiona ręcznie, a reguły różnorodności były sprawdzane na osobnej próbce z tej samej puli koszyków. Nie wpływa to na wynik 0,081.
3. **Próg z karty tematu, NIE osiągnięty:** Precision@5 = 0,081, a karta wymagała ≥ 10%. Próg był ustalony dla innego zadania i zbioru (Retailrocket).
4. **`Karta-tematu.md` jest nieaktualna:** opisuje Retailrocket i wstępne wyniki z tamtego zbioru. Aktualny opis jest w `README.md` i w tej dokumentacji.
5. **Wyniki w `sprints.txt` nie są porównywalne:** KNN 20,71% (5000 użytkowników, historia użytkownika, 5.11–19.11) dotyczy innego zadania niż 0,069 (uzupełnianie koszyka). Nie porównujemy ich ze sobą.
6. **NIE WIEMY:** zmienność wyniku między ziarnami podziału. Policzono tylko ziarno 42.
7. **Brak personalizacji:** model nie zna historii klienta i patrzy tylko na koszyk. Dla koszyka z 1–2 produktami opiera się głównie na popularności.
8. **Skuteczność bezwzględna jest niska:** Precision@5 = 0,081 oznacza średnio ok. 0,4 trafionego produktu na 5 propozycji. Zadanie jest trudne, bo ukrytą część koszyka trzeba odgadnąć.
9. **Przepisy nie są mierzalne:** w danych Instacart nikt nie kupował „pod przepis”, więc ich wpływu nie ma jak zmierzyć. Przepisy działają na regułach (pokrycie składników), a składniki do produktów łączy heurystyka (embeddingi + słowa), która bywa zawodna.
10. **Brak cen, promocji i stanów magazynowych;** dane to zakupy spożywcze jednej sieci (USA), bez dat; przepisy są po angielsku.
11. **Brak testu automatycznego dla ewaluacji:** `tests/test_evaluation.py` jest pusty.
12. **Interfejs:** zdjęcia i kategorie produktów w sklepie są dopasowane regułami słów kluczowych i bywają błędne.
13. **Środowisko:** skrypty `.sh` są napisane pod Bash, na Windowsie uruchamiamy je w WSL z Docker Desktop.

## 11. Użycie narzędzi AI

Podczas realizacji projektu korzystaliśmy z narzędzi sztucznej inteligencji w następujących obszarach:

- Wyszukiwanie odpowiednich zbiorów danych, które mogliśmy wykorzystać w naszym projekcie.
- Wsparcie w pisaniu kodu, szczególnie w przypadku bardziej rozbudowanych fragmentów, w celu przyspieszenia pracy.
- Testowanie kodu oraz wykrywanie potencjalnych błędów.
- Pomoc w realizacji zadań teoretycznych i zrozumieniu zagadnień związanych z projektem.
- Poszukiwanie alternatywnych rozwiązań oraz możliwości poprawy jakości i wydajności modelu.
- Planowanie pracy zespołowej, dzielenie większych zadań na mniejsze oraz ustalanie zakresu obowiązków poszczególnych członków zespołu.
  
Sztuczna inteligencja stanowiła dla nas narzędzie wspierające zarówno proces programowania, jak i organizację pracy oraz rozwój naszego projektu.

## Pomiary: jak je powtórzyć

```bash
PYTHONPATH="$PWD" python docs/pomiary/uczciwosc.py   # A1, A4, A5, przedział ufności (kilka minut)
python docs/pomiary/latency.py http://127.0.0.1:8765  # wymaganie niefunkcjonalne, serwer musi działać
```
