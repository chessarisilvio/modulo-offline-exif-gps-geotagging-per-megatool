#!/usr/bin/env python3
"""
Modulo Parsing EXIF/GPS per Megatool
Estrae metadati EXIF e coordinate GPS dalle immagini
"""

import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any, Tuple, List
import piexif
from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS


class EXIFParser:
    """Classe per il parsing di metadati EXIF e GPS"""

    def __init__(self, image_path: str):
        """
        Inizializza il parser EXIF

        Args:
            image_path: Path all'immagine da analizzare
        """
        self.image_path = Path(image_path)
        self.exif_data = None
        self.gps_data = None
        self._load_exif_data()

    def _load_exif_data(self):
        """Carica i dati EXIF dall'immagine"""
        try:
            with Image.open(self.image_path) as img:
                if 'exif' in img.info:
                    self.exif_data = piexif.load(img.info['exif'])
                else:
                    print(f"⚠️  Nessun dato EXIF trovato in {self.image_path}")
                    self.exif_data = {}
        except Exception as e:
            print(f"ERRORE caricamento immagine {self.image_path}: {e}")
            self.exif_data = {}

    def get_all_exif(self) -> Dict[str, Any]:
        """
        Restituisce tutti i dati EXIF disponibili

        Returns:
            Dict con tutti i tag EXIF
        """
        if not self.exif_data:
            return {}

        result = {}

        # Processa sezioni EXIF
        for section_name, section_data in self.exif_data.items():
            if section_name == 'GPS':
                continue  # Processata separatamente

            if section_data:
                for tag_id, value in section_data.items():
                    tag_name = TAGS.get(tag_id, f"Unknown_{tag_id}")

                    # Decodifica valori speciali
                    if isinstance(value, bytes):
                        try:
                            value = value.decode('utf-8')
                        except UnicodeDecodeError:
                            value = str(value)

                    result[f"{section_name}_{tag_name}"] = value

        return result

    def get_gps_data(self) -> Optional[Dict[str, Any]]:
        """
        Estrae dati GPS in formato strutturato

        Returns:
            Dict con dati GPS o None se non disponibili
        """
        if 'GPS' not in self.exif_data:
            return None

        gps_info = self.exif_data['GPS']
        if not gps_info:
            return None

        result = {}

        # Processa tag GPS
        for tag_id, value in gps_info.items():
            tag_name = GPSTAGS.get(tag_id, f"Unknown_GPS_{tag_id}")

            # Decodifica valori speciali
            if isinstance(value, bytes):
                try:
                    value = value.decode('utf-8')
                except UnicodeDecodeError:
                    value = str(value)

            result[tag_name] = value

        return result

    def get_coordinates(self) -> Optional[Tuple[float, float]]:
        """
        Estrae coordinate GPS in formato decimali (lat, lon)

        Returns:
            Tuple (latitudine, longitudine) o None se non disponibili
        """
        gps_data = self.get_gps_data()
        if not gps_data:
            return None

        try:
            # Estrai valori GPS
            lat_ref = gps_data.get('GPSLatitudeRef')
            lat = gps_data.get('GPSLatitude')
            lon_ref = gps_data.get('GPSLongitudeRef')
            lon = gps_data.get('GPSLongitude')

            if not all([lat_ref, lat, lon_ref, lon]):
                return None

            # Converti coordinate da formato DMS a decimali
            lat_decimal = self._dms_to_decimal(lat, lat_ref)
            lon_decimal = self._dms_to_decimal(lon, lon_ref)

            return (lat_decimal, lon_decimal)

        except Exception as e:
            print(f"ERRORE conversione coordinate GPS: {e}")
            return None

    def _dms_to_decimal(self, dms_data, ref) -> float:
        """
        Converte coordinate da formato DMS (gradi minuti secondi) a decimali

        Args:
            dms_data: Dati in formato DMS
            ref: Riferimento (N/S per latitudine, E/W per longitudine)

        Returns:
            Coordinate in formato decimale
        """
        if not dms_data or len(dms_data) != 3:
            return 0.0

        try:
            # Estrai gradi, minuti, secondi
            degrees = float(dms_data[0])
            minutes = float(dms_data[1])
            seconds = float(dms_data[2])

            # Calcolo coordinate decimali
            decimal = degrees + minutes/60 + seconds/3600

            # Applica segno in base al riferimento
            if ref in ['S', 'W']:
                decimal = -decimal

            return decimal

        except (ValueError, TypeError, IndexError):
            return 0.0

    def get_image_info(self) -> Dict[str, Any]:
        """
        Restituisce informazioni generali sull'immagine

        Returns:
            Dict con informazioni sull'immagine
        """
        try:
            with Image.open(self.image_path) as img:
                return {
                    'filename': self.image_path.name,
                    'size': img.size,
                    'format': img.format,
                    'mode': img.mode,
                    'has_exif': 'exif' in img.info
                }
        except Exception as e:
            return {
                'filename': self.image_path.name,
                'error': str(e)
            }

    def get_camera_info(self) -> Dict[str, Any]:
        """
        Restituisce informazioni sulla fotocamera

        Returns:
            Dict con informazioni sulla fotocamera
        """
        if not self.exif_data:
            return {}

        camera_info = {}

        # Informazioni fotocamera
        if '0th' in self.exif_data:
            section = self.exif_data['0th']

            # Modello fotocamera
            if 272 in section:  # Modello
                camera_info['model'] = section[272].decode('utf-8') if isinstance(section[272], bytes) else str(section[272])

            # Produttore
            if 271 in section:  # Produttore
                camera_info['make'] = section[271].decode('utf-8') if isinstance(section[271], bytes) else str(section[271])

            # Data scatto
            if 36867 in section:  # Data e ora originali
                camera_info['datetime_original'] = section[36867].decode('utf-8') if isinstance(section[36867], bytes) else str(section[36867])

            # Orientamento
            if 274 in section:  # Orientamento
                camera_info['orientation'] = section[274]

        return camera_info

    def get_exif_datetime(self) -> Optional[str]:
        """
        Restituisce data e ora dello scatto

        Returns:
            String con data e ora o None
        """
        if not self.exif_data:
            return None

        # Cerca tag data in diverse sezioni
        datetime_tags = [
            ('0th', 36867),  # DateTimeOriginal
            ('0th', 36868),  # DateTimeDigitized
            'Exif',          # DateTime
            '0th', 306       # DateTime
        ]

        for tag_info in datetime_tags:
            if isinstance(tag_info, tuple):
                section, tag_id = tag_info
                if section in self.exif_data and tag_id in self.exif_data[section]:
                    value = self.exif_data[section][tag_id]
                    if isinstance(value, bytes):
                        return value.decode('utf-8')
                    return str(value)
            else:
                if tag_info in self.exif_data:
                    value = self.exif_data[tag_info]
                    if isinstance(value, bytes):
                        return value.decode('utf-8')
                    return str(value)

        return None


