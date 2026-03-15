import requests
from bs4 import BeautifulSoup
from datetime import datetime
import math
import re
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

# ==================== OPTYMALIZACJE ====================
# 1. Connection pooling - reuse HTTP connections
# 2. Concurrent requests - pobierz wiele stron naraz
# 3. Streaming - szybsze parsowanie
# 4. Keep-alive - utrzymuj połączenie
# 5. Request timeout - szybciej przerwij jeśli coś nie idzie

def get_optimized_session():
    """Tworzy sesję HTTP z optimalizacjami"""
    session = requests.Session()
    
    # Keep-alive i pool connections
    adapter = requests.adapters.HTTPAdapter(
        pool_connections=20,  # Liczba połączeń do jednego hosta
        pool_maxsize=20,      # Maks. połączenia w puli
        max_retries=1         # Retry jeśli bład
    )
    session.mount('https://', adapter)
    session.mount('http://', adapter)
    
    # User agent
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept-Encoding': 'gzip, deflate',  # Kompresja
        'Connection': 'keep-alive',           # Utrzymuj połączenie
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
    })
    
    return session

def extract_path_from_url(url):
    """Ekstrahuje ścieżkę z URL i konwertuje na nazwę pliku"""
    match = re.search(r'chomikuj\.pl/(.+)', url)
    if match:
        path = match.group(1)
        filename_base = path.replace('/', '_').split(',')[0]  # Usuń liczby stron
        return filename_base
    return "plik"

def get_file_count_from_page(url, session):
    """Pobiera liczbę plików i stron"""
    try:
        response = session.get(url, timeout=10)  # Timeout 10 sekund
        if response.status_code != 200:
            print(f"❌ Błąd HTTP: {response.status_code}")
            return None, None
        
        soup = BeautifulSoup(response.text, 'html.parser')
        file_info_frame = soup.find('div', class_='fileInfoSmallFrame')
        
        if file_info_frame:
            p_tag = file_info_frame.find('p')
            if p_tag:
                spans = p_tag.find_all('span', class_='bold')
                if spans:
                    file_count_text = spans[0].text.strip()
                    try:
                        file_count = int(file_count_text)
                        num_pages = math.ceil(file_count / 30)
                        print(f"✓ Znaleziono {file_count} plików ({num_pages} stron)")
                        return file_count, num_pages
                    except ValueError:
                        print(f"❌ Nie można sparsować liczby: {file_count_text}")
                        return None, None
        
        print("❌ Brak elementu fileInfoSmallFrame")
        return None, None
        
    except Exception as e:
        print(f"❌ Błąd: {e}")
        return None, None

def get_file_list(url, session):
    """Pobiera listę plików z danej strony"""
    try:
        response = session.get(url, timeout=10)
        if response.status_code != 200:
            return []
        
        soup = BeautifulSoup(response.text, 'html.parser')
        files = soup.find_all('div', class_='fileItemContainer')
        
        file_list = []
        for file_info in files:
            # Rozmiar
            size_tag_div = file_info.find('div', class_='fileinfo tab')
            size = 'brak danych'
            if size_tag_div:
                size_tag = size_tag_div.find_all('span')
                size = size_tag[0].text.strip() if size_tag else 'brak danych'
            
            # Nazwa
            title_tag = file_info.find('h3')
            if title_tag:
                link_tag = title_tag.find('a')
                if link_tag:
                    title_with_extension = link_tag.text.strip()
                    try:
                        title = title_with_extension.rsplit('.', 1)[0]
                        extension = title_with_extension.rsplit('.', 1)[-1]
                    except IndexError:
                        title = title_with_extension
                        extension = 'brak'
                    
                    formatted_entry = f"{title_with_extension} ({size})"
                    file_list.append((title, extension, size, formatted_entry))
        
        return file_list
    except Exception as e:
        print(f"❌ Błąd pobierania: {e}")
        return []

def size_to_bytes(size):
    """Konwertuje rozmiar na bajty"""
    if size == 'brak danych':
        return float('inf')
    
    try:
        size_normalized = size.replace(',', '.')
        parts = size_normalized.split()
        if len(parts) != 2:
            return float('inf')
        
        num = float(parts[0])
        unit = parts[1].upper()
        
        units = {
            'B': 1,
            'KB': 1024,
            'MB': 1024 * 1024,
            'GB': 1024 * 1024 * 1024,
            'TB': 1024 * 1024 * 1024 * 1024
        }
        
        return num * units.get(unit, float('inf'))
    except (ValueError, AttributeError):
        return float('inf')

def download_files_from_folder(url, session=None, sort_options=None, username=None):
    """
    Core function to download file list from a folder (modular).
    Returns list of files or None if failed.
    """
    if sort_options is None: sort_options = ['1']
    
    if not url.startswith('http'):
        url = 'https://' + url
        
    # Use existing session or create new
    local_session = False
    if session is None:
        print("\n⚙️ Inicjalizacja sesji...")
        session = get_optimized_session()
        local_session = True

    # Login check (if session was passed, we assume it might be logged in)
    
    print(f"📊 Pobieranie informacji z: {url}")
    file_count, num_pages = get_file_count_from_page(url, session)
    
    if file_count is None or num_pages is None:
        print("❌ Nie można kontynuować dla tego folderu.")
        if local_session: session.close()
        return None

    # ==================== RÓWNOLEGŁY POBÓR STRON ====================
    print(f"\n⚡ Pobieranie {num_pages} stron równolegle...")
    
    all_files = []
    start_time = time.time()
    
    # Używaj ThreadPoolExecutor do równoległego pobierania
    with ThreadPoolExecutor(max_workers=10) as executor:  # 10 równoczesnych żądań
        # Przygotuj wszystkie URLe
        urls = []
        for page in range(1, num_pages + 1):
            page_url = f'{url},{page}' if page > 1 else url
            urls.append((page, page_url))
        
        # Wyślij wszystkie żądania
        futures = {
            executor.submit(get_file_list, page_url, session): page 
            for page, page_url in urls
        }
        
        # Zbieraj wyniki
        completed = 0
        for future in as_completed(futures):
            page = futures[future]
            try:
                file_list = future.result()
                all_files.extend([f for f in file_list if "brak danych" not in f[2]])
                completed += 1
                progress = (completed / num_pages) * 100
                print(f"  Postęp: {completed}/{num_pages} ({progress:.1f}%) ", end='\r')
            except Exception as e:
                print(f"❌ Błąd strona {page}: {e}")
    
    elapsed = time.time() - start_time
    print(f"\n✓ Pobrano {len(all_files)} plików w {elapsed:.2f}s")
    
    # Zapis plików
    print("\n💾 Tworzenie plików...")
    
    base_filename = extract_path_from_url(url)
    date_str = datetime.now().strftime('%Y%m%d')
    output_files = []
    
    if '1' in sort_options:
        name_file = f"{base_filename}_name-{len(all_files)}_{date_str}.txt"
        sorted_files = sorted(all_files, key=lambda x: x[0].lower())
        with open(name_file, 'w', encoding='utf-8') as f:
            f.write(f"URL: {url}\n")
            f.write(f"Użytkownik: {username or 'Brak'}\n")
            f.write(f"Liczba plików: {len(all_files)}\n")
            f.write(f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Sortowanie: Alfabetycznie\n")
            f.write("=" * 60 + "\n\n")
            for entry in sorted_files:
                f.write(f"{entry[3]}\n")
        print(f"✓ {name_file}")
        output_files.append(name_file)
    
    if '2' in sort_options:
        type_file = f"{base_filename}_type-{len(all_files)}_{date_str}.txt"
        sorted_files = sorted(all_files, key=lambda x: x[1].lower())
        with open(type_file, 'w', encoding='utf-8') as f:
            f.write(f"URL: {url}\n")
            f.write(f"Użytkownik: {username or 'Brak'}\n")
            f.write(f"Liczba plików: {len(all_files)}\n")
            f.write(f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Sortowanie: Rozszerzenie\n")
            f.write("=" * 60 + "\n\n")
            for entry in sorted_files:
                f.write(f"{entry[3]}\n")
        print(f"✓ {type_file}")
        output_files.append(type_file)
    
    if '3' in sort_options:
        size_file = f"{base_filename}_size-{len(all_files)}_{date_str}.txt"
        sorted_files = sorted(all_files, key=lambda x: size_to_bytes(x[2]))
        with open(size_file, 'w', encoding='utf-8') as f:
            f.write(f"URL: {url}\n")
            f.write(f"Użytkownik: {username or 'Brak'}\n")
            f.write(f"Liczba plików: {len(all_files)}\n")
            f.write(f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Sortowanie: Rozmiar\n")
            f.write("=" * 60 + "\n\n")
            for entry in sorted_files:
                f.write(f"{entry[3]}\n")
        print(f"✓ {size_file}")
        output_files.append(size_file)

    if local_session:
        session.close()

    return all_files

def main():
    """Główna funkcja z optymalizacjami na użytek standalone"""
    
    print("=" * 60)
    print("POBIERACZ LISTY PLIKÓW Z CHOMIKUJ.PL [ZOPTYMALIZOWANY]")
    print("=" * 60)
    print()
    
    # Wczytaj URL
    base_url = input("Podaj URL (np. https://chomikuj.pl/user/folder): ").strip()
    
    # Login (opcjonalnie) - WE NEED SESSION HERE TO LOGIN BEFORE CALLING WORKER
    username = input("\n👤 Login (Enter by pominąć): ").strip()
    password = input("🔑 Hasło (Enter by pominąć): ").strip() if username else ""
    
    session = get_optimized_session()
    
    if username and password:
        print("🔓 Próba logowania...")
        try:
            login_url = 'https://chomikuj.pl/action/Login/TopBarLogin'
            session.post(login_url, data={'Login': username, 'Password': password}, timeout=10)
            print("✓ Zalogowano!")
        except Exception as e:
            print(f"⚠️ Błąd logowania: {e}")

    # Sortowanie
    print("\n📋 Sortowanie:")
    print("1. Alfabetycznie | 2. Rozszerzenie | 3. Rozmiar")
    sort_options = input("Wybierz (np. 1 2 3): ").strip().split()
    sort_options = [x for x in sort_options if x in ['1', '2', '3']] or ['1']

    # Call worker
    try:
        download_files_from_folder(base_url, session=session, sort_options=sort_options, username=username)
    finally:
        session.close()
    
    print("\n" + "=" * 60)
    print(f"✅ Gotowe!")
    print("=" * 60)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️ Program przerwany.")
    except Exception as e:
        print(f"\n❌ Błąd: {e}")
