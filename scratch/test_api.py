import requests
import json

url = "http://127.0.0.1:8000/api/v1/analyze"
payload = {
    "sample_name": "TEST-VERIFY",
    "hospital_sector": "UCI Adultos",
    "sequence": "ATGAATAAATATTTC", # OXA-23 signature
    "api_key": "nvapi-test"
}

try:
    response = requests.post(url, json=payload, timeout=10)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
except Exception as e:
    print(f"Error: {e}")
