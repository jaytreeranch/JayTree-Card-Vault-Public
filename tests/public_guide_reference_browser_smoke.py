"""Actual public app browser rehearsal with one synthetic guide field in memory.
No catalog mutation, external requests, public deployment or real guide approval.
"""
import argparse,functools,http.server,json,subprocess,tempfile,threading,time,urllib.request
from pathlib import Path
import websocket
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
def main():
    p=argparse.ArgumentParser();p.add_argument("--repo",required=True,type=Path);p.add_argument("--out",required=True,type=Path);a=p.parse_args()
    server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=str(a.repo)))
    th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
    chrome=r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    try:
        with tempfile.TemporaryDirectory(prefix="jt-guide-preview-") as profile:
            proc=subprocess.Popen([chrome,"--headless=new","--disable-gpu","--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1","--remote-debugging-port=0","--remote-allow-origins=http://localhost","--user-data-dir="+profile,"about:blank"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                pf=Path(profile)/"DevToolsActivePort"
                for _ in range(100):
                    if pf.exists():break
                    if proc.poll() is not None:raise AssertionError("Chrome exited")
                    time.sleep(.1)
                else:raise AssertionError("No Chrome debugging port")
                port=int(pf.read_text().splitlines()[0]);tabs=json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json",timeout=5))
                ws=websocket.create_connection(next(x["webSocketDebuggerUrl"] for x in tabs if x["type"]=="page"),timeout=10,origin="http://localhost")
                try:
                    seq=0
                    def rpc(method,params=None):
                        nonlocal seq;seq+=1;ident=seq
                        ws.send(json.dumps({"id":ident,"method":method,"params":params or {}}))
                        while True:
                            msg=json.loads(ws.recv())
                            if msg.get("id")==ident:
                                if "error" in msg:raise RuntimeError(msg["error"])
                                return msg.get("result",{})
                    def js(expr):
                        r=rpc("Runtime.evaluate",{"expression":expr,"returnByValue":True,"awaitPromise":True})
                        if r.get("exceptionDetails"):raise RuntimeError("JS exception")
                        return r.get("result",{}).get("value")
                    receipts=[]
                    for width,height in ((390,844),(1366,900)):
                        rpc("Emulation.setDeviceMetricsOverride",{"width":width,"height":height,"mobile":width==390,"deviceScaleFactor":1})
                        rpc("Page.navigate",{"url":f"http://localhost:{server.server_port}/"})
                        for _ in range(100):
                            if js('typeof state !== "undefined" && state.cards.length===1649 && countPhysical(state.cards)===1650'):break
                            time.sleep(.1)
                        else:raise AssertionError("Actual public dataset did not load: "+str(js("({url:location.href,ready:document.readyState,count:document.getElementById('stat-count')?.textContent,result:document.getElementById('result-count')?.textContent})")))
                        result=js("""(()=>{const original=state.cards.find(c=>c.review_status==="Verified"&&c.identity_unconfirmed===false&&c.parallel==="Base"&&c.estimate_usd===null&&c.estimate_kind===null&&Array.isArray(c.history)&&!c.history.length&&c.for_sale===false&&c.ebay_url===null);if(!original)throw Error("No synthetic host record");const before=state.cards.reduce((a,c)=>a+(Number.isFinite(c.estimate_usd)?c.estimate_usd*physicalQuantity(c):0),0);const displayed=document.getElementById("stat-estimate").textContent;const c={...original,guide_reference:{amount_usd:.20,source:"sportlots_nm_guide",confidence:"low",condition:"unknown_nm_reference",observed_date:new Date().toISOString().slice(0,10)}};state.results=[c];state.rendered=0;state.visibleCount=1;renderCards();const gallery=document.querySelector("#grid").textContent;details(c);const detail=document.getElementById("detail-content").textContent;const total=state.cards.reduce((a,x)=>a+(Number.isFinite(x.estimate_usd)?x.estimate_usd*physicalQuantity(x):0),0);const denied={...c,guide_reference:{...c.guide_reference,condition:"unknown"}};const checks={guide_in_gallery:gallery.includes("Provisional guide reference $0.20"),guide_in_detail:detail.includes("Provisional guide reference $0.20"),condition_warning:detail.includes("Actual condition unknown; near-mint guide only"),total_exclusion:total===before&&displayed===document.getElementById("stat-estimate").textContent&&value(c)===-1,history_disclaimer:detail.includes("Excluded from collection value and price history"),bad_condition_hidden:publicGuideReference(denied)===null,actual_data_unchanged:state.cards.length===1649&&state.cards.every(x=>x.guide_reference===undefined)};return checks})()""")
                        assert result and all(result.values()),result
                        receipts.append(dict(width=width,height=height,checks=result))
                finally:ws.close()
            finally:
                proc.terminate()
                try:proc.wait(timeout=10)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
    finally:server.shutdown();server.server_close();th.join()
    result=dict(schema="jaytree.public.guide-reference-browser-preview.v1",viewports=receipts,actual_public_catalog_records=1649,synthetic_reference_only=True,external_host_resolution_blocked=True,production_writes=0)
    with a.out.open("x",encoding="utf8") as f:json.dump(result,f,indent=2)
    print(json.dumps(result))
if __name__=="__main__":main()
