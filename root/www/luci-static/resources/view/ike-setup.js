'use strict';
'require baseclass';
'require rpc';
'require ui';

const calls={};
for(const [method,params] of Object.entries({
    status:[],save:['host','address','out','dns','pool','lpool','xpool','v2','xauth','l2tp','psk','name','password','internet','home','lan'],
    backup:[],begin:[],append:['token','data','offset'],read:['token','offset'],
    preview:['token','key'],restore:['token','key','digest'],discard:['token']
})) {
    const call=rpc.declare({object:'ike.setup',method,params,reject:true});
    calls[method]=async(...args)=>{
        const res=await call(...args);
        if(!res||res.error)throw Error(res?.error||'No response');
        return res;
    };
}
const text=v=>document.createTextNode(String(v??''));
const label=(t,v)=>E(t,{},[text(v)]);
const row=(...children)=>E('div',{style:'display:flex;gap:1rem;align-items:center;flex-wrap:wrap;margin:1rem 0'},children);
const item=(name,input)=>E('label',{style:'display:grid;gap:.4rem'},[text(name),input]);
const field=(val='',placeholder='',type='text')=>E('input',{type,value:val,placeholder,autocomplete:'off',class:'cbi-input-text'});
const check=on=>{const x=E('input',{type:'checkbox'});x.checked=on;return x;};
const toggle=(name,x)=>E('label',{},[x,text(' '+name)]);
function button(title,fn,primary=false){
    const b=E('button',{type:'button',class:'btn cbi-button '+(primary?'cbi-button-positive':''),click:async()=>{
        if(b.disabled)return;
        b.disabled=true;
        try{await fn();}catch(e){ui.addNotification(null,label('p',e.message||e),'error');}
        finally{b.disabled=false;}
    }},[text(title)]);
    return b;
}
function secret(title,input){
    return item(title,row(input,button('Generate / 生成',()=>{
        input.value=Array.from(crypto.getRandomValues(new Uint8Array(20)),b=>b.toString(16).padStart(2,'0')).join('');
        input.type='text';
    })));
}
const close=()=>ui.hideModal();
function summary(d){
    return [
        label('p',(d.host||'—')+' · '+(d.listen||d.address||'—')+' · DNS '+(d.dns||'—')),
        label('p',d.access?
            'Internet / 互联网 '+(d.access.internet?d.out:'OFF')+' · Home LAN / 家庭局域网 '+(d.access.home?d.access.lan:'OFF'):
            'Legacy egress / 原转发出口 '+(d.out||'OFF')),
        label('p',['v2','l2tp','xauth'].map((k,i)=>['IKEv2','L2TP','XAuth'][i]+' '+(d[k]?['pool','lpool','xpool'].map(x=>d[x])[i]:'OFF')).join(' · '))
    ];
}
async function backup(){
    const meta=await calls.backup(), bytes=new Uint8Array(meta.size);
    try{
        for(let n=0;n<meta.size;){
            const data=atob((await calls.read(meta.token,n)).data);
            if(!data.length)throw Error('Incomplete backup');
            bytes.set(Uint8Array.from(data,x=>x.charCodeAt(0)),n);
            n+=data.length;
        }
    }finally{await calls.discard(meta.token);}
    ui.showModal('Recovery key / 恢复密钥',[
        label('p','Save this key separately. 关闭后无法再次查看密钥，请与文件分开保存。'),
        label('pre',meta.password),
        row(button('Download / 下载加密备份',()=>{
            const a=document.createElement('a');
            a.download='ipsec-manager.enc';
            a.href=URL.createObjectURL(new Blob([bytes],{type:'application/octet-stream'}));
            a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
        },true),button('Close / 关闭',close))
    ]);
}
async function preview(file,key){
    if(!file||!file.size||file.size>16777216||!key)throw Error('Select a backup (≤16 MiB) and enter the key / 请选择备份并填写密钥');
    const {token}=await calls.begin();
    try{
        for(let n=0;n<file.size;n+=12288){
            const bytes=new Uint8Array(await file.slice(n,n+12288).arrayBuffer());
            await calls.append(token,btoa(String.fromCharCode(...bytes)),n);
        }
        const v=await calls.preview(token,key);
        ui.showModal('Verify backup / 核对备份',[
            ...summary(v),label('p','Certificates / 证书 '+(v.clients||0)+' · CRL #'+(v.crlNumber||0)+' · Revoked / 已吊销 '+(v.revoked||0)+' · Accounts / 用户 '+v.accounts),
            label('pre',v.fingerprint||'No CA / 无 CA'),
            label('p','Use the latest backup only. 请核实吊销记录为最新，确认旧签发端已停写。'),
            row(button('Cancel / 取消',async()=>{close();await calls.discard(token);}),button('Restore / 确认恢复',async()=>{
                await calls.restore(token,key,v.digest);location.reload();
            },true))
        ]);
    }catch(e){await calls.discard(token);throw e;}
}
return baseclass.extend({
    handleSave:null,handleSaveApply:null,handleReset:null,
    load(){return calls.status();},
    render(d){
        const root=E('div',{},[label('h2','IPsec Setup / 初始化向导')]);
        if(d.configured||d.initialized)root.append(...summary(d));
        if(location.protocol!=='https:'||!L.hasViewPermission()){
            root.append(label('p','HTTPS and write permission required / 需 HTTPS 与管理权限'));return root;
        }
        if(d.configured||d.initialized){
            root.append(row(button('Backup all / 全量加密备份',backup,true)),label('p','Includes all managed protocols, credentials and revocations. 包含三种协议设置、证书、私钥、吊销记录、PSK 和用户权限。'));
        }else{
            const file=E('input',{type:'file'}),key=field('','','password');
            root.append(E('details',{},[label('summary','Restore backup / 从备份恢复'),
                row(item('Backup / 备份文件',file),item('Recovery key / 恢复密钥',key),button('Preview / 预览恢复',()=>preview(file.files[0],key.value.trim())))]));
        }
        const v=check(d.configured?d.v2:true),l=check(d.l2tp),x=check(d.xauth);
        const net=d.network||{devices:[]};
        function select(options,value){
            if(value&&!options.some(([k])=>k===value))options.push([value,value+' · Check / 请核实']);
            const el=E('select',{class:'cbi-input-select'},options.map(([k,t])=>E('option',{value:k},[text(t)])));
            el.value=value;
            return el;
        }
        const numeric=h=>/^[0-9.]+$/.test(h);
        const mode=select([['domain','Domain / 域名 (DDNS)'],['ip','Static public IPv4 / 固定公网 IPv4']],numeric(d.host)?'ip':'domain');
        const host=field(d.host);
        host.readOnly=mode.disabled=d.initialized;
        const help=label('p','');
        function hint(){
            host.placeholder=mode.value==='ip'?'IPv4':'vpn.example.com';
            help.textContent=d.initialized?'Change via IKEv2 certificate renewal / 更换身份请到 IKEv2 管理页换发服务器证书':
                mode.value==='ip'?'Use a permanent public address. IP changes require a new certificate. 请使用固定公网地址，变更后需要换证。':
                'Point DNS to your public IP. 动态公网 IP 请使用 DDNS，只填域名。';
        }
        mode.onchange=()=>{host.value='';hint();};hint();
        const identity=E('div',{},[row(item('Address type / 地址类型',mode),item('Server address / 服务器地址',host)),help]);
        const listen=[['','Select / 请选择']],egress=[['','Select / 请选择']];
        for(const {device,names,ips} of net.devices){
            const title=[names.join('/'),device,ips.join(', ')].filter(Boolean).join(' · ');
            if(ips.length===1)listen.push([device,title]);
            for(const ip of ips)listen.push([ip,ip+' · '+device+' (fixed / 固定)']);
            egress.push([device,title]);
        }
        const wan=net.wan||'';
        const addr=select(listen,d.configured?(d.listen||d.address):wan);
        const old=d.configured&&!d.access;
        const internet=check(d.access?d.access.internet:!old||!!d.out);
        const home=check(d.access?d.access.home:!old);
        const out=select([...egress],d.out||wan);
        const lan=select([...egress],d.access?.lan||net.lan||'');
        const advanced=E('details');
        const syncAccess=()=>{
            out.disabled=!internet.checked;
            lan.disabled=!home.checked;
        };
        internet.onchange=home.onchange=syncAccess;syncAccess();
        const dns=field(d.configured?d.dns:net.resolver||'','IPv4');
        const pool=field(d.pool),lp=field(d.lpool),xp=field(d.xpool),psk=field('',d.hasPsk?'Keep / 留空保留':'24+','password');

        const name=field(),password=field('','12+','password');
        advanced.append(label('summary','Advanced / 高级设置 · 接口、DNS 和地址池'),
            row(item('Listen / 监听接口',addr),item('Internet interface / 互联网出口',out),item('LAN interface / 家庭局域网接口',lan),item('DNS',dns)),
            label('p','One device can serve both networks. 单网卡可共用同一接口。DNS 可修改。'),
            row(item('IKEv2 /24',pool),item('L2TP /24',lp),item('XAuth /24',xp)));
        if(!addr.value||!dns.value||(internet.checked&&!out.value)||(home.checked&&!lan.value))advanced.open=true;
        root.append(label('h3','1 · Protocols / 协议'),row(toggle('IKEv2',v),toggle('L2TP/IPsec',l),toggle('Cisco XAuth',x)),
            label('p','IKEv1 is optional. 兼容协议使用共享 PSK，直接填写 IP 即可接入。旧 CA 迁移请先在 IKEv2 页面离线导入。'),
            identity,label('h3','2 · Client access / VPN 客户端访问权限'),
            row(toggle('Internet / 允许访问互联网',internet),toggle('Home LAN / 允许访问家庭局域网',home)),
            label('p','Applies to all VPN clients. 三种协议共用此设置。两项都关闭时仅允许建立隧道。'),
            label('p',old?'Legacy rules stay active until Apply. 旧版规则仍在生效，请核对权限，确认应用后切换。':
                'Review interfaces before applying / 确认应用前请核对自动选择的接口。'),
            advanced);
        const auth=E('div',{},[label('h3','3 · Shared access / 兼容协议凭据'),
            row(secret('PSK',psk),item('New user / 新用户',name),secret('Password / 密码',password)),
            label('p','Save generated credentials before applying. 先保存生成的凭据。已有账号可留空，独立权限在“L2TP/Cisco IPsec管理”页管理。')]);
        const sync=()=>{identity.style.display=v.checked?"":"none";auth.hidden=!(l.checked||x.checked);auth.style.display=auth.hidden?'none':'';};
        v.onchange=l.onchange=x.onchange=sync;sync();
        root.append(auth,row(button('Review / 核对配置',()=>{
            const values=[host,addr,out,dns,pool,lp,xp].map(e=>e.value.trim());
            if(!v.checked&&!d.initialized)values[0]="";
            const [h,a,o,r,p,b,c]=values;
            if(v.checked&&(!h||(mode.value==='ip'?!/^([0-9]{1,3}\.){3}[0-9]{1,3}$/.test(h):numeric(h)||!h.includes('.'))))
                throw Error('Check server address and type / 请核对地址类型和服务器地址');
            if((v.checked||x.checked||l.checked)&&(!a||!r||(internet.checked&&!o)||(home.checked&&!lan.value))){
                advanced.open=true;
                throw Error('Check interfaces and DNS / 请在高级设置选择所需接口并填写 DNS');
            }
            const access={internet:internet.checked,home:home.checked,lan:lan.value};
            const flags=[v.checked,x.checked,l.checked];
            const credentials=auth.hidden?['','','']:[psk.value,name.value.trim(),password.value];
            ui.showModal('Confirm / 确认配置',[
                ...summary({access,host:h,address:a,out:o,dns:r,pool:p,lpool:b,xpool:c,v2:v.checked,xauth:x.checked,l2tp:l.checked}),
                label('p','Changes may disconnect VPN clients. 应用后可能断开受影响的 VPN 会话。'),
                row(button('Cancel / 取消',close),button('Apply / 确认应用',async()=>{
                    await calls.save(...values,...flags,...credentials,access.internet,access.home,access.lan);location.reload();
                },true))
            ]);
        },true)),label('p','Next, issue client certificates under IKEv2. 初始化后可前往 IKEv2 页面签发客户端证书。'));
        return root;
    }
});
