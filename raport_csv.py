#!/usr/bin/env python3
"""Łączenie, czyszczenie i podsumowanie eksportów CSV pod Excela (PL).

Demo automatyzacji — Michu IT (Krotoszyn i okolice).
Używa wyłącznie biblioteki standardowej Pythona (zero instalacji dodatków).
"""

from __future__ import annotations

import argparse
import csv
import io
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

PL_TRANS = str.maketrans("ąćęłńóśźż", "acelnoszz")
DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y", "%d/%m/%Y", "%Y.%m.%d")

ALIASES: dict[str, tuple[str, ...]] = {
    "nr_dokumentu": ("nr_dokumentu", "numer", "nr_faktury", "faktura", "dokument", "nr"),
    "data": ("data", "data_wystawienia", "data_sprzedazy", "termin", "date"),
    "klient": ("klient", "kontrahent", "firma", "nabywca", "odbiorca"),
    "kategoria": ("kategoria", "usluga", "typ", "dzial", "grupa"),
    "kwota": ("kwota", "wartosc", "kwota_netto", "netto", "brutto", "suma", "cena"),
}


@dataclass(frozen=True)
class Record:
    source_file: str
    nr_dokumentu: str
    data: date
    klient_key: str
    kategoria_key: str
    kwota: Decimal


def normalize_header(name: str) -> str:
    s = name.replace("\ufeff", "").strip().casefold().translate(PL_TRANS)
    return re.sub(r"[\s\-]+", "_", s)


def normalize_text(value: str) -> str:
    return " ".join(value.replace("\xa0", " ").split())


def is_mixed_case(text: str) -> bool:
    return any(ch.isupper() for ch in text) and any(ch.islower() for ch in text)


def pick_field(row: dict[str, str], field: str) -> str:
    for alias in ALIASES[field]:
        val = row.get(alias, "")
        if val != "":
            return val
    return ""


def parse_date(raw: str) -> date | None:
    s = raw.strip()
    if not s:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(raw: str) -> Decimal | None:
    s = raw.strip().replace("\xa0", "").replace(" ", "")
    s = re.sub(r"(?i)(zł|zl|pln)", "", s)
    if not s:
        return None

    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        if s.count(",") > 1:
            return None
        s = s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")

    if not re.fullmatch(r"[+-]?\d+(\.\d+)?", s):
        return None
    try:
        val = Decimal(s)
    except InvalidOperation:
        return None
    if not val.is_finite():
        return None
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def fmt_csv_amount(val: Decimal) -> str:
    return f"{val:.2f}".replace(".", ",")


def fmt_pln(val: Decimal) -> str:
    return f"{val:,.2f}".replace(",", " ").replace(".", ",") + " zł"


def detect_delimiter(line: str) -> str:
    counts = {sep: line.count(sep) for sep in (";", ",", "\t")}
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ";"


def read_csv_file(path: Path) -> tuple[list[dict[str, str]], str, str]:
    raw_bytes = path.read_bytes()
    text: str | None = None
    used_encoding = ""
    for enc in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            text = raw_bytes.decode(enc)
            used_encoding = enc
            break
        except UnicodeDecodeError:
            continue

    if text is None:
        return [], "nieznane", ";"

    lines = text.splitlines()
    start_idx = next((i for i, ln in enumerate(lines) if ln.strip()), None)
    if start_idx is None:
        return [], used_encoding, ";"

    delimiter = detect_delimiter(lines[start_idx])
    trimmed = "\n".join(lines[start_idx:])
    reader = csv.DictReader(io.StringIO(trimmed), delimiter=delimiter)

    rows: list[dict[str, str]] = []
    for row in reader:
        if not row:
            continue
        cleaned = {
            normalize_header(k): (v.strip() if isinstance(v, str) else "")
            for k, v in row.items()
            if k is not None
        }
        if any(cleaned.values()):
            rows.append(cleaned)
    return rows, used_encoding, delimiter


def write_csv(path: Path, headers: list[str], rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, delimiter=";")
        writer.writerow(headers)
        writer.writerows(rows)


