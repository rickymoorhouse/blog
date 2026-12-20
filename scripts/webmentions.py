import requests
import os


webmention_token = os.getenv('WEBMENTION_TOKEN')
webmention_api = 'https://webmention.io/api/mentions'
domain = 'rickymoorhouse.uk'
url = f'{webmention_api}?domain={domain}&token={webmention_token}'

response = requests.get(url)
print(response.json())
