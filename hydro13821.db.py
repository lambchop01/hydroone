import json
import requests
import re
import csv
import time
import xmltodict
import datetime
from pytz import timezone
from flask import Flask
import pymysql.cursors
import apprise

# Separate sensitive data from this script
app = Flask(__name__, instance_relative_config=True)
app.config.from_pyfile('/home/kevin/scripts/hydro/13821secrets.py')
# The following parameters are used here
# app.config["HYDRO_USERNAME"]
# app.config["HYDRO_PASSWORD"]
# app.config["HYDRO_ACCOUNTID"] )
# app.config["HYDRO_METERID"] )
# app.config["MARIADB_HOST"]
# app.config["MARIADB_PORT"]
# app.config["MARIADB_USER"]
# app.config["MARIADB_PASSWORD"]
# app.config["MARIADB_DB"]


def getDateTimeByZone(tz):
    t = timezone(tz)
    return datetime.datetime.now(t)
    
def printme( str ):
    t = getDateTimeByZone('US/Eastern')
    print (t.strftime("%Y-%m-%d %H:%M:%S"), str)
    return

def extractHidden(s, flag):
    pattern = re.compile('<input type="hidden".*?/>')
    result = ''
    for m in re.findall(pattern, s):
        nameObject = re.search('name=".*?"', m)
        nameString = re.search('".*?"', nameObject.group(0)).group(0).replace('"', '')
        valueObject = re.search('value=".*?"', m)
        valueString = re.search('".*?"', valueObject.group(0)).group(0).replace('"', '')
        if flag == 1:
            valueString = specialEncode(valueString)
        result += '&' + nameString + "=" + valueString
    return result;

def extractInputFromList(s, listOfNames):
    pattern = re.compile('<input .*?/>')
    result = ''
    for m in re.findall(pattern, s):
        nameObject = re.search('name=".*?"', m)
        try:
            nameString = re.search('".*?"', nameObject.group(0)).group(0).replace('"', '')
            valueObject = re.search('value=".*?"', m)
            valueString = re.search('".*?"', valueObject.group(0)).group(0).replace('"', '')
            if nameString in listOfNames:
                result += '&' + specialEncode(nameString) + "=" + specialEncode(valueString)
        except:
            printme("Failed for " + m)

    return result;

def specialEncode(s):
    e = s.replace('&gt;', '%3E')
    e = e.replace('&lt;', '%3C')
    e = e.replace('&quot;', '%22')
    e = e.replace('"', '%22')
    e = e.replace('#', '%23')
    e = e.replace('$', '%24')
    e = e.replace('+', '%2B')
    e = e.replace('/', '%2F')
    e = e.replace(':', '%3A')
    e = e.replace('<', '%3C')
    e = e.replace('=', '%3D')
    e = e.replace('>', '%3E')
    e = e.replace(' ', '+')
    return e;

def extractChartDataJSON(s):
    nameString = re.search('ChartDataJSON.*?\}"', s).group(0)
    f = nameString.find('"{')
    nameString = nameString[f+1:-1]
    nameString = nameString.replace('&quot;', '"')
    return json.loads(nameString);

def executeSql(sql):
    mariadb = pymysql.connect(
        host    = app.config["MARIADB_HOST"],
        port    = int(app.config["MARIADB_PORT"]),
        user    = app.config["MARIADB_USER"],
        password= app.config["MARIADB_PASSWORD"],
        db        = app.config["MARIADB_DB"],
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )
    try:
        with mariadb.cursor() as cursor:
            cursor.execute(sql)
        mariadb.commit()
    finally:
        mariadb.close()

def intervalBlocks(tos, offset, blocks):
    for IntervalBlock in blocks :
        for IntervalReading in IntervalBlock['IntervalReading'] :
            if isinstance(IntervalReading, dict):
                startDateTime = datetime.datetime.utcfromtimestamp( int(IntervalReading['timePeriod']['start']) + offset ).strftime('%Y-%m-%d %H:%M:%S')
                sql = (
                   "INSERT IGNORE INTO `hydroone`.`13821` (" +
                      "`datetime`, " +
                      "`tos`, " +
                      "`cost`, " +
                      "`consumption`" +
                   ") " +
                   "VALUES (" +
                      "'" + startDateTime + "', " + 
                      "'" + tos + "', " +
                      str(int(IntervalReading['cost'])/100000) + ", " + 
                      str(int(IntervalReading['value'])/1000000) + 
                   ");"
                )
                executeSql(sql)

def notification(message):
    
    #haven notification
    text={
      "content": message,
      "username": "Hydro",
      "avatar_url": "https://droppy.l2.lambspork.ca/public/api/resources/download?hash=NGyBEmn3FD3MDZ6h-ShJIQ"
    }
    s = requests.post('http://192.168.2.18:3003/api/webhooks/628582a2ede6627ca4bff6eb57c6149aae8dd8205e8f57a39a8ea16edacb7c70', json=text)
    
    #matrix notification
    # Create an Apprise instance
    apobj = apprise.Apprise()

    # Add all of the notification services by their server url.
    # A sample email notification:
    apobj.add('matrix://webhook:imabot@192.168.2.18:8008/!QibnLfCWGEkvSJKFBM')

    # Then notify these services any time you desire. The below would
    # notify all of the services loaded into our Apprise object.
    apobj.notify(
        body=message,
        title='Hydro',
    )
    
    printme("Notified User")



def main():

    session = requests.Session()

    printme("Authenticating")
    sAuth = session.post(
        "https://www.myaccount.hydroone.com/pkmslogin.form",
        data=("username=" + app.config["HYDRO_USERNAME"] + "&password=" + app.config["HYDRO_PASSWORD"] + "&UserId=&login-form-type=pwd"),
        headers={"Accept" : "text/html, application/xhtml+xml, image/jxr, */*", "Content-Type" : "application/x-www-form-urlencoded"}
    )

    printme("Federating")
    sSSO = session.get(
        "https://www.myaccount.hydroone.com/FIM/sps/WSFedPassiveX/wsf?wa=wsignin1.0&wtrealm=urn%3aecustomer%3aprod&wctx=https%3a%2f%2fwww.hydroone.com%2fMyAccount_%2fSecure%2f_layouts%2f15%2fAuthenticate.aspx%3fSource%3d%252Fmyaccount%252Fsecure",
        headers={"Accept" : "text/html, application/xhtml+xml, image/jxr, */*"}
    )

    printme("Trusting")
    sFedAuth = session.post(
        "https://www.hydroone.com/_trust/",
        data=(extractHidden(sSSO.text, 1)),
        headers={"Accept" : "text/html, application/xhtml+xml, image/jxr, */*", "Content-Type" : "application/x-www-form-urlencoded"}
    )

    printme("Going to SharePoint site for My Energy Usage")
    sTOUPortalSSO = session.post(
        "https://www.myaccount.hydroone.com/TOUPortal/SSOTarget.aspx",
        headers={"Accept" : "text/html, application/xhtml+xml, image/jxr, */*", "Content-Type" : "application/x-www-form-urlencoded"},
        data=('accountid=' + app.config["HYDRO_ACCOUNTID"] )
    )
    
    printme("Getting default page with daily JSON embedded")
    sDaily = session.get(
        "https://www.myaccount.hydroone.com/TOUPortal/Post.aspx",
        headers={
            "Accept": "text/html, application/xhtml+xml, image/jxr, */*",
            "Accept-Language": "en-US,en;q=0.5",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.36 Edge/16.16299",
            "Accept-Encoding": "gzip, deflate, br",
            "Host": "www.myaccount.hydroone.com",
            "Connection": "Keep-Alive"
        }
    )
    
    printme("Getting Greenbutton xml")
    numberOfDays = 14
    endUnixTime = int(time.mktime(datetime.date.today().timetuple()))
    startUnixTime = endUnixTime -  (numberOfDays * 86400) 
    startDate = str((startUnixTime * 10000000) + 621355968000000000)
    endDate = str((endUnixTime * 10000000) + 621355968000000000)
    
    sGreenButton =session.get(
        "https://www.myaccount.hydroone.com/TOUPortal/DownloadData.aspx?timeFormat=hourly&startDate=" + startDate + "&endDate=" + endDate,
        headers={"Accept" : "text/html, application/xhtml+xml, image/jxr, */*", "X-Requested-With": "XMLHttpRequest"}
    )  
    
    # Parse the xml into an object
    doc = xmltodict.parse(sGreenButton.text)
    
    # Read the time zone offset form the xml
    tzOffset = int(doc['feed']['entry'][1]['content']['LocalTimeParameters']['tzOffset'] )

    for entry in doc['feed']['entry']:
        if '/RetailCustomer/1/UsagePoint/' + app.config["HYDRO_METERID"] +'/MeterReading/1/IntervalBlock/1' in entry['link'][0]['@href'] :
            intervalBlocks('On-Peak', 0, entry['content']['IntervalBlock'])

        elif '/RetailCustomer/1/UsagePoint/' + app.config["HYDRO_METERID"] +'/MeterReading/2/IntervalBlock/2' in entry['link'][0]['@href'] :
            intervalBlocks('Mid-Peak', 0, entry['content']['IntervalBlock'])
            
        elif '/RetailCustomer/1/UsagePoint/' + app.config["HYDRO_METERID"] +'/MeterReading/3/IntervalBlock/3' in entry['link'][0]['@href'] :
            intervalBlocks('Off-Peak', 0, entry['content']['IntervalBlock'])

    printme("Logging out")
    sLogout = session.get(
        "https://www.hydroone.com/_layouts/15/SignOut.aspx",
        headers={"Accept" : "text/html, application/xhtml+xml, image/jxr, */*"}
    )
    
    message="Downloaded and saved hydro use for the Mom and Dad"
    notification(message)
    printme (message)


if __name__== "__main__":
    main()