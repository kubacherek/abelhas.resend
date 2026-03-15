#!/usr/bin/env python3
"""
File Resizer - Uniwersalny program do zmiany rozmiaru plików
Główna funkcja: zmiana nazwy plików + zmiana rozmiaru
BEZ domyślnego kopiowania plików - oszczędzanie miejsca na dysku
"""

import os
import sys
import json
import argparse
import shutil
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Tuple


class FileResizer:
    """Klasa do zarządzania zmianą rozmiaru plików i ich nazw"""
    
    MARKER = b'UNIQUE_MARKER_FILE_RESIZER'
    METADATA_FILE = '.file_resizer_metadata.json'
    VERSIONS_DIR = '.file_resizer_versions'
    LOG_FILE = '.file_resizer_log.csv'
    
    def __init__(self, directory, min_size=0, max_size=None, data_size=100, 
                 suffix='_r3slz3d', recursive=False, keep_versions=False, verbose=True):
        """
        Inicjalizacja
        
        Args:
            directory: ścieżka do folderu
            min_size: minimalny rozmiar pliku w MB (0 = bez limitu)
            max_size: maksymalny rozmiar pliku w MB (None = bez limitu)
            data_size: rozmiar dodawanego padowania w MB (domyślnie 100)
            suffix: fraza dodawana do nazwy pliku (domyślnie _r3slz3d)
            recursive: czy przetwarzać podfoldery
            keep_versions: czy kopiować pliki do .file_resizer_versions (domyślnie False!)
            verbose: wyświetlanie szczegółowych informacji
        """
        self.directory = Path(directory).resolve()
        self.min_size = min_size * 1024 * 1024
        self.max_size = max_size * 1024 * 1024 if max_size else None
        self.data_size = data_size * 1024 * 1024
        self.suffix = suffix
        self.recursive = recursive
        self.keep_versions = keep_versions
        self.verbose = verbose
        self.metadata_path = self.directory / self.METADATA_FILE
        self.versions_dir = self.directory / self.VERSIONS_DIR
        self.log_path = self.directory / self.LOG_FILE
        
        if not self.directory.exists():
            raise ValueError(f"Folder nie istnieje: {self.directory}")
        
        # Utwórz katalog do przechowywania wersji TYLKO jeśli keep_versions=True
        if self.keep_versions:
            self.versions_dir.mkdir(exist_ok=True)
        
        self._load_metadata()
        self._init_log()
    
    def _load_metadata(self):
        """Załaduj metadane"""
        if self.metadata_path.exists():
            try:
                with open(self.metadata_path, 'r', encoding='utf-8') as f:
                    self.metadata = json.load(f)
            except Exception as e:
                self._log_msg(f"Błąd przy wczytywaniu metadanych: {e}", error=True)
                self.metadata = {}
        else:
            self.metadata = {}
    
    def _save_metadata(self):
        """Zapisz metadane"""
        try:
            with open(self.metadata_path, 'w', encoding='utf-8') as f:
                json.dump(self.metadata, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self._log_msg(f"Błąd przy zapisywaniu metadanych: {e}", error=True)
    
    def _init_log(self):
        """Inicjalizuj plik logu"""
        if not self.log_path.exists():
            with open(self.log_path, 'w', encoding='utf-8', newline='') as f:
                f.write("timestamp,operation,filename,original_size,new_size,status\n")
    
    def _write_log(self, operation, filename, original_size, new_size, status):
        """Zapisz wpis w logu"""
        try:
            with open(self.log_path, 'a', encoding='utf-8', newline='') as f:
                timestamp = datetime.now().isoformat()
                f.write(f"{timestamp},{operation},{filename},{original_size},{new_size},{status}\n")
        except Exception as e:
            self._log_msg(f"Błąd przy zapisywaniu do logu: {e}", error=True)
    
    def _log_msg(self, message, error=False):
        """Wyświetl komunikat"""
        if self.verbose:
            prefix = "[BŁĄD]" if error else "[INFO]"
            print(f"{prefix} {message}")
    
    def _should_process_file(self, file_size):
        """Sprawdź czy plik spełnia kryteria rozmiaru"""
        if self.min_size > 0 and file_size < self.min_size:
            return False
        if self.max_size and file_size > self.max_size:
            return False
        return True
    
    def _format_size(self, size_bytes):
        """Sformatuj rozmiar pliku"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024
        return f"{size_bytes:.2f} TB"
    
    def _get_new_filename(self, filename, action='enlarge'):
        """Zmień nazwę pliku przez dodanie/usunięcie suffixu"""
        name = Path(filename)
        stem = name.stem
        extension = name.suffix
        
        if action == 'enlarge':
            # Dodaj sufiks przed rozszerzeniem
            if self.suffix not in stem:
                new_stem = f"{stem}{self.suffix}"
                return f"{new_stem}{extension}"
        elif action == 'restore':
            # Usuń sufiks
            if self.suffix in stem:
                new_stem = stem.replace(self.suffix, '')
                return f"{new_stem}{extension}"
        
        return filename
    
    def _get_files_to_process(self):
        """Pobierz listę plików do przetworzenia"""
        files = []
        
        if self.recursive:
            # Rekursywne przeszukiwanie
            for root, dirs, filenames in os.walk(self.directory):
                # Pomiń katalog z wersjami
                dirs[:] = [d for d in dirs if d != self.VERSIONS_DIR]
                
                for filename in filenames:
                    if filename.startswith('.'):
                        continue
                    file_path = Path(root) / filename
                    files.append(file_path)
        else:
            # Tylko pliki w głównym folderze
            for file_path in self.directory.iterdir():
                if file_path.is_file() and not file_path.name.startswith('.'):
                    files.append(file_path)
        
        return sorted(files)
    
    def _save_version(self, file_path, action):
        """Zapisz wersję pliku w katalog wersji (TYLKO jeśli keep_versions=True)"""
        if not self.keep_versions:
            return None
        
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            version_name = f"{file_path.stem}_{action}_{timestamp}{file_path.suffix}"
            version_path = self.versions_dir / version_name
            shutil.copy2(file_path, version_path)
            return version_path
        except Exception as e:
            self._log_msg(f"Błąd przy zapisywaniu wersji: {e}", error=True)
            return None
    
    def enlarge_files(self, dry_run=False):
        """Zwiększ rozmiar plików i zmień ich nazwy"""
        enlarged_count = 0
        skipped_count = 0
        failed_count = 0
        report = []
        
        print("\n" + "="*70)
        print("ZWIĘKSZANIE ROZMIARU PLIKÓW I ZMIANA NAZW")
        if not self.keep_versions:
            print("[DOMYŚLNY TRYB - BEZ KOPII ZAPASOWYCH]")
        else:
            print("[WERSJONOWANIE WŁĄCZONE - KOPIE BĘDĄ ZAPISANE]")
        print("="*70)
        
        files = self._get_files_to_process()
        
        if not files:
            print("Brak plików do przetworzenia")
            return 0, report
        
        # Faza planowania (dry-run)
        print("\n--- FAZA PLANOWANIA ---\n")
        
        operations = []
        for file_path in files:
            file_size = file_path.stat().st_size
            
            if not self._should_process_file(file_size):
                print(f"  ⊘ {file_path.name} (rozmiar {self._format_size(file_size)} poza zakresem)")
                skipped_count += 1
                continue
            
            # Sprawdź czy plik jest już zwiększony
            if file_path.name in self.metadata and self.metadata[file_path.name].get('enlarged'):
                print(f"  ⊘ {file_path.name} (już zwiększony)")
                skipped_count += 1
                continue
            
            # Przygotuj nową nazwę
            new_name = self._get_new_filename(file_path.name, 'enlarge')
            new_path = file_path.parent / new_name
            
            new_size = file_size + self.data_size
            
            print(f"  ✓ {file_path.name}")
            print(f"    → {new_name}")
            print(f"    Rozmiar: {self._format_size(file_size)} → {self._format_size(new_size)}")
            
            operations.append({
                'file_path': file_path,
                'new_path': new_path,
                'file_size': file_size,
                'new_size': new_size,
                'original_name': file_path.name,
                'new_name': new_name
            })
        
        if not operations:
            print("Brak plików do przetworzenia")
            print("="*70 + "\n")
            return 0, report
        
        # Potwierdzenie
        print("\n" + "-"*70)
        print(f"Pliki do przetworzenia: {len(operations)}")
        print(f"Całkowity rozmiar dodanego padowania: {self._format_size(len(operations) * self.data_size)}")
        if self.keep_versions:
            print(f"[UWAGA] Kopie zapasowe zajmą dodatkowe: {self._format_size(sum(op['file_size'] for op in operations))}")
        print("-"*70)
        
        if dry_run:
            print("\n[TRYB TESTOWY] Operacje nie są wykonywane")
            print("="*70 + "\n")
            return len(operations), operations
        
        confirm = input("\nCzy chcesz kontynuować? (tak/t/yes/y): ").strip().lower()
        if confirm not in ['tak', 't', 'yes', 'y']:
            print("Anulowano")
            print("="*70 + "\n")
            return 0, report
        
        # Faza wykonania
        print("\n--- FAZA WYKONANIA ---\n")
        
        for op in operations:
            try:
                file_path = op['file_path']
                new_path = op['new_path']
                file_size = op['file_size']
                new_size = op['new_size']
                
                # Zapisz wersję TYLKO jeśli keep_versions=True
                version_path = self._save_version(file_path, 'enlarged')
                
                # Dodaj padding
                self._add_padding(file_path, self.data_size)
                
                # Zmień nazwę i przenieś
                if file_path != new_path:
                    file_path.rename(new_path)
                
                enlarged_count += 1
                
                # Zaktualizuj metadane
                self.metadata[op['new_name']] = {
                    'enlarged': True,
                    'original_size': file_size,
                    'original_name': op['original_name'],
                    'padding_size': self.data_size,
                    'version': str(version_path) if version_path else None,
                    'timestamp': datetime.now().isoformat()
                }
                self._save_metadata()
                
                # Zapisz do logu
                self._write_log('ENLARGE', op['new_name'], file_size, new_size, 'SUCCESS')
                
                print(f"✓ {op['original_name']} → {op['new_name']}")
                print(f"  Rozmiar: {self._format_size(file_size)} → {self._format_size(new_size)}")
                
                report.append({
                    'operation': 'ENLARGE',
                    'original_name': op['original_name'],
                    'new_name': op['new_name'],
                    'original_size': file_size,
                    'new_size': new_size,
                    'status': 'SUCCESS'
                })
                
            except Exception as e:
                failed_count += 1
                self._log_msg(f"Błąd przy przetwarzaniu {op['original_name']}: {e}", error=True)
                self._write_log('ENLARGE', op['original_name'], op['file_size'], 0, f'ERROR: {e}')
                report.append({
                    'operation': 'ENLARGE',
                    'original_name': op['original_name'],
                    'new_name': op['new_name'],
                    'original_size': op['file_size'],
                    'new_size': 0,
                    'status': f'ERROR: {e}'
                })
        
        print("\n" + "="*70)
        print(f"Zakończono: Zwiększono {enlarged_count}, pominięto {skipped_count}, błędy {failed_count}")
        print("="*70 + "\n")
        
        return enlarged_count, report
    
    def restore_files(self, dry_run=False):
        """Przywróć rozmiar plików i zmień ich nazwy"""
        restored_count = 0
        skipped_count = 0
        failed_count = 0
        report = []
        
        print("\n" + "="*70)
        print("PRZYWRACANIE ROZMIARU PLIKÓW I ZMIANA NAZW")
        print("="*70)
        
        files = self._get_files_to_process()
        
        if not files:
            print("Brak plików do przetworzenia")
            return 0, report
        
        # Faza planowania
        print("\n--- FAZA PLANOWANIA ---\n")
        
        operations = []
        for file_path in files:
            if file_path.name not in self.metadata or not self.metadata[file_path.name].get('enlarged'):
                continue
            
            metadata = self.metadata[file_path.name]
            original_size = metadata['original_size']
            original_name = metadata['original_name']
            
            # Przygotuj nową nazwę
            new_name = self._get_new_filename(file_path.name, 'restore')
            new_path = file_path.parent / new_name
            
            current_size = file_path.stat().st_size
            
            print(f"  ✓ {file_path.name}")
            print(f"    → {new_name}")
            print(f"    Rozmiar: {self._format_size(current_size)} → {self._format_size(original_size)}")
            
            operations.append({
                'file_path': file_path,
                'new_path': new_path,
                'original_size': original_size,
                'current_size': current_size,
                'original_name': original_name,
                'new_name': new_name,
                'current_name': file_path.name
            })
        
        if not operations:
            print("Brak plikow do przywrócenia")
            print("="*70 + "\n")
            return 0, report
        
        # Potwierdzenie
        print("\n" + "-"*70)
        print(f"Pliki do przywrócenia: {len(operations)}")
        total_removed = sum(op['current_size'] - op['original_size'] for op in operations)
        print(f"Całkowity rozmiar który będzie usunięty: {self._format_size(total_removed)}")
        print(f"Zostanie zwolnione miejsca na dysku: {self._format_size(total_removed)}")
        print("-"*70)
        
        if dry_run:
            print("\n[TRYB TESTOWY] Operacje nie są wykonywane")
            print("="*70 + "\n")
            return len(operations), operations
        
        confirm = input("\nCzy chcesz kontynuować? (tak/t/yes/y): ").strip().lower()
        if confirm not in ['tak', 't', 'yes', 'y']:
            print("Anulowano")
            print("="*70 + "\n")
            return 0, report
        
        # Faza wykonania
        print("\n--- FAZA WYKONANIA ---\n")
        
        for op in operations:
            try:
                file_path = op['file_path']
                new_path = op['new_path']
                original_size = op['original_size']
                current_size = op['current_size']
                
                # Zapisz wersję TYLKO jeśli keep_versions=True
                version_path = self._save_version(file_path, 'restored')
                
                # Usuń padding
                self._remove_padding(file_path, original_size)
                
                # Zmień nazwę i przenieś
                if file_path != new_path:
                    file_path.rename(new_path)
                
                restored_count += 1
                
                # Zaktualizuj metadane
                self.metadata[op['new_name']] = {
                    'enlarged': False,
                    'original_size': original_size,
                    'padding_size': 0,
                    'version': str(version_path) if version_path else None,
                    'timestamp': datetime.now().isoformat()
                }
                self._save_metadata()
                
                # Zapisz do logu
                self._write_log('RESTORE', op['new_name'], current_size, original_size, 'SUCCESS')
                
                print(f"✓ {op['current_name']} → {op['new_name']}")
                print(f"  Rozmiar: {self._format_size(current_size)} → {self._format_size(original_size)}")
                
                report.append({
                    'operation': 'RESTORE',
                    'current_name': op['current_name'],
                    'new_name': op['new_name'],
                    'current_size': current_size,
                    'restored_size': original_size,
                    'status': 'SUCCESS'
                })
                
            except Exception as e:
                failed_count += 1
                self._log_msg(f"Błąd przy przywracaniu {op['current_name']}: {e}", error=True)
                self._write_log('RESTORE', op['current_name'], op['current_size'], 0, f'ERROR: {e}')
                report.append({
                    'operation': 'RESTORE',
                    'current_name': op['current_name'],
                    'new_name': op['new_name'],
                    'current_size': op['current_size'],
                    'restored_size': 0,
                    'status': f'ERROR: {e}'
                })
        
        print("\n" + "="*70)
        print(f"Zakończono: Przywrócono {restored_count}, pominięto {skipped_count}, błędy {failed_count}")
        print(f"Zwolniono miejsca: {self._format_size(sum(op['current_size'] - op['original_size'] for op in [o for r in [report] for o in r if isinstance(r, list)]))}")
        print("="*70 + "\n")
        
        return restored_count, report
    
    def show_status(self):
        """Wyświetl status plików"""
        print("\n" + "="*70)
        print("STATUS PLIKÓW")
        print("="*70)
        
        if not self.metadata:
            print("Brak przetworzonych plików")
            print("="*70 + "\n")
            return
        
        for filename, info in sorted(self.metadata.items()):
            status = "✓ Zwiększony" if info.get('enlarged') else "○ Normalny"
            original = self._format_size(info.get('original_size', 0))
            padding = self._format_size(info.get('padding_size', 0))
            
            print(f"\n{filename}")
            print(f"  Status: {status}")
            print(f"  Oryginalny rozmiar: {original}")
            if info.get('padding_size'):
                print(f"  Padding: {padding}")
            print(f"  Zmieniony: {info.get('timestamp', 'N/A')}")
        
        print("\n" + "="*70 + "\n")
    
    def show_log(self):
        """Wyświetl plik logu"""
        print("\n" + "="*70)
        print("PLIK LOGU")
        print("="*70 + "\n")
        
        if self.log_path.exists():
            with open(self.log_path, 'r', encoding='utf-8') as f:
                print(f.read())
        else:
            print("Log jest pusty")
        
        print("="*70 + "\n")
    
    def clean_versions(self):
        """Usuń katalog z wersjami (jeśli istnieje)"""
        if self.versions_dir.exists():
            try:
                shutil.rmtree(self.versions_dir)
                print(f"✓ Usunięto katalog wersji: {self.versions_dir}")
                return True
            except Exception as e:
                print(f"Błąd przy usuwaniu katalogu: {e}")
                return False
        else:
            print("Katalog wersji nie istnieje")
            return False
    
    def get_disk_usage(self):
        """Pokaż zużycie miejsca na dysku"""
        total_original = 0
        total_with_padding = 0
        total_versions = 0
        
        for filename, info in self.metadata.items():
            if info.get('enlarged'):
                total_original += info.get('original_size', 0)
                total_with_padding += info.get('original_size', 0) + info.get('padding_size', 0)
        
        if self.versions_dir.exists():
            for file_path in self.versions_dir.rglob('*'):
                if file_path.is_file():
                    total_versions += file_path.stat().st_size
        
        print("\n" + "="*70)
        print("ZUŻYCIE MIEJSCA NA DYSKU")
        print("="*70)
        print(f"Całkowity rozmiar oryginalnych plików: {self._format_size(total_original)}")
        print(f"Całkowity rozmiar z padding: {self._format_size(total_with_padding)}")
        print(f"Dodatkowe miejsce użyte: {self._format_size(total_with_padding - total_original)}")
        if total_versions > 0:
            print(f"Miejsce zajęte przez wersje: {self._format_size(total_versions)}")
        print("="*70 + "\n")
    
    def _add_padding(self, file_path, padding_size):
        """Dodaj padding do pliku"""
        with open(file_path, 'ab') as f:
            f.write(self.MARKER)
            padding = padding_size - len(self.MARKER)
            if padding > 0:
                f.write(b'\x00' * padding)
    
    def _remove_padding(self, file_path, original_size):
        """Usuń padding z pliku"""
        with open(file_path, 'r+b') as f:
            f.truncate(original_size)


def get_directory_input(current_dir=None):
    """Pobierz ścieżkę folderu z podpowiedziami"""
    print("\n--- Wybór Folderu ---\n")
    
    if not current_dir:
        current_dir = Path.cwd()
    else:
        current_dir = Path(current_dir)
    
    while True:
        print(f"Bieżąca lokalizacja: {current_dir}")
        print("\nDostępne foldery:")
        
        try:
            subdirs = sorted([d.name for d in current_dir.iterdir() if d.is_dir() and not d.name.startswith('.')])
            
            if not subdirs:
                print("  (brak podfolderów)")
            else:
                for i, subdir in enumerate(subdirs[:10], 1):
                    print(f"  {i}. {subdir}")
                if len(subdirs) > 10:
                    print(f"  ... i {len(subdirs) - 10} więcej")
        except:
            print("  (nie można wyświetlić)")
        
        print("\nOpcje:")
        print("  (wpisz numer aby wejść do folderu)")
        print("  (wpisz pełną ścieżkę)")
        print("  (wpisz '.' aby potwierdzić bieżącą lokalizację)")
        print("  (wpisz '..' aby wrócić do folderu nadrzędnego)")
        
        user_input = input("\nWprowadź: ").strip()
        
        if not user_input:
            continue
        
        if user_input == '.':
            if current_dir.is_dir():
                return str(current_dir)
        
        elif user_input == '..':
            parent = current_dir.parent
            if parent != current_dir:
                current_dir = parent
        
        elif user_input.isdigit():
            try:
                idx = int(user_input) - 1
                subdirs = sorted([d for d in current_dir.iterdir() if d.is_dir() and not d.name.startswith('.')])
                if 0 <= idx < len(subdirs):
                    current_dir = subdirs[idx]
                else:
                    print("Błąd: Nieprawidłowy numer")
            except:
                print("Błąd: Nieprawidłowy numer")
        
        else:
            new_path = Path(user_input).resolve() if user_input.startswith('/') or user_input.startswith('~') else current_dir / user_input
            
            if new_path.is_dir():
                return str(new_path)
            else:
                print(f"Błąd: Folder nie istnieje: {new_path}")


def interactive_menu():
    """Interaktywne menu"""
    directory = None
    min_size = 0
    max_size = None
    data_size = 100
    suffix = '_r3slz3d'
    recursive = False
    keep_versions = False
    
    print("\n" + "="*70)
    print("FILE RESIZER - MENU GŁÓWNE")
    print("="*70)
    
    while True:
        print("\n--- PARAMETRY BIEŻĄCE ---")
        print(f"  Folder: {directory if directory else 'nie ustawiony'}")
        print(f"  Sufiks nazwy: {suffix}")
        print(f"  Rozmiar padowania: {data_size} MB")
        print(f"  Min/Max rozmiar: {min_size} MB / {'brak' if max_size is None else max_size} MB")
        print(f"  Rekursywnie: {'Tak' if recursive else 'Nie'}")
        print(f"  Kopie zapasowe: {'Tak' if keep_versions else 'Nie (oszczędza miejsce!)'}")
        
        print("\n--- DOSTĘPNE OPERACJE ---")
        print("1. Zwiększ rozmiar plików")
        print("2. Przywróć rozmiar plików")
        print("3. Pokaż status")
        print("4. Pokaż log")
        print("5. Zużycie miejsca na dysku")
        print("6. Zmień parametry")
        print("7. Tryb testowy (dry-run)")
        print("8. Usuń kopie zapasowe")
        print("0. Wyjście")
        print("-"*70)
        
        choice = input("\nWybierz operację (0-8): ").strip()
        
        if choice == '1':
            if not directory:
                print("Błąd: Najpierw wybierz folder (opcja 6)")
                continue
            
            resizer = FileResizer(directory, min_size, max_size, data_size, suffix, recursive, keep_versions)
            resizer.enlarge_files()
        
        elif choice == '2':
            if not directory:
                print("Błąd: Najpierw wybierz folder (opcja 6)")
                continue
            
            confirm = input("Czy na pewno chcesz przywrócić rozmiar? (tak/t/yes/y): ").strip().lower()
            if confirm in ['tak', 't', 'yes', 'y']:
                resizer = FileResizer(directory, min_size, max_size, data_size, suffix, recursive, keep_versions)
                resizer.restore_files()
        
        elif choice == '3':
            if not directory:
                print("Błąd: Najpierw wybierz folder (opcja 6)")
                continue
            
            resizer = FileResizer(directory, min_size, max_size, data_size, suffix, recursive, keep_versions)
            resizer.show_status()
        
        elif choice == '4':
            if not directory:
                print("Błąd: Najpierw wybierz folder (opcja 6)")
                continue
            
            resizer = FileResizer(directory, min_size, max_size, data_size, suffix, recursive, keep_versions)
            resizer.show_log()
        
        elif choice == '5':
            if not directory:
                print("Błąd: Najpierw wybierz folder (opcja 6)")
                continue
            
            resizer = FileResizer(directory, min_size, max_size, data_size, suffix, recursive, keep_versions)
            resizer.get_disk_usage()
        
        elif choice == '6':
            print("\n--- ZMIEŃ PARAMETRY ---")
            
            dir_change = input("Zmienić folder? (tak/nie) [nie]: ").strip().lower()
            if dir_change in ['tak', 't', 'yes', 'y']:
                directory = get_directory_input(directory)
                print(f"✓ Folder ustawiony na: {directory}")
            
            suffix_input = input(f"Sufiks nazwy pliku [{suffix}]: ").strip()
            if suffix_input:
                suffix = suffix_input
            
            min_size_input = input(f"Minimalny rozmiar pliku (MB) [{min_size}]: ").strip()
            if min_size_input:
                min_size = int(min_size_input)
            
            max_size_input = input(f"Maksymalny rozmiar pliku (MB) [{'brak' if max_size is None else max_size}]: ").strip()
            if max_size_input:
                max_size = int(max_size_input)
            else:
                max_size = None
            
            data_size_input = input(f"Rozmiar padowania (MB) [{data_size}]: ").strip()
            if data_size_input:
                data_size = int(data_size_input)
            
            recursive_input = input(f"Przetwarzać podfoldery? (tak/nie) [{'tak' if recursive else 'nie'}]: ").strip().lower()
            if recursive_input in ['tak', 't', 'yes', 'y']:
                recursive = True
            elif recursive_input in ['nie', 'n', 'no']:
                recursive = False
            
            keep_versions_input = input(f"Tworzyć kopie zapasowe? (tak/nie) [{'tak' if keep_versions else 'nie - oszczędza miejsce!'}]: ").strip().lower()
            if keep_versions_input in ['tak', 't', 'yes', 'y']:
                keep_versions = True
            elif keep_versions_input in ['nie', 'n', 'no']:
                keep_versions = False
            
            print("✓ Parametry zmienione")
        
        elif choice == '7':
            if not directory:
                print("Błąd: Najpierw wybierz folder (opcja 6)")
                continue
            
            print("\n--- TRYB TESTOWY (DRY-RUN) ---")
            print("1. Podgląd zwiększenia rozmiaru")
            print("2. Podgląd przywrócenia rozmiaru")
            
            dry_choice = input("Wybierz: ").strip()
            
            resizer = FileResizer(directory, min_size, max_size, data_size, suffix, recursive, keep_versions)
            
            if dry_choice == '1':
                count, ops = resizer.enlarge_files(dry_run=True)
                print(f"\nPodsumowanie: {count} plików będzie przetworzonych")
            elif dry_choice == '2':
                count, ops = resizer.restore_files(dry_run=True)
                print(f"\nPodsumowanie: {count} plików będzie przetworzonych")
        
        elif choice == '8':
            if not directory:
                print("Błąd: Najpierw wybierz folder (opcja 6)")
                continue
            
            confirm = input("Czy chcesz usunąć kopie zapasowe? (tak/nie): ").strip().lower()
            if confirm in ['tak', 't', 'yes', 'y']:
                resizer = FileResizer(directory, min_size, max_size, data_size, suffix, recursive, keep_versions)
                resizer.clean_versions()
        
        elif choice == '0':
            print("\nDo widzenia!")
            break
        
        else:
            print("Błąd: Nieprawidłowa opcja!")


def main():
    """Główna funkcja"""
    parser = argparse.ArgumentParser(
        description='File Resizer - Zmiana rozmiaru plików i ich nazw (BEZ kopii zapasowych domyślnie)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Przykłady użycia:
  python3 file_resizer_v3.py
  python3 file_resizer_v3.py -d /path/to/folder -e
  python3 file_resizer_v3.py -d /path/to/folder -r
  python3 file_resizer_v3.py -d /path/to/folder -e -a 50
  python3 file_resizer_v3.py -d /path/to/folder -e --keep-versions (ze KOPIĄ!)
  python3 file_resizer_v3.py -d /path/to/folder --dry-run -e
        """
    )
    
    parser.add_argument('-d', '--directory', type=str, help='Ścieżka do folderu')
    parser.add_argument('-e', '--enlarge', action='store_true', help='Zwiększ rozmiar plików')
    parser.add_argument('-r', '--restore', action='store_true', help='Przywróć rozmiar plików')
    parser.add_argument('-a', '--attachment-size', type=int, default=100, 
                       help='Rozmiar padowania w MB (domyślnie 100)')
    parser.add_argument('-min', '--min-size', type=int, default=0,
                       help='Minimalny rozmiar pliku w MB (domyślnie 0)')
    parser.add_argument('-max', '--max-size', type=int, default=None,
                       help='Maksymalny rozmiar pliku w MB (domyślnie brak)')
    parser.add_argument('-s', '--suffix', type=str, default='_r3slz3d',
                       help='Sufiks dodawany do nazwy (domyślnie _r3slz3d)')
    parser.add_argument('--recursive', action='store_true', help='Przetwarzaj podfoldery')
    parser.add_argument('--keep-versions', action='store_true', help='Tworzyć kopie zapasowe (domyślnie: nie)')
    parser.add_argument('--dry-run', action='store_true', help='Tryb testowy - nie modyfikuj plików')
    parser.add_argument('--status', action='store_true', help='Pokaż status plików')
    parser.add_argument('--log', action='store_true', help='Pokaż plik logu')
    parser.add_argument('--disk-usage', action='store_true', help='Pokaż zużycie miejsca')
    parser.add_argument('--clean-versions', action='store_true', help='Usuń kopie zapasowe')
    
    args = parser.parse_args()
    
    # Jeśli nie podano żadnych argumentów, uruchom menu interaktywne
    if len(sys.argv) == 1:
        interactive_menu()
        return
    
    # Walidacja
    if not args.directory:
        print("Błąd: Należy podać ścieżkę folderu (-d)")
        parser.print_help()
        sys.exit(1)
    
    if not any([args.enlarge, args.restore, args.status, args.log, args.disk_usage, args.clean_versions]):
        print("Błąd: Należy wybrać operację (-e, -r, -s, --log, --disk-usage lub --clean-versions)")
        parser.print_help()
        sys.exit(1)
    
    try:
        resizer = FileResizer(
            args.directory,
            min_size=args.min_size,
            max_size=args.max_size,
            data_size=args.attachment_size,
            suffix=args.suffix,
            recursive=args.recursive,
            keep_versions=args.keep_versions
        )
        
        if args.enlarge:
            resizer.enlarge_files(dry_run=args.dry_run)
        
        if args.restore:
            resizer.restore_files(dry_run=args.dry_run)
        
        if args.status:
            resizer.show_status()
        
        if args.log:
            resizer.show_log()
        
        if args.disk_usage:
            resizer.get_disk_usage()
        
        if args.clean_versions:
            resizer.clean_versions()
    
    except Exception as e:
        print(f"Błąd: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()