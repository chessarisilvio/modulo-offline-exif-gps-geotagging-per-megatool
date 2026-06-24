#!/usr/bin/env python3
"""
Modulo Reverse Geocoding Offline per Megatool
Converte coordinate GPS in indirizzi leggibili usando database GeoLite2 locale
"""

import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
import geoip2.database
import geoip2.errors
import json


class GeoCoder:
    """Classe per reverse geocoding offline usando GeoLite2"""

    def __init__(self, db_path: Optional[str] = None):
        """
        Inizializza il geocoder con il database GeoLite2

        Args:
            db_path: Path al file .mmdb. Se None, usa percorso standard
        """
        if db_path is None:
            # Usa percorso standard in ~/.local/share/geoip/
            self.db_path = Path.home() / ".local" / "share" / "geoip" / "GeoLite2-City.mmdb"
        else:
            self.db_path = Path(db_path)

        self.reader = None
        self._load_database()

    def _load_database(self) -> bool:
        """Carica il database GeoLite2"""
        try:
            if not self.db_path.exists():
                print(f"ERRORE: Database non trovato a {self.db_path}")
                print("Eseguire prima download_geoip_db.py per scaricare il database")
                return False

            # Verifica se è un database reale o un file di test
            if self.db_path.stat().st_size < 1000:  # File di test troppo piccolo
                print(f"⚠️  Database di test rilevato: {self.db_path}")
                print("Per test completi, scaricare il database reale da MaxMind")
                return False

            self.reader = geoip2.database.Reader(str(self.db_path))
            print(f"✅ Database caricato: {self.db_path}")
            return True

        except Exception as e:
            print(f"ERRORE caricamento database: {e}")
            return False

    def reverse_geocode(self, latitude: float, longitude: float) -> Dict[str, Any]:
        """
        Converte coordinate GPS in indirizzo

        Args:
            latitude: Latitudine (gradi decimali)
            longitude: Longitudine (gradi decimali)

        Returns:
            Dict con informazioni di geocoding o dict vuoto se fallisce
        """
        if not self.reader:
            return {}

        try:
            # Query reverse geocoding
            response = self.reader.location(latitude, longitude)

            # Estrai informazioni utili
            result = {
                'success': True,
                'latitude': latitude,
                'longitude': longitude,
                'country_name': response.country.name,
                'country_code': response.country.iso_code,
                'region_name': response.subdivisions.most_specific.name,
                'region_code': response.subdivisions.most_specific.iso_code,
                'city': response.city.name,
                'postal_code': response.postal.code,
                'timezone': response.location.time_zone,
                'accuracy_radius': response.location.accuracy_radius,
                'metro_code': response.location.metro_code,
                'is_in_eu': response.country.in_european_union
            }

            # Aggiungi coordinate in formato DMS (gradi minuti secondi)
            result['latitude_dms'] = self._decimal_to_dms(latitude, 'lat')
            result['longitude_dms'] = self._decimal_to_dms(longitude, 'lon')

            # Formatta indirizzo completo
            address_parts = []
            if result['city']:
                address_parts.append(result['city'])
            if result['region_name']:
                address_parts.append(result['region_name'])
            if result['country_name']:
                address_parts.append(result['country_name'])

            if address_parts:
                result['formatted_address'] = ', '.join(address_parts)
            else:
                result['formatted_address'] = f"{latitude:.6f}, {longitude:.6f}"

            return result

        except geoip2.errors.AddressNotFoundError:
            print(f"Coordinate non trovate nel database: {latitude}, {longitude}")
            return {
                'success': False,
                'latitude': latitude,
                'longitude': longitude,
                'error': 'Address not found in database'
            }
        except Exception as e:
            print(f"ERRORE reverse geocoding: {e}")
            return {
                'success': False,
                'latitude': latitude,
                'longitude': longitude,
                'error': str(e)
            }

    def _decimal_to_dms(self, decimal_degrees: float, direction: str) -> str:
        """Converte gradi decimali in formato DMS (gradi minuti secondi)"""
        is_negative = decimal_degrees < 0
        decimal_degrees = abs(decimal_degrees)

        degrees = int(decimal_degrees)
        minutes_float = (decimal_degrees - degrees) * 60
        minutes = int(minutes_float)
        seconds = round((minutes_float - minutes) * 60, 2)

        if direction == 'lat':
            suffix = 'S' if is_negative else 'N'
        else:  # lon
            suffix = 'W' if is_negative else 'E'

        return f"{degrees}°{minutes}'{seconds}\"{suffix}"

    def batch_reverse_geocode(self, coordinates: list) -> list:
        """
        Esegue reverse geocoding per una lista di coordinate

        Args:
            coordinates: Lista di tuple (latitude, longitude)

        Returns:
            Lista di risultati di geocoding
        """
        results = []
        for lat, lon in coordinates:
            result = self.reverse_geocode(lat, lon)
            results.append(result)

        return results

    def get_database_info(self) -> Dict[str, Any]:
        """Restituisce informazioni sul database caricato"""
        if not self.reader:
            return {'loaded': False}

        try:
            # Ottieni informazioni sul database
            metadata = self.reader.metadata()

            return {
                'loaded': True,
                'database_path': str(self.db_path),
                'database_type': metadata.database_type,
                'description': metadata.description,
                'ip_version': metadata.ip_version,
                'node_count': metadata.node_count,
                'record_size': metadata.record_size,
                'build_epoch': metadata.build_epoch,
                'languages': metadata.languages
            }
        except Exception as e:
            return {
                'loaded': True,
                'database_path': str(self.db_path),
                'error': str(e)
            }


