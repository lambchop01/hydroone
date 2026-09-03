import requests
from bs4 import BeautifulSoup
import logging

logging.basicConfig(filename='prices.log', filemode='a',format='%(asctime)s - %(message)s',level=logging.INFO)
# define a Handler which writes INFO messages or higher to the sys.stderr
console = logging.StreamHandler()
console.setLevel(logging.INFO)
# add the handler to the root logger
logging.getLogger('').addHandler(console)

headers = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Max-Age': '3600',
    'User-Agent': 'Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:52.0) Gecko/20100101 Firefox/52.0'
    }
url = "http://192.168.10.209/home?locale=en"
req = requests.get(url, headers)
soup = BeautifulSoup(req.content, 'html.parser')

table = []
names = []
for file in soup.find_all('table'):
    for list in file.find_all('td'):
        table.append(list.get('td'))
logging.debug('table = '+str(len(table)))
