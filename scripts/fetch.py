"""One authorised request. No retries or stored credentials."""
import argparse,os,json,urllib.parse,urllib.request
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('kind',choices=['shorts','transcript'])
p.add_argument('value')
p.add_argument('file',type=Path)
p.add_argument('--approved',action='store_true')
a=p.parse_args()
key=os.getenv('SCRAPECREATORS_API_KEY')
if not a.approved or not key:raise SystemExit('Requires approval and SCRAPECREATORS_API_KEY. No request made.')
if a.file.exists() or not a.file.parent.is_dir():raise SystemExit('Choose a fresh file in an existing directory.')
path,q=('channel/shorts',{'handle':a.value.lstrip('@')}) if a.kind=='shorts' else ('video/transcript',{'url':a.value})
url='https://api.scrapecreators.com/v1/youtube/'+path+'?'+urllib.parse.urlencode(q)
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None
req=urllib.request.Request(url,headers={'x-api-key':key})
with urllib.request.build_opener(NoRedirect).open(req,timeout=60) as r:
 data=json.load(r)
with a.file.open('x',encoding='utf8') as out:json.dump(data,out,ensure_ascii=False)
print('Response saved. Check result and credits before requesting more.')