def generate_demo_data(input_dir: Path) -> None:
    input_dir.mkdir(parents=True, exist_ok=True)

    # Plik 1: UTF-8 z BOM, separator ";", niespójne daty, wielkość liter, błędy
    file_nov = input_dir / "2026_11_eksport_nowy.csv"
    file_nov.write_text(
        "\n".join(
            [
                "Nr dokumentu;Data wystawienia;Kontrahent;Usługa;Kwota netto",
                "FV/2026/11/01;2026-11-04;Auto-Serwis Nowak Sp. z o.o.;Przegląd i wymiana dysku;1 250,00 zł",
                "FV/2026/11/02;07.11.2026;  auto-serwis nowak sp. z o.o. ;Modernizacja sieci Wi-Fi;680,50",
                "FV/2026/11/03;2026-11-12;Księgowość Bilans;Kopia zapasowa NAS;450.00",
                "FV/2026/11/04;2026-11-18;Piekarnia Kłos;Konfiguracja drukarki sieciowej;220,00",
                "FV/2026/11/05;31.11.2026;Zakład Stolarski Dąb;Serwis laptopa;300,00",
                "FV/2026/11/06;2026-11-22;Trans-Pol Kowalski;Naprawa komputera;brak danych",
            ]
        )
        + "\n",
        encoding="utf-8-sig",
    )

    # Plik 2: Windows-1250, separator ",", zduplikowany wiersz z listopada, korekta
    file_dec = input_dir / "2026_12_eksport_stary.csv"
    file_dec.write_text(
        "\n".join(
            [
                "Data,Klient,Kategoria,Kwota,Dokument",
                '2026-11-18,Piekarnia Kłos,Konfiguracja drukarki sieciowej,"220,00 zł",FV/2026/11/04',
                '02.12.2026,KSIĘGOWOŚĆ BILANS,Kopia zapasowa NAS,"450,00",FV/2026/12/01',
                '05.12.2026,"Zakład Stolarski Dąb",Serwis laptopa,380.00,FV/2026/12/02',
                '2026-12-09,Auto-Serwis Nowak Sp. z o.o.,Automatyzacja CSV/Excel,"1 400,00 PLN",FV/2026/12/03',
                '2026-12-10,  piekarnia kłos  ,Konfiguracja drukarki sieciowej,"-50,00",KOR/2026/12/01',
            ]
        )
        + "\n",
        encoding="cp1250",
    )


def pick_display_label(variants: list[str]) -> str:
    return next((v for v in variants if is_mixed_case(v)), variants[0])


