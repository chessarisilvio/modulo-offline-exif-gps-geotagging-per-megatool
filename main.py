#!/usr/bin/env python3
"""
Interfaccia CLI modulare per il modulo EXIF/GPS Geotagging di Megatool
Estrae metadati EXIF/GPS dalle immagini e applica geotagging offline
"""

import os
import sys
import argparse
import time
import json
import csv
from pathlib import Path
from typing import List, Dict, Any, Optional
from exif_parser import EXIFParser
from geocoder import GeoCoder


def is_image_file(file_path: Path) -> bool:
    """Controlla se il file è un'immagine supportata"""
    image_extensions = {'.jpg', '.jpeg', '.png', '.tiff', '.bmp', '.gif'}
    return file_path.suffix.lower() in image_extensions


def find_image_files(path: Path) -> List[Path]:
    """Trova tutti i file immagine in una directory (ricorsivamente) o restituisce il file se è un'immagine"""
    image_files = []
    if path.is_file():
        if is_image_file(path):
            image_files.append(path)
    elif path.is_dir():
        for root, _, files in os.walk(path):
            for file in files:
                file_path = Path(root) / file
                if is_image_file(file_path):
                    image_files.append(file_path)
    return image_files


def process_image(image_path: Path, geocoder: Optional[GeoCoder] = None) -> Dict[str, Any]:
    """
    Processa un'immagine singola estraendo EXIF/GPS e applicando reverse geocoding

    Args:
        image_path: Path all'immagine da processare
        geocoder: Istanza di GeoCoder per il reverse geocoding (opzionale)

    Returns:
        Dizionario con i risultati del processing
    """
    result = {
        'file_path': str(image_path),
        'file_name': image_path.name,
        'success': False,
        'error': None,
        'exif_data': {},
        'gps_data': {},
        'coordinates': None,
        'address': {}
    }

    try:
        # Parsing EXIF
        parser = EXIFParser(str(image_path))
        exif_data = parser.get_all_exif()
        gps_data = parser.get_gps_data()
        coordinates = parser.get_coordinates()

        result['exif_data'] = exif_data
        result['gps_data'] = gps_data or {}
        result['coordinates'] = coordinates

        if coordinates and geocoder:
            # Reverse geocoding
            lat, lon = coordinates
            address_data = geocoder.reverse_geocode(lat, lon)
            result['address'] = address_data
            result['success'] = True
        elif coordinates:
            # Abbiamo le coordinate ma non il geocoder (o fallito)
            result['success'] = True
            result['address'] = {}
        else:
            # Nessuna coordinate GPS
            result['success'] = False
            result['error'] = "Nessun dato GPS trovato"

    except Exception as e:
        result['success'] = False
        result['error'] = str(e)

    return result