def test_geocoder():
    """Funzione di test per il geocoder"""
    print("🧪 Test Reverse Geocoding Offline")
    print("=" * 40)

    # Inizializza geocoder
    geocoder = GeoCoder()

    # Test coordinate note (Torino, Milano, Roma)
    test_coordinates = [
        (45.0703, 7.6869),    # Torino
        (45.4642, 9.1900),    # Milano
        (41.9028, 12.4964),   # Roma
        (40.7128, -74.0060),  # New York (test fuori Italia)
        (48.8566, 2.3522),    # Parigi (test EU)
    ]

    print(f"📊 Informazioni database:")
    db_info = geocoder.get_database_info()
    for key, value in db_info.items():
        print(f"  {key}: {value}")

    # Verifica se il database è di test
    if db_info.get('loaded') and db_info.get('database_path'):
        db_path = Path(db_info['database_path'])
        if db_path.exists() and db_path.stat().st_size < 1000:
            print(f"\n⚠️  Database di test rilevato: {db_path}")
            print("Per test completi, scaricare il database reale da MaxMind")
            print("1. Registrarsi su https://www.maxmind.com/en/geolite2/signup")
            print("2. Ottenere una LICENSE_KEY gratuita")
            print("3. Eseguire python3 download_geoip_db.py con la chiave")
            return

    print(f"\n🔍 Test reverse geocoding:")
    print("-" * 30)

    for i, (lat, lon) in enumerate(test_coordinates, 1):
        print(f"\n{i}. Coordinate: {lat:.6f}, {lon:.6f}")

        result = geocoder.reverse_geocode(lat, lon)

        if result.get('success'):
            print(f"  ✅ Indirizzo: {result.get('formatted_address', 'N/A')}")
            print(f"  🏙️  Città: {result.get('city', 'N/A')}")
            print(f"  🌍 Regione: {result.get('region_name', 'N/A')}")
            print(f"  🏳️  Nazione: {result.get('country_name', 'N/A')} ({result.get('country_code', 'N/A')})")
            print(f"  📮 CAP: {result.get('postal_code', 'N/A')}")
            print(f"  🕐 Fuso orario: {result.get('timezone', 'N/A')}")
            print(f"  🎯 Raggio accuratezza: {result.get('accuracy_radius', 'N/A')} km")
            print(f"  🇪🇺 UE: {'Sì' if result.get('is_in_eu') else 'No'}")
        else:
            print(f"  ❌ Errore: {result.get('error', 'Sconosciuto')}")


def main():
    """Funzione principale per CLI"""
    import argparse

    parser = argparse.ArgumentParser(description='Reverse Geocoding Offline con GeoLite2')
    parser.add_argument('--lat', type=float, help='Latitudine per geocoding singolo')
    parser.add_argument('--lon', type=float, help='Longitudine per geocoding singolo')
    parser.add_argument('--db', type=str, help='Path al database .mmdb')
    parser.add_argument('--batch', action='store_true', help='Esegui batch test')
    parser.add_argument('--test', action='store_true', help='Esegui test completo')

    args = parser.parse_args()

    if args.test:
        test_geocoder()
        return

    # Inizializza geocoder
    geocoder = GeoCoder(args.db)

    if not geocoder.reader:
        print("❌ Impossibile caricare il database. Eseguire prima download_geoip_db.py")
        sys.exit(1)

    if args.lat is not None and args.lon is not None:
        # Singola richiesta
        result = geocoder.reverse_geocode(args.lat, args.lon)

        if result.get('success'):
            print(f"📍 Indirizzo: {result.get('formatted_address', 'N/A')}")
            print(f"🏙️  Città: {result.get('city', 'N/A')}")
            print(f"🌍 Regione: {result.get('region_name', 'N/A')}")
            print(f"🏳️  Nazione: {result.get('country_name', 'N/A')} ({result.get('country_code', 'N/A')})")
            print(f"📮 CAP: {result.get('postal_code', 'N/A')}")
            print(f"🕐 Fuso orario: {result.get('timezone', 'N/A')}")
        else:
            print(f"❌ Errore: {result.get('error', 'Sconosciuto')}")

    elif args.batch:
        # Batch test
        test_coordinates = [
            (45.0703, 7.6869),  # Torino
            (45.4642, 9.1900),  # Milano
            (41.9028, 12.4964), # Roma
        ]

        results = geocoder.batch_reverse_geocode(test_coordinates)

        for i, result in enumerate(results, 1):
            lat, lon = test_coordinates[i-1]
            print(f"{i}. {lat:.6f}, {lon:.6f} → {result.get('formatted_address', 'N/A')}")

    else:
        print("❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙")
        print("🌍 Reverse Geocoding Offline - GeoLite2")
        print("❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙")
        print("Usa --lat --lon per geocoding singolo o --test per test completo")
        print("Esempio: python3 geocoder.py --lat 45.0703 --lon 7.6869")


if __name__ == "__main__":
    main()