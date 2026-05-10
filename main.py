import os
import math
import aiohttp
import asyncio
import time
import json
import random
import requests
import pyzipper
import subprocess
import gc
import shutil
import async_timeout
import string
from aiohttp import ClientSession

# ==========================================
# CONFIGURATION
# ==========================================
ZIP_PASSWORD = b'aezakmi90A!'
CONCURRENCY = 40
REQUEST_TIMEOUT = 30
RETRIES = 3
RETRY_BACKOFF = 0.6
UA_ROTATE_THRESHOLD = 100
PROXY_FILE = "PROXY.TXT"
ARCHIVE_THRESHOLD = 500
PROXY_CHECK_INTERVAL = 10

# Telegram Credentials
TELEGRAM_BOT_TOKEN = "8172112975:AAEaIi234R8-kaffvL4z56824245S3XxvCM"
TELEGRAM_CHAT_ID = "7439225111"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version=17.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Android 14; Mobile; rv:127.0) Gecko/127.0 Firefox/127.0",
]

# ==========================================
# GLOBAL STATE
# ==========================================
total_tiles = 0
downloaded_tiles = 0
existing_tiles = 0
new_downloaded_tiles = 0
failed_tiles = 0
archived_count = 0
successful_telegram_uploads = 0
current_tile = (0, 0, 0)
download_start_time = None
request_count = 0
current_user_agent = random.choice(USER_AGENTS)

PROXIES = []
PROXY_INDEX = 0
LAST_PROXY_CHECK = 0
PROXY_LOAD_SUCCESS = False
files_to_archive = []

progress_lock = asyncio.Lock()
state_lock = asyncio.Lock()
file_lock = asyncio.Lock()
progress_lockx = 0

# ==========================================
# V2RAY CORE MANAGEMENT
# ==========================================
class V2RayPool:
    """Handles V2Ray API interactions for proxy rotation and management."""
    def __init__(self):
        self.api_url = 'http://127.0.0.1:2017'
        self.headers = self._login()

    def _login(self):
        """Authenticates with the V2Ray API panel."""
        url = f'{self.api_url}/api/login'
        data = {'username': 'zxczxc', 'password': 'zxczxc'}
        try:
            resp = requests.post(url, json=data, verify=False)
            token = resp.json()["data"]['token']
            return {'Authorization': token}
        except Exception as e:
            print(f"Login failed: {e}")
            return {}

    def delete_all(self):
        """Clears all existing server configurations in the panel."""
        try:
            resp = requests.get(f'{self.api_url}/api/touch', headers=self.headers, verify=False).json()
            servers = resp['data']['touch']['servers']
            for i in range(len(servers) + 1):
                requests.delete(f'{self.api_url}/api/touch', headers=self.headers, json={'touches': [{'id': i, '_type': 'server'}]})
                time.sleep(0.1)
            return True
        except:
            return False

    def add_config(self, config_url):
        """Imports a new V2Ray configuration URL."""
        try:
            return requests.post(f'{self.api_url}/api/import', json={"url": config_url}, headers=self.headers).text
        except:
            return False

    def check_latency(self):
        """Checks the ping latency of the current configuration."""
        url = f'{self.api_url}/api/httpLatency?whiches=[%7B%22id%22:1,%22_type%22:%22server%22%7D]'
        try:
            resp = requests.get(url, headers=self.headers).json()
            return resp['data']['whiches'][0]['pingLatency']
        except:
            return False

# ==========================================
# GEOSPATIAL UTILS
# ==========================================
def lat_lon_to_xyz(lat, lon, zoom):
    """Converts Latitude/Longitude to Google Maps tile coordinates (X, Y)."""
    x = (lon + 180.0) / 360.0
    y = (1.0 - (math.log(math.tan(math.radians(lat)) + 1.0 / math.cos(math.radians(lat))) / math.pi)) / 2.0
    n = 2 ** zoom
    return int(x * n), int(y * n)

def get_tiles_in_rectangle(lat1, lon1, lat2, lon2, zoom, processed_set):
    """Generates a list of tile coordinates within a bounding box, excluding already processed ones."""
    x1, y1 = lat_lon_to_xyz(lat1, lon1, zoom)
    x2, y2 = lat_lon_to_xyz(lat2, lon2, zoom)
    
    tiles = []
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for y in range(min(y1, y2), max(y1, y2) + 1):
            if (zoom, x, y) not in processed_set:
                tiles.append((zoom, x, y))
    return tiles

# ==========================================
# FILE & ARCHIVE OPERATIONS
# ==========================================
def create_secure_zip(zip_path, files, password=None):
    """Creates an AES-256 encrypted ZIP archive of the downloaded tiles."""
    with pyzipper.AESZipFile(zip_path, 'w', compression=pyzipper.ZIP_STORED, encryption=pyzipper.WZ_AES) as zf:
        if password:
            zf.setpassword(password)
        for f in files:
            zf.write(f, arcname=os.path.basename(f))

