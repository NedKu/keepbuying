import requests

url = "https://www.twse.com.tw/exchangeReport/BWIBQT"
params = {
    "response": "json",
    "date": "20260520",
    "selectType": "ALL"
}
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
}
response = requests.get(url, params=params, headers=headers)
with open("scratch/response.html", "w", encoding="utf-8") as f:
    f.write(response.text)
print("Saved response to scratch/response.html")
