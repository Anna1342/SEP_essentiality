import os
import sys
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, unquote
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
from datetime import datetime
import traceback
from queue import Queue, Empty
import threading


# Set up logging to both console and file
def setup_logging(log_dir):
    """Set up logging to both console and file"""
    try:
        os.makedirs(log_dir, exist_ok=True)

        # Create log filename with timestamp
        log_filename = os.path.join(log_dir, f'etsi_crawler_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')

        # Configure logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_filename),
                logging.StreamHandler(sys.stdout)
            ]
        )

        logger = logging.getLogger(__name__)
        logger.info(f"Logging initialized. Log file: {log_filename}")
        return logger
    except Exception as e:
        print(f"Error setting up logging: {str(e)}")
        print(traceback.format_exc())
        sys.exit(1)


class ETSICrawler:
    def __init__(self, base_url, download_dir="etsi_downloads", max_workers=20, max_download_workers=10):
        print(f"Initializing ETSICrawler...")
        print(f"Base URL: {base_url}")
        print(f"Download directory: {download_dir}")
        print(f"Max crawler workers: {max_workers}")
        print(f"Max download workers: {max_download_workers}")

        self.base_url = base_url
        self.download_dir = download_dir
        self.max_workers = max_workers
        self.max_download_workers = max_download_workers

        # Create multiple sessions for parallel requests
        self.sessions = []
        for _ in range(max_workers + max_download_workers):
            session = requests.Session()
            session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
            })
            # Optimize session settings
            adapter = requests.adapters.HTTPAdapter(
                pool_connections=100,
                pool_maxsize=100,
                max_retries=1
            )
            session.mount('http://', adapter)
            session.mount('https://', adapter)
            self.sessions.append(session)

        # Create download directory if it doesn't exist
        try:
            os.makedirs(self.download_dir, exist_ok=True)
            print(f"Download directory created/verified: {os.path.abspath(self.download_dir)}")
        except Exception as e:
            print(f"Error creating download directory: {str(e)}")
            sys.exit(1)

        # Set up logger
        self.logger = setup_logging(self.download_dir)

        # Track statistics with thread lock
        self.stats_lock = threading.Lock()
        self.stats = {
            'total_files': 0,
            'downloaded': 0,
            'skipped': 0,
            'failed': 0,
            'directories_processed': 0
        }

        # Thread-safe queue for directories to process
        self.dir_queue = Queue()

        # Thread-safe set for visited URLs
        self.visited_urls = set()
        self.visited_lock = threading.Lock()

        # Thread-safe queue for files to download
        self.download_queue = Queue()

        # Flag to indicate crawling is complete
        self.crawling_done = threading.Event()

    def get_session(self):
        """Get a session from the pool"""
        import random
        return random.choice(self.sessions)

    def test_connection(self):
        """Test connection to the base URL"""
        try:
            self.logger.info("Testing connection to ETSI server...")
            response = self.get_session().get(self.base_url, timeout=5)
            response.raise_for_status()
            self.logger.info(f"Connection successful! Status code: {response.status_code}")
            return True
        except Exception as e:
            self.logger.error(f"Connection test failed: {str(e)}")
            return False

    def parse_directory(self, url):
        """Parse a directory page and return folders and files"""
        folders = []
        files = []

        try:
            response = self.get_session().get(url, timeout=10)
            response.raise_for_status()

            # Parse HTML
            soup = BeautifulSoup(response.text, 'html.parser')

            # Find all links in the directory listing
            for link in soup.find_all('a'):
                
                href = link.get('href')
                if not href:
                    continue

                # Skip parent directory link
                if href == '../' or 'parent' in link.text.lower():
                    continue

                full_url = urljoin(url, href)

                # Check if it's a directory (ends with /)
                if href.endswith('/'):
                    folders.append(full_url)
                # Check if it's a PDF file
                elif href.lower().endswith('.pdf'):
                    filename = os.path.basename(href).lower()
                    if filename.startswith("tr"):
                        files.append(full_url)

            self.logger.info(f"Parsed {url}: {len(folders)} folders, {len(files)} PDFs")

            with self.stats_lock:
                self.stats['directories_processed'] += 1
                self.stats['total_files'] += len(files)

        except Exception as e:
            self.logger.error(f"Error parsing directory {url}: {str(e)}")

        return folders, files

    def get_filename_from_url(self, url):
        """Extract filename from URL and ensure uniqueness"""
        # Get the last part of the URL
        filename = unquote(url.split('/')[-1])

        # Remove any query parameters
        if '?' in filename:
            filename = filename.split('?')[0]

        # Ensure the filename is valid
        if not filename or not filename.endswith('.pdf'):
            filename = 'unknown_' + str(hash(url))[-8:] + '.pdf'

        # Full path
        filepath = os.path.join(self.download_dir, filename)

        # Handle duplicate filenames by adding a number
        if os.path.exists(filepath):
            base, ext = os.path.splitext(filename)
            counter = 1
            while os.path.exists(filepath):
                filename = f"{base}_{counter}{ext}"
                filepath = os.path.join(self.download_dir, filename)
                counter += 1

        return filepath

    def download_file(self, url):
        """Download a single file"""
        try:
            local_path = self.get_filename_from_url(url)
            filename = os.path.basename(local_path)

            # Check if file already exists
            if os.path.exists(local_path) and os.path.getsize(local_path) > 0:
                self.logger.debug(f"File already exists, skipping: {filename}")
                with self.stats_lock:
                    self.stats['skipped'] += 1
                return True

            # Download with streaming
            self.logger.info(f"Downloading: {filename}")
            response = self.get_session().get(url, stream=True, timeout=30)
            response.raise_for_status()

            # Write file in chunks
            with open(local_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=32768):
                    if chunk:
                        f.write(chunk)

            with self.stats_lock:
                self.stats['downloaded'] += 1
            self.logger.info(f"Downloaded: {filename}")
            return True

        except Exception as e:
            self.logger.error(f"Error downloading {url}: {str(e)}")
            with self.stats_lock:
                self.stats['failed'] += 1
            return False

    def directory_worker(self):
        """Worker thread for processing directories"""
        self.logger.info(f"Directory worker {threading.current_thread().name} started")

        while True:
            try:
                url = self.dir_queue.get(timeout=2)

                # Check if already visited
                with self.visited_lock:
                    if url in self.visited_urls:
                        self.dir_queue.task_done()
                        continue
                    self.visited_urls.add(url)

                # Parse directory
                folders, files = self.parse_directory(url)

                # Add files to download queue
                for file_url in files:
                    self.download_queue.put(file_url)

                # Add subdirectories to process queue
                for folder_url in folders:
                    self.dir_queue.put(folder_url)

                self.dir_queue.task_done()

            except Empty:
                # Check if there's more work coming
                if self.dir_queue.empty():
                    self.logger.info(
                        f"Directory worker {threading.current_thread().name} finished - no more directories")
                    break
            except Exception as e:
                self.logger.error(f"Directory worker error: {str(e)}")

    def download_worker(self):
        """Worker thread for downloading files"""
        self.logger.info(f"Download worker {threading.current_thread().name} started")

        while True:
            try:
                url = self.download_queue.get(timeout=5)
                self.download_file(url)
                self.download_queue.task_done()

            except Empty:
                # Check if crawling is done and queue is empty
                if self.crawling_done.is_set() and self.download_queue.empty():
                    self.logger.info(f"Download worker {threading.current_thread().name} finished - no more files")
                    break
                # Otherwise, keep waiting for more files
            except Exception as e:
                self.logger.error(f"Download worker error: {str(e)}")

    def print_statistics(self):
        """Print download statistics"""
        with self.stats_lock:
            self.logger.info("=" * 60)
            self.logger.info("DOWNLOAD STATISTICS:")
            self.logger.info(f"Directories processed: {self.stats['directories_processed']}")
            self.logger.info(f"Total files found: {self.stats['total_files']}")
            self.logger.info(f"Files downloaded: {self.stats['downloaded']}")
            self.logger.info(f"Files skipped (already exist): {self.stats['skipped']}")
            self.logger.info(f"Files failed: {self.stats['failed']}")
            self.logger.info("=" * 60)

    def start_crawling(self):
        """Start the crawling process"""
        self.logger.info(f"Starting crawl of {self.base_url}")
        self.logger.info(f"Files will be saved to: {os.path.abspath(self.download_dir)}")
        self.logger.info("=" * 60)

        # Test connection first
        if not self.test_connection():
            self.logger.error("Connection test failed. Exiting.")
            return

        try:
            start_time = time.time()

            # Add initial URL to queue
            self.dir_queue.put(self.base_url)

            # Start directory processing threads
            dir_threads = []
            for i in range(self.max_workers):
                t = threading.Thread(target=self.directory_worker, name=f"DirWorker-{i}")
                t.daemon = True
                t.start()
                dir_threads.append(t)

            # Start download threads
            download_threads = []
            for i in range(self.max_download_workers):
                t = threading.Thread(target=self.download_worker, name=f"DownloadWorker-{i}")
                t.daemon = True
                t.start()
                download_threads.append(t)

            # Monitor progress
            while True:
                time.sleep(5)  # Check every 5 seconds

                with self.stats_lock:
                    stats_copy = dict(self.stats)

                # Print progress
                self.logger.info(f"Progress - Dirs: {stats_copy['directories_processed']}, "
                                 f"Files: {stats_copy['downloaded'] + stats_copy['skipped'] + stats_copy['failed']}/{stats_copy['total_files']}, "
                                 f"Dir Queue: {self.dir_queue.qsize()}, "
                                 f"Download Queue: {self.download_queue.qsize()}")

                # Check if directory crawling is done
                all_dir_threads_done = all(not t.is_alive() for t in dir_threads)
                if all_dir_threads_done and self.dir_queue.empty():
                    self.crawling_done.set()
                    self.logger.info("Directory crawling complete, waiting for downloads...")

                # Check if everything is done
                all_download_threads_done = all(not t.is_alive() for t in download_threads)
                if all_dir_threads_done and all_download_threads_done and self.download_queue.empty():
                    self.logger.info("All work completed!")
                    break

            elapsed_time = time.time() - start_time
            self.logger.info(f"Crawling completed in {elapsed_time:.2f} seconds")

            self.print_statistics()

        except KeyboardInterrupt:
            self.logger.info("Crawling interrupted by user")
            self.print_statistics()
        except Exception as e:
            self.logger.error(f"Crawling failed: {str(e)}")
            self.logger.error(traceback.format_exc())
            self.print_statistics()


