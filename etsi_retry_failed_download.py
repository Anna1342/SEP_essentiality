
# We are creating another script to download the 15 files that failed to download during the first run of the etsi_documents.py script.
# We are making sure to dowload the failed files in the esti_dowload folder that was created in the first script
import re
import requests
import os

log_path = "C:/Users/annas/OneDrive - CY Cergy Paris Université/Documents/Stage Valerio/etsi_downloads/etsi_crawler_20250721_135137.log"
failed_urls = []

with open(log_path, "r", encoding="latin-1") as f:
    for line in f:
        if "ERROR - Error downloading" in line:
            match = re.search(r"https://[^\s]+\.pdf", line)
            if match:
                failed_urls.append(match.group())

# Show the failed URLs 
print("failed PDF files :")
for url in failed_urls:
    print(url)
print(f"\nTotal: {len(failed_urls)} failed files")


output_dir = r"C:\Users\annas\OneDrive - CY Cergy Paris Université\Documents\Stage Valerio\etsi_downloads"
os.makedirs(output_dir, exist_ok=True)

for url in failed_urls:
    filename = os.path.join(output_dir, url.split("/")[-1])
    try:
        print(f"Downloaded : {filename}")
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        with open(filename, "wb") as f:
            f.write(response.content)
    except Exception as e:
        print(f"Failed : {url} → {e}")
 