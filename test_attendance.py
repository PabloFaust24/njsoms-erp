import requests

url = "http://127.0.0.1:5000/api/attendance/checkin"

# Test users
users = ["att_user"]  # add other usernames if you want

for u in users:
    data = {"username": u, "device_id": "S152"}
    response = requests.post(url, json=data)
    print(response.json())
