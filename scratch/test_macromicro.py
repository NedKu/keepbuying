import requests
import json

url = "https://www.macromicro.me/charts/data/14352"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
}
response = requests.get(url, headers=headers)
print("Status Code:", response.status_code)
try:
    data = response.json()
    print("Keys in response:", data.keys())
    if "data" in data:
        print("Data keys:", data["data"].keys())
        # Let's print a sample of the series data
        for k, v in data["data"].items():
            print(f"Series {k}: length {len(v.get('series', []))}")
            if len(v.get('series', [])) > 0:
                print("Sample:", v['series'][:5])
except Exception as e:
    print("Error parsing json:", e)
    print("Response text:", response.text[:500])
