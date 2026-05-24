import requests
import json

url = "https://www.twse.com.tw/exchangeReport/TWT81U"
params = {
    "response": "json",
    "date": "20260520",
    "selectType": "ALL"
}
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
}
response = requests.get(url, params=params, headers=headers)
print("Status Code:", response.status_code)
try:
    data = response.json()
    print("Keys in response:", data.keys())
    print("Stat:", data.get("stat"))
    if "data" in data and len(data["data"]) > 0:
        print("Fields:", data.get("fields"))
        print("First row:", data["data"][0])
except Exception as e:
    print("Error parsing json:", e)
    print("Response text:", response.text[:500])