def main():
    """Main function"""
    print("ETSI Document Crawler Starting...")
    print("-" * 60)

    # Configuration - AGGRESSIVE SETTINGS
    #  BASE_URL = "https://www.etsi.org/deliver/etsi_ts/"
    BASE_URLS = [
        "https://www.etsi.org/deliver/etsi_tr/"
    ]
    DOWNLOAD_DIR = "etsi_downloads"
    MAX_CRAWLER_WORKERS = 20  # Parallel directory crawlers
    MAX_DOWNLOAD_WORKERS = 10  # Parallel file downloaders
    
    ''' try:
        # Create crawler instance
        crawler = ETSICrawler(BASE_URL, DOWNLOAD_DIR, MAX_CRAWLER_WORKERS, MAX_DOWNLOAD_WORKERS)


        # Start crawling
        crawler.start_crawling()
    '''

    try:
        for base_url in BASE_URLS:
            # Separate download directory per type (optional but useful)
            crawler = ETSICrawler(base_url, DOWNLOAD_DIR, MAX_CRAWLER_WORKERS, MAX_DOWNLOAD_WORKERS)
            crawler.start_crawling()
            
    except Exception as e:
        print(f"Fatal error: {str(e)}")
        print(traceback.format_exc())
        sys.exit(1)

    print("\nPress Enter to exit...")
    input()


if __name__ == "__main__":
    print(f"Script name: {__name__}")
    print(f"Python version: {sys.version}")
    main()