import functools,http.server,json,os,subprocess,tempfile,threading,time,urllib.request,websocket
from pathlib import Path
root=Path(__file__).resolve().parents[1]
chrome=r'C:\Program Files\Google\Chrome\Application\chrome.exe'
class Quiet(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/'
results=[]
def wait(f,timeout=12):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  try:
   v=f()
   if v:return v
  except Exception:pass
  time.sleep(.15)
 raise RuntimeError('Timed out waiting for real browser state')
try:
 for width,height in [(390,844),(1366,900)]:
  with tempfile.TemporaryDirectory(prefix='jaytree_public_quantity_') as profile:
   proc=subprocess.Popen([chrome,'--headless','--disable-gpu','--disable-background-networking','--disable-sync','--no-first-run','--no-default-browser-check','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--remote-debugging-port=0',f'--window-size={width},{height}',f'--user-data-dir={profile}',url],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   ws=None
   try:
    port=int(wait(lambda: (Path(profile)/'DevToolsActivePort').read_text().splitlines()[0]))
    pages=wait(lambda:json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list',timeout=2)))
    page=next(p for p in pages if p.get('type')=='page')
    ws=websocket.create_connection(page['webSocketDebuggerUrl'],timeout=6,suppress_origin=True)
    n=0
    def ev(expr):
     global n
     n+=1
     ws.send(json.dumps({'id':n,'method':'Runtime.evaluate','params':{'expression':expr,'returnByValue':True}}))
     while True:
      msg=json.loads(ws.recv())
      if msg.get('id')==n:
       if msg.get('error') or msg.get('result',{}).get('exceptionDetails'):raise RuntimeError('Browser evaluation failed')
       return msg['result']['result'].get('value')
    wait(lambda:ev("document.getElementById('stat-count')?.textContent==='1,650' && document.getElementById('result-count')?.textContent.includes('1650 matching physical copies')"))
    initial=ev("({total:document.getElementById('stat-count').textContent,results:document.getElementById('result-count').textContent,verified:document.getElementById('snapshot-verified').textContent,needs:document.getElementById('snapshot-needs-review').textContent,qty:state.cards.reduce((n,c)=>n+c.quantity,0),rows:state.cards.length})")
    assert initial['total']=='1,650' and initial['qty']==1650 and initial['rows']==1649 and '1650 matching physical copies' in initial['results'] and '1649 published records' in initial['results'],initial
    wait(lambda:ev("state.positionReady===true && !document.getElementById('position').disabled"))
    positions=ev("({mapped:state.cards.filter(c=>!!publicPosition(c)).length,players:state.positionByName.size,knownOptions:document.querySelectorAll('#position option').length})")
    assert positions['mapped']==1032 and positions['players']==415 and positions['knownOptions']>=7,positions
    ev("document.querySelector('#sport').value='Football';document.querySelector('#sport').dispatchEvent(new Event('change',{bubbles:true}));true")
    ev("document.querySelector('#team').value='Green Bay Packers';document.querySelector('#team').dispatchEvent(new Event('change',{bubbles:true}));true")
    ev("document.querySelector('#position').value='QB';document.querySelector('#position').dispatchEvent(new Event('change',{bubbles:true}));true")
    filtered=ev("({physical:state.resultPhysicalCount,expected:state.cards.filter(c=>c.sport==='Football'&&c.team==='Green Bay Packers'&&publicPosition(c)==='QB').reduce((n,c)=>n+physicalQuantity(c),0),allMatch:state.results.every(c=>c.team==='Green Bay Packers'&&publicPosition(c)==='QB')})")
    assert filtered['physical']>0 and filtered['physical']==filtered['expected'] and filtered['allMatch'],filtered
    ev("document.querySelector('#collection-browse-reset').click();true")
    wait(lambda:ev("state.resultPhysicalCount===1650"))
    ev("document.getElementById('duplicates-only').click();true")
    checked=ev("({checked:document.getElementById('duplicates-only').checked,count:state.resultPhysicalCount,expected:state.cards.filter(c=>confirmedCopies(c)!==null).reduce((n,c)=>n+physicalQuantity(c),0),hasQuantity:state.results.some(c=>c.quantity===2)||state.cards.some(c=>c.quantity===2&&confirmedCopies(c)&&state.results.includes(confirmedCopies(c)[0]))})")
    assert checked['checked'] and checked['count']==checked['expected'] and checked['hasQuantity'],checked
    detail=ev("(()=>{const c=state.cards.find(x=>x.quantity===2);details(c);return {owned:displayCopies(c),groupRecords:confirmedCopies(c).length,photoControls:!!document.querySelector('.duplicate-photo-controls'),note:document.getElementById('detail-content').textContent.includes('Photos represent records, not necessarily separate photos of every copy.')}})()")
    assert detail['owned']>=2 and detail['note'] and detail['photoControls']==(detail['groupRecords']>1),detail
    results.append(dict(width=width,height=height,initial=initial,duplicate_filter=checked,detail=detail,positions=positions,team_position_filter=filtered,passed=True))
   finally:
    if ws:ws.close()
    proc.terminate()
    try:proc.wait(timeout=8)
    except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=4)
finally:
 server.shutdown();server.server_close()
print(json.dumps({'schema':'public-position-and-quantity-real-browser-qc-v1','results':results,'production_changes':0},indent=2))
