"""Exercise the setup page in an isolated DOM with a fake RPC transport."""
from pathlib import Path
import shutil
from luci_i18n import runtime
import subprocess
import tempfile

js = Path('root/www/luci-static/resources/view/ike-setup.js').read_text().replace("location.protocol!=='https:'", "false")
html = """<meta charset="utf-8"><body><main></main><aside></aside><script>
"""+runtime()+"""
const main=document.querySelector('main'), modal=document.querySelector('aside');
function E(tag,attrs={},children=[]){
 const n=document.createElement(tag);
 for(const [key,val] of Object.entries(attrs))if(key==='click')n.onclick=val;else n.setAttribute(key,val);
 n.append(...children);return n;
}
let state={takeover:'running'}, saved=[], error='',fail=true;
const baseclass={extend:x=>x},L={hasViewPermission:()=>true};
const rpc={declare:({method,params})=>async(...a)=>{
 if(method==='status'&&a[0]===true)return state;
 if(method!=='save')throw Error(method);
 saved.push(Object.fromEntries(params.map((key,i)=>[key,a[i]])));
 return fail?{error:'mock rollback'}:{ok:true};
}};
const ui={showModal:(t,n)=>modal.replaceChildren(t,...n),hideModal:()=>modal.replaceChildren(),
 addNotification:(_,n)=>error=n.textContent};
const page=(function(){"""+js+"""
})();
async function test(){
 const data={host:'test.example.org',l2tp:true,network:{devices:[],wan:'eth0',lan:'eth0',resolver:'192.0.2.1'}};
 main.append(page.render(data));
 const secret=main.querySelector('input[placeholder="24+"]');secret.value='sample';
 const click=async t=>{const b=[...document.querySelectorAll('button')].find(b=>b.textContent===t);
 if(!b)throw Error('missing '+t+' '+error);await b.onclick();};
 const review=()=>click(_('Review')), apply=()=>click(_('Release port and initialize'));
 await review();await click(_('Cancel'));
 if(saved.length||secret.value!=='sample')throw Error('cancel');
 await review();await apply();
 if(error!=='mock rollback'||secret.value!=='sample'||modal.textContent)throw Error('failure');
 fail=false;await review();await apply();
 if(!modal.textContent.includes(_('Initialization complete'))||saved[1].takeover!=='running'||saved[1].psk!=='sample')throw Error('save');
 ui.hideModal();state={blocked:'busy'};await review();
 if(error!=='busy'||modal.textContent)throw Error('busy');
 main.replaceChildren(page.render({...data,l2tp:false}));
 await review();await click(_('Apply'));
 if(saved[2].takeover!=='')throw Error('unrelated takeover');
 document.body.textContent='PASS';
}
test().catch(e=>document.body.textContent=e.message);
</script>"""
for lang in ('en', 'zh-cn'):
    with tempfile.TemporaryDirectory() as d:
        page = Path(d)/'setup.html'
        page.write_text(html)
        raw = subprocess.check_output([shutil.which('google-chrome') or '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
            '--headless','--disable-background-networking','--disable-gpu','--no-first-run',
            '--user-data-dir='+d+'/chrome','--dump-dom',page.as_uri()+'#'+lang],stderr=subprocess.DEVNULL,timeout=25).decode()
        assert '<body>PASS' in raw,raw[:400]
        print('UI-PASS',lang)