def batch_parse_images(image_paths: List[str]) -> List[Dict[str, Any]]:
    """
    Analizza multiple immagini in batch

    Args:
        image_paths: Lista di path alle immagini

    Returns:
        Lista di risultati per ogni immagine
    """
    results = []

    for image_path in image_paths:
        try:
            parser = EXIFParser(image_path)

            result = {
                'image_path': image_path,
                'image_info': parser.get_image_info(),
                'camera_info': parser.get_camera_info(),
                'exif_datetime': parser.get_exif_datetime(),
                'coordinates': parser.get_coordinates(),
                'gps_data': parser.get_gps_data(),
                'all_exif': parser.get_all_exif()
            }

            results.append(result)

        except Exception as e:
            print(f"ERRORE elaborazione {image_path}: {e}")
            results.append({
                'image_path': image_path,
                'error': str(e)
            })

    return results


def test_exif_parser():
    """Funzione di test per il parser EXIF"""
    print("🧪 Test Parsing EXIF/GPS")
    print("=" * 40)

    # Test con immagini di esempio (se disponibili)
    test_images = [
        "test_image.jpg",
        "sample_photo.png",
        "/tmp/test_image.jpg",  # Path alternativo
        "/tmp/sample.jpg"      # Altro path alternativo
    ]

    # Cerca immagini di test
    found_images = []
    for test_path in test_images:
        if Path(test_path).exists():
            found_images.append(test_path)

    if not found_images:
        print("❌ Nessuna immagine di test trovata")
        print("📋 Test di compatibilità librerie:")

        # Test librerie
        try:
            import piexif
            print("✅ piexif installato")
        except ImportError:
            print("❌ piexif non installato")

        try:
            import PIL
            from PIL import Image, ExifTags
            print("✅ Pillow installato")
        except ImportError:
            print("❌ Pillow non installato")

        print("\nPer testare, creare un'immagine con metadati EXIF GPS")
        print("Oppure usa: python3 exif_parser.py tua_foto.jpg")
        return

    print(f"📸 Trovate {len(found_images)} immagini di test")

    for image_path in found_images:
        print(f"\n🔍 Analizzando: {image_path}")
        print("-" * 30)

        try:
            parser = EXIFParser(image_path)

            # Informazioni immagine
            img_info = parser.get_image_info()
            print(f"📏 Dimensioni: {img_info.get('size', 'N/A')}")
            print(f"🎨 Formato: {img_info.get('format', 'N/A')}")
            print(f"📸 EXIF: {'Sì' if img_info.get('has_exif') else 'No'}")

            # Informazioni fotocamera
            camera_info = parser.get_camera_info()
            if camera_info:
                print(f"📷 Modello: {camera_info.get('model', 'N/A')}")
                print(f"🏭 Produttore: {camera_info.get('make', 'N/A')}")
                print(f"📅 Data: {camera_info.get('datetime_original', 'N/A')}")

            # Coordinate GPS
            coordinates = parser.get_coordinates()
            if coordinates:
                lat, lon = coordinates
                print(f"📍 Coordinate: {lat:.6f}, {lon:.6f}")

                # Formatta indirizzo (se disponibile)
                try:
                    from geocoder import GeoCoder
                    geocoder = GeoCoder()
                    geo_result = geocoder.reverse_geocode(lat, lon)
                    if geo_result.get('success'):
                        print(f"🏙️  Indirizzo: {geo_result.get('formatted_address', 'N/A')}")
                except ImportError:
                    pass
            else:
                print("📍 Coordinate GPS: non trovate")

        except Exception as e:
            print(f"❌ Errore: {e}")