def process_directory(input_dir: Path, output_dir: Path) -> int:
    csv_files = sorted(p for p in input_dir.glob("*.csv") if p.is_file())
    if not csv_files:
        print(f"Nie znaleziono plików .csv w katalogu: {input_dir}")
        return 1

    output_dir.mkdir(parents=True, exist_ok=True)

    seen: set[tuple[str, ...]] = set()
    records: list[Record] = []
    rejected: list[list[str]] = []
    client_variants: dict[str, list[str]] = defaultdict(list)
    category_variants: dict[str, list[str]] = defaultdict(list)
    duplicates_count = 0
    errors_count = 0

    print(f"Przetwarzanie katalogu: {input_dir}")
    for path in csv_files:
        rows, enc, sep = read_csv_file(path)
        sep_label = "TAB" if sep == "\t" else sep
        print(f"  - {path.name} (kodowanie: {enc}, separator: '{sep_label}', wiersze: {len(rows)})")

        for idx, row in enumerate(rows, start=2):
            nr_doc = normalize_text(pick_field(row, "nr_dokumentu"))
            raw_date = pick_field(row, "data")
            client = normalize_text(pick_field(row, "klient"))
            category = normalize_text(pick_field(row, "kategoria")) or "Bez kategorii"
            raw_amount = pick_field(row, "kwota")

            parsed_date = parse_date(raw_date)
            parsed_amount = parse_amount(raw_amount)

            if parsed_date is None:
                errors_count += 1
                rejected.append([path.name, str(idx), nr_doc, raw_date, client, raw_amount, "Nieprawidłowa lub pusta data"])
                continue
            if not client:
                errors_count += 1
                rejected.append([path.name, str(idx), nr_doc, raw_date, client, raw_amount, "Brak nazwy klienta"])
                continue
            if parsed_amount is None:
                errors_count += 1
                rejected.append([path.name, str(idx), nr_doc, raw_date, client, raw_amount, "Nieprawidłowa lub pusta kwota"])
                continue

            client_key = client.casefold()
            category_key = category.casefold()
            dedup_key = (
                ("doc", nr_doc.casefold(), parsed_date.isoformat(), client_key, str(parsed_amount))
                if nr_doc
                else ("row", parsed_date.isoformat(), client_key, category_key, str(parsed_amount))
            )

            if dedup_key in seen:
                duplicates_count += 1
                rejected.append([path.name, str(idx), nr_doc, raw_date, client, raw_amount, "Duplikat wpisu"])
                continue
            seen.add(dedup_key)

            client_variants[client_key].append(client)
            category_variants[category_key].append(category)
            records.append(
                Record(
                    source_file=path.name,
                    nr_dokumentu=nr_doc,
                    data=parsed_date,
                    klient_key=client_key,
                    kategoria_key=category_key,
                    kwota=parsed_amount,
                )
            )

    client_names = {k: pick_display_label(v) for k, v in client_variants.items()}
    category_names = {k: pick_display_label(v) for k, v in category_variants.items()}

    records.sort(key=lambda r: (r.data, r.nr_dokumentu, client_names[r.klient_key]))

    by_client: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    by_client_count: Counter[str] = Counter()
    by_month: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    by_month_count: Counter[str] = Counter()
    by_category: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    by_category_count: Counter[str] = Counter()
    total = Decimal("0.00")

    for rec in records:
        month = rec.data.strftime("%Y-%m")
        total += rec.kwota
        by_client[rec.klient_key] += rec.kwota
        by_client_count[rec.klient_key] += 1
        by_month[month] += rec.kwota
        by_month_count[month] += 1
        by_category[rec.kategoria_key] += rec.kwota
        by_category_count[rec.kategoria_key] += 1

    write_csv(
        output_dir / "raport_czyste_dane.csv",
        ["Data", "Nr dokumentu", "Klient", "Kategoria", "Kwota [PLN]", "Plik źródłowy"],
        [
            [
                r.data.isoformat(),
                r.nr_dokumentu,
                client_names[r.klient_key],
                category_names[r.kategoria_key],
                fmt_csv_amount(r.kwota),
                r.source_file,
            ]
            for r in records
        ],
    )

    sorted_clients = sorted(by_client.items(), key=lambda item: item[1], reverse=True)
    write_csv(
        output_dir / "raport_wg_klienta.csv",
        ["Klient", "Liczba pozycji", "Suma [PLN]"],
        [[client_names[k], str(by_client_count[k]), fmt_csv_amount(v)] for k, v in sorted_clients],
    )

    write_csv(
        output_dir / "raport_wg_miesiaca.csv",
        ["Miesiąc", "Liczba pozycji", "Suma [PLN]"],
        [[m, str(by_month_count[m]), fmt_csv_amount(by_month[m])] for m in sorted(by_month)],
    )

    sorted_cats = sorted(by_category.items(), key=lambda item: item[1], reverse=True)
    write_csv(
        output_dir / "raport_wg_kategorii.csv",
        ["Kategoria", "Liczba pozycji", "Suma [PLN]"],
        [[category_names[k], str(by_category_count[k]), fmt_csv_amount(v)] for k, v in sorted_cats],
    )

    write_csv(
        output_dir / "raport_odrzucone.csv",
        ["Plik źródłowy", "Wiersz", "Nr dokumentu", "Data", "Klient", "Kwota", "Powód"],
        rejected,
    )

    print("\n--- PODSUMOWANIE ---")
    print(f"Poprawne pozycje: {len(records)}")
    print(f"Pominięte duplikaty: {duplicates_count}")
    print(f"Wiersze z błędami (do sprawdzenia): {errors_count}")
    print(f"Łączna kwota: {fmt_pln(total)}")

    print("\nTOP klienci:")
    for key, val in sorted_clients[:3]:
        print(f"  * {client_names[key]}: {fmt_pln(val)} ({by_client_count[key]} poz.)")

    print("\nWg miesiąca:")
    for month in sorted(by_month):
        print(f"  * {month}: {fmt_pln(by_month[month])} ({by_month_count[month]} poz.)")

    print(f"\nZapisano gotowe pliki pod Excela (UTF-8 BOM, separator ';') w: {output_dir}/")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Łączy i czyści wiele plików CSV oraz tworzy gotowe zestawienia pod Excela."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("dane_demo"),
        help="Folder z plikami wejściowymi .csv (domyślnie: dane_demo)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("wynik"),
        help="Folder na gotowe raporty .csv (domyślnie: wynik)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Tworzy przykładowe pliki CSV z typowymi błędami i od razu je przetwarza.",
    )
    args = parser.parse_args()

    if args.demo:
        generate_demo_data(args.input)

    return process_directory(args.input, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
