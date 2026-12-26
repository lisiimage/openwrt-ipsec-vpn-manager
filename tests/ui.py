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
const L={hasViewPermission:()=>true}, baseclass={extend:x=>x}, rpc={declare:()=>async()=>({})},
 ui={showModal:(t,n)=>document.body.append(...n)}, poll={add:()=>{}};
const app=(function(){"""+js+"""
})();
const page=app.render([{up:true,rows:[{name:'CN=Lab',ip:'192.0.2.13',peer:'192.0.2.1',age:3,rx:300,tx:400,token:'i-21-0123456789abcdef'}]},{initialized:true,host:"vpn.example.org",clients:[{name:'Lab',exportable:true,serial:'99AA',expires:'2030-01-01'}]}]);
document.body.replaceChildren(page);
const certificateRow=Array.from(page.querySelectorAll('tr')).find(row=>row.innerText.includes('99AA'));
if(certificateRow?.children[4].textContent!=='在线')throw Error('DN session is not linked to its certificate row');
const click=s=>Array.from(document.querySelectorAll('button')).find(e=>e.textContent===s).click();
click('服务器证书');
const hint=document.querySelector('[aria-live="polite"]');
const addr=document.querySelector('input[value="vpn.example.org"]');
if(!hint.textContent.includes('无需操作'))throw Error('initial');
for(const [value,msg] of [['new.example.org','请重新导出并安装客户端配置文件'],['','请填写域名或固定公网 IPv4。'],[' vpn.example.org ','服务器地址未变，现有客户端无需操作。']]){
 addr.value=value;addr.dispatchEvent(new Event('input'));
 if(hint.textContent!==msg)throw Error(value);
}
for(const s of ['新增设备','导出','吊销','断开','加密备份'])click(s);
if(document.body.innerText.includes('192.0.2.13')&&document.querySelectorAll('select').length===2)document.body.textContent='UI-PASS';
</script>"""
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'test.html';p.write_text(html)
 raw=sp.check_output(['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','--headless','--disable-background-networking','--disable-gpu','--no-first-run','--user-data-dir='+d+'/chrome','--dump-dom',p.as_uri()],stderr=sp.DEVNULL,timeout=25).decode()
 assert '<body>UI-PASS' in raw,raw[:300]
 print('UI-PASS')