def main():
    parser = argparse.ArgumentParser(
        description='Estrae metadati EXIF/GPS dalle immagini e applica geotagging offline',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Esempi di utilizzo:
  python main.py -i ./foto/                    # Processa tutte le immagini in ./foto/
  python main.py -i foto.jpg -o risultato.json # Processa una singola immagine
  python main.py -i ./foto/ -o risultati.csv --format csv
        '''
    )

    parser.add_argument(
        '-i', '--input',
        type=str,
        required=True,
        help='Path al file immagine o directory contenente le immagini'
    )

    parser.add_argument(
        '-o', '--output',
        type=str,
        help='File di output per salvare i risultati (JSON o CSV). Se non specificato, stampa su stdout'
    )

    parser.add_argument(
        '--format',
        type=str,
        choices=['json', 'csv'],
        default='json',
        help='Formato di output (default: json)'
    )

    parser.add_argument(
        '--no-geocoding',
        action='store_true',
        help='Disabilita il reverse geocoding (estrae solo le coordinate GPS)'
    )

    parser.add_argument(
        '--db-path',
        type=str,
        help='Path personalizzato al database GeoLite2-City.mmdb'
    )

    args = parser.parse_args()

    # Validazione input path
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Errore: Il percorso specificato non esiste: {input_path}")
        sys.exit(1)

    # Trova tutti i file immagine
    print(f"Ricerca file immagine in: {input_path}")
    image_files = find_image_files(input_path)

    if not image_files:
        print("Nessun file immagine trovato con estensioni supportate: .jpg, .jpeg, .png, .tiff, .bmp, .gif")
        sys.exit(1)

    print(f"Trovati {len(image_files)} file immagine da processare")

    # Inizializza il geocoder se richiesto
    geocoder = None
    if not args.no_geocoding:
        try:
            geocoder = GeoCoder(db_path=args.db_path)
            if not geocoder.reader:
                print("Avviso: Reverse geocoding disabilitato a causa di problemi con il database")
                geocoder = None
        except Exception as e:
            print(f"Avviso: Impossibile inizializzare il geocoder: {e}")
            print("Continuando senza reverse geocoding")
            geocoder = None

    # Processa le immagini
    results = []
    start_time = time.time()

    for i, image_file in enumerate(image_files, 1):
        print(f"[{i}/{len(image_files)}] Elaborazione: {image_file.name}", end=' ')
        result = process_image(image_file, geocoder)
        results.append(result)

        if result['success']:
            if result['coordinates']:
                lat, lon = result['coordinates']
                print(f"✓ GPS: {lat:.6f}, {lon:.6f}", end='')
                if result['address'] and 'city' in result['address']:
                    print(f" → {result['address'].get('city', '')}, {result['address'].get('country_name', '')}", end='')
            else:
                print("✓ Nessun GPS trovato", end='')
        else:
            print(f"✗ Errore: {result.get('error', 'Sconosciuto')}", end='')
        print()

    end_time = time.time()
    elapsed_time = end_time - start_time

    # Statistiche
    successful = sum(1 for r in results if r['success'])
    with_gps = sum(1 for r in results if r['coordinates'] is not None)
    with_address = sum(1 for r in results if r['address'] and 'city' in r['address'])

    print("\n" + "="*50)
    print("RIASSUNTO ELABORAZIONE")
    print("="*50)
    print(f"File processati:     {len(image_files)}")
    print(f"Elaborati con successo: {successful}")
    print(f"Con coordinate GPS:  {with_gps}")
    if geocoder:
        print(f"Con indirizzo risolto: {with_address}")
    print(f"Tempo totale:        {elapsed_time:.2f} secondi")
    print(f"Tempo medio per immagine: {elapsed_time/len(image_files):.2f} secondi")

    # Verifica obiettivo performance (<2 minuti per 100 immagini)
    if len(image_files) >= 100:
        time_per_image = elapsed_time / len(image_files)
        estimated_100 = time_per_image * 100
        print(f"\nStima tempo per 100 immagini: {estimated_100:.2f} secondi")
        if estimated_100 <= 120:
            print("✅ OBIETTIVO RAGGIUNTO: <2 minuti per 100 immagini")
        else:
            print("⚠️  OBIETTIVO NON RAGGIUNTO: >2 minuti per 100 immagini")

    # Output risultati
    if args.output:
        output_path = Path(args.output)
        try:
            if args.format == 'json':
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(results, f, indent=2, ensure_ascii=False)
                print(f"\nRisultati salvati in JSON: {output_path}")
            elif args.format == 'csv':
                # Flattens the results for CSV
                flattened_results = []
                for result in results:
                    flat = {
                        'file_path': result['file_path'],
                        'file_name': result['file_name'],
                        'success': result['success'],
                        'error': result['error'] or '',
                        'latitude': result['coordinates'][0] if result['coordinates'] else '',
                        'longitude': result['coordinates'][1] if result['coordinates'] else '',
                    }
                    # Aggiungi dati EXIF se presenti
                    for key, value in result['exif_data'].items():
                        flat[f'exif_{key}'] = value
                    # Aggiungi dati GPS se presenti
                    for key, value in result['gps_data'].items():
                        flat[f'gps_{key}'] = value
                    # Aggiungi dati indirizzo se presenti
                    for key, value in result['address'].items():
                        flat[f'address_{key}'] = value
                    flattened_results.append(flat)

                if flattened_results:
                    fieldnames = list(flattened_results[0].keys())
                    with open(output_path, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()
                        writer.writerows(flattened_results)
                    print(f"\nRisultati salvati in CSV: {output_path}")
                else:
                    with open(output_path, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.writer(f)
                        writer.writerow(['Nessun risultato da salvare'])
                    print(f"\nNessun risultato da salvare in: {output_path}")
        except Exception as e:
            print(f"\nErrore durante il salvataggio del file di output: {e}")
            sys.exit(1)
    else:
        # Output su stdout
        print("\n" + "="*50)
        print("RISULTATI DETTAGLIATI (JSON)")
        print("="*50)
        print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()