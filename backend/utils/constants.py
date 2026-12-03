from backend.utils.pd_enums import Column


NBC7_HEADERS = {
    "Host": "www.nbcsandiego.com",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:141.0) Gecko/20100101 Firefox/141.0",
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br, zstd",
    "Referer": "https://www.nbcsandiego.com/news/local/",
    "Connection": "keep-alive",
    "Cookie": "AMCV_A8AB776A5245B4220A490D44%40AdobeOrg=-2121179033%7CMCIDTS%7C20298%7CMCMID%7C28000392046703943609144673079011456402%7CMCOPTOUT-1753770351s%7CNONE%7CvVersion%7C5.3.0; AMCVS_A8AB776A5245B4220A490D44%40AdobeOrg=1; OptanonConsent=isGpcEnabled=0&datestamp=Mon+Jul+28+2025+21%3A25%3A51+GMT-0700+(Pacific+Daylight+Time)&version=202309.1.0&browserGpcFlag=0&isIABGlobal=false&hosts=&consentId=cd8d7aac-e574-4d02-a9e9-3c8a9cd56be3&interactionCount=1&landingPath=NotLandingPage&GPPCookiesCount=1&groups=15%3A1%2C12%3A1%2C9%3A1%2C13%3A1%2CSPD_BG%3A1%2CUSP%3A1%2COOF%3A1&AwaitingReconsent=false; OTGPPConsent=DBABLA~BVQqAAAAAgA.QA; usprivacy=1YNN; OneTrustWPCCPAGoogleOptOut=false",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
    "Priority": "u=0",
    "Pragma": "no-cache",
    "Cache-Control": "no-cache",
    "TE": "trailers",
}

FOX5_HEADERS = {
    "Host": "fox5sandiego.com",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:141.0) Gecko/20100101 Firefox/141.0",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br, zstd",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Priority": "u=0, i",
    "Pragma": "no-cache",
    "Cache-Control": "no-cache",
    "TE": "trailers",
}

COLLISIONS_DF_URL = "https://seshat.datasd.org/traffic_collision_details/pd_collisions_details_datasd.csv"
BEATS_DF_URL = (
    "https://seshat.datasd.org/gis_police_beats/pd_beat_codes_list_datasd.csv"
)

COLLISIONS_DF_DTYPES = {Column.REPORT_ID: str}
