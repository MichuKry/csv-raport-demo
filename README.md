# Automatyczne czyszczenie i raportowanie CSV (Demo — Michu IT)

Praktyczny przykład automatyzacji dla małych firm, które co tydzień lub co miesiąc ręcznie łączą eksporty sprzedaży, zleceń albo faktur w Excelu.

Skrypt nie wymaga żadnych dodatkowych bibliotek ani instalacji — działa na czystym Pythonie 3.

## Jaki problem rozwiązuje

Typowe eksporty z różnych systemów lub oddziałów mają:
- różne kodowania polskich znaków (`UTF-8`, `Windows-1250`) i separatory (`;`, `,`),
- niespójne nazwy klientów (spacje, wielkość liter: `auto-serwis nowak` vs `Auto-Serwis Nowak`),
- różne formaty dat (`2026-11-04` vs `07.11.2026`) i kwot (`"1 250,00 zł"`, `450.00`, `-50,00`),
- powtórzone wiersze między plikami, błędne daty albo brakujące kwoty.

## Co robi skrypt

1. Łączy wszystkie pliki `.csv` ze wskazanego folderu.
2. Ujednolica nazwy klientów, kategorie, daty oraz kwoty (obsługuje też korekty z minusem).
3. Wykrywa i odfiltrowuje duplikaty między plikami.
4. Oddziela błędne wiersze do osobnego pliku z jasnym powodem odrzucenia (nic nie ginie po cichu).
5. Generuje gotowe zestawienia CSV dopasowane do **polskiego Excela** (`UTF-8 BOM`, separator `;`, przecinek dziesiętny — działają formuły `SUMA`):
   - `wynik/raport_czyste_dane.csv`
   - `wynik/raport_wg_klienta.csv`
   - `wynik/raport_wg_miesiaca.csv`
   - `wynik/raport_wg_kategorii.csv`
   - `wynik/raport_odrzucone.csv`

## Uruchomienie testowe (w 10 sekund)

```bash
python3 raport_csv.py --demo
```

Na własnych plikach (wrzuconych np. do folderu `moje_dane/`):

```bash
python3 raport_csv.py --input moje_dane --out raport
```

## Dostosowanie pod firmę

Ten sam schemat można łatwo rozbudować pod konkretny proces w firmie:
- bezpośrednie wczytywanie i zapis `.xlsx` (z formatowaniem i wykresami),
- integrację z e-mailem, folderem sieciowym / NAS lub workflow w `n8n`,
- cykliczne uruchamianie (np. codziennie rano lub 1. dnia miesiąca).

---

**Michu IT** — Krotoszyn, Ostrów Wielkopolski i okolice (oraz zdalnie)  
Strona: https://mkdev-site.duckdns.org/ · SMS: `693 514 654`