def main():
    """Funzione principale per CLI"""
    import argparse

    parser = argparse.ArgumentParser(description='Parsing EXIF/GPS per immagini')
    parser.add_argument('image_path', nargs='?', type=str, help='Path all\'immagine da analizzare')
    parser.add_argument('--batch', action='store_true', help='Analizza multiple immagini')
    parser.add_argument('--test', action='store_true', help='Esegui test completo')
    parser.add_argument('--output', type=str, help='Salva risultati in file JSON')

    args = parser.parse_args()

    if args.test:
        test_exif_parser()
        return

    if not args.image_path:
        print("❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙")
        print("📸 EXIF/GPS Parser - Megatool")
        print("❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙❙")
        print("Usa --test per test completo o specifica un'immagine con --image_path")
        print("Esempio: python3 exif_parser.py mia_foto.jpg")
        return

    if args.batch:
        # Batch processing
        image_paths = args.image_path.split(',')
        results = batch_parse_images(image_paths)
    else:
        # Singola immagine
        parser = EXIFParser(args.image_path)
        results = [{
            'image_path': args.image_path,
            'image_info': parser.get_image_info(),
            'camera_info': parser.get_camera_info(),
            'exif_datetime': parser.get_exif_datetime(),
            'coordinates': parser.get_coordinates(),
            'gps_data': parser.get_gps_data(),
            'all_exif': parser.get_all_exif()
        }]

    # Output
    if args.output:
        import json
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"✅ Risultati salvati in {args.output}")
    else:
        import json
        print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()