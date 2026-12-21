"""Offline DOM smoke test with simulated LuCI methods, no production writes."""
from pathlib import Path
import subprocess as sp,tempfile
js=Path('root/www/luci-static/resources/view/ike-manager.js').read_text().replace("location.protocol==='https:'","true")
html="""<meta charset="utf-8"><body><script>
window.onerror=(m)=>document.body.textContent=m;
function E(t,attrs={},children=[]){
 const n=document.createElement(t);
 for(const [k,v] of Object.entries(attrs)) if(k==='click')n.addEventListener(k,v);else n.setAttribute(k,v);
 n.append(...children);return n
}
const L={hasViewPermission:()=>true}, view={extend:x=>x}, rpc={declare:()=>async()=>({})},
 ui={showModal:(t,n)=>document.body.append(...n)}, poll={add:()=>{}};
const app=(function(){"""+js+"""
})();
const sess="im-v2: #21, ESTABLISHED, IKEv2\\n  remote 'Lab' @ 192.0.2.1[4500] [192.0.2.13]\\n  established 3s ago";
const page=app.render([{up:true,sas:sess},{initialized:true,clients:[{name:'Lab',exportable:true,serial:'99AA',expires:'2030-01-01'}]}]);
document.body.replaceChildren(page);
const click=s=>Array.from(document.querySelectorAll('button')).find(e=>e.textContent===s).click();
for(const s of ['新增设备','导出','吊销','断开','加密备份'])click(s);
if(document.body.innerText.includes('192.0.2.13')&&document.querySelectorAll('select').length===2)document.body.textContent='UI-PASS';
</script>"""
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'test.html';p.write_text(html)
 raw=sp.check_output(['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','--headless','--disable-background-networking','--disable-gpu','--no-first-run','--user-data-dir='+d+'/chrome','--dump-dom',p.as_uri()],stderr=sp.DEVNULL,timeout=25).decode()
 assert '<body>UI-PASS' in raw,raw[:300]
 print('UI-PASS')