def fast_cleanup(zip_files, archive_name):
    """Deletes local files and the archive after a successful upload."""
    for filepath in zip_files:
        try:
            os.remove(filepath)
            os.removedirs(os.path.dirname(filepath))
        except: pass
    try:
        os.remove(archive_name)
    except: pass

def get_processed_tiles(log_file):
    """Reads the log file to identify tiles that are already finished or 404ed."""
    processed = set()
    if not os.path.exists(log_file):
        return processed
    with open(log_file, 'r') as f:
        for line in f:
            try:
                data = json.loads(line)
                if data.get("status") in ["SUCCESS", "ARCHIVED", "SKIPPED_404"]:
                    processed.add((data["z"], data["x"], data["y"]))
            except: continue
    return processed

# ==========================================
# NETWORK & DOWNLOAD LOGIC
# ==========================================
async def fetch_tile(session, url, tile_path, headers):
    """Low-level async request to download a single tile image."""
    global progress_lockx
    for attempt in range(RETRIES + 1):
        try:
            async with async_timeout.timeout(REQUEST_TIMEOUT):
                async with session.get(url, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.read()
                        os.makedirs(os.path.dirname(tile_path), exist_ok=True)
                        with open(tile_path, "wb") as f:
                            f.write(data)
                        return True
                    elif resp.status == 404:
                        return 404
                    elif resp.status == 403:
                        progress_lockx += 1
                        await asyncio.sleep(5)
        except Exception:
            await asyncio.sleep(RETRY_BACKOFF * (attempt + 1))
    return False

async def download_tile_task(session, zoom, x, y, save_dir):
    """High-level task to manage tile downloading, logging, and metadata creation."""
    global downloaded_tiles, new_downloaded_tiles, failed_tiles, files_to_archive
    
    tile_path = os.path.join(save_dir, str(zoom), str(x), f"{y}.png")
    coord_path = os.path.join(save_dir, str(zoom), str(x), f"{y}.txt")
    url = f"https://khms{random.randint(0,3)}.google.com/kh/v=1004?x={x}&y={y}&z={zoom}"
    
    headers = {"User-Agent": random.choice(USER_AGENTS)}
    result = await fetch_tile(session, url, tile_path, headers)

    async with state_lock:
        if result is True:
            downloaded_tiles += 1
            new_downloaded_tiles += 1
            with open(coord_path, "w") as f:
                f.write(f"Z={zoom}\nX={x}\nY={y}")
            files_to_archive.extend([tile_path, coord_path])
            
            if len(files_to_archive) >= ARCHIVE_THRESHOLD * 2:
                archive_and_upload(save_dir)
        elif result == 404:
            failed_tiles += 1

def archive_and_upload(save_dir):
    """Zips the collected files and uploads them to the Telegram bot."""
    global files_to_archive, successful_telegram_uploads
    if not files_to_archive: return
    
    zip_name = ''.join(random.choices(string.ascii_letters + string.digits, k=15)) + ".zip"
    zip_path = os.path.join(save_dir, zip_name)
    
    create_secure_zip(zip_path, files_to_archive, ZIP_PASSWORD)
    
    # Simple Telegram Upload Logic
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendDocument"
    try:
        with open(zip_path, 'rb') as f:
            resp = requests.post(url, data={'chat_id': TELEGRAM_CHAT_ID}, files={'document': f}, timeout=300)
            if resp.json().get("ok"):
                successful_telegram_uploads += 1
                threading.Thread(target=fast_cleanup, args=(list(files_to_archive), zip_path)).start()
                files_to_archive.clear()
    except Exception as e:
        print(f"Upload failed: {e}")

# ==========================================
# MAIN EXECUTION
# ==========================================
async def main_engine(lat1, lon1, lat2, lon2, zoom_range, save_dir):
    """Orchestrates the multi-threaded download and progress monitoring."""
    global total_tiles, download_start_time
    
    log_file = f"log_{lat1}_{lon1}.json"
    processed = get_processed_tiles(log_file)
    
    all_tasks_coords = []
    for z in range(zoom_range[0], zoom_range[1] + 1):
        all_tasks_coords.extend(get_tiles_in_rectangle(lat1, lon1, lat2, lon2, z, processed))
    
    total_tiles = len(all_tasks_coords)
    download_start_time = time.time()
    
    connector = aiohttp.TCPConnector(limit=CONCURRENCY)
    async with ClientSession(connector=connector) as session:
        semaphore = asyncio.Semaphore(CONCURRENCY)
        
        async def bounded_task(z, x, y):
            async with semaphore:
                await download_tile_task(session, z, x, y, save_dir)

        tasks = [asyncio.create_task(bounded_task(*c)) for c in all_tasks_coords]
        await asyncio.gather(*tasks)

if __name__ == "__main__":
    targets = [[33.29747, 35.29666, 33.20735, 35.40604]]
    for area in targets:
        asyncio.run(main_engine(area[0], area[1], area[2], area[3], (0, 21), "tiles"))
