'use strict';
'require view';
'require rpc';
'require ui';

const calls={};
for(const [method,params] of Object.entries({
    status:[],save:['host','address','out','dns','pool','lpool','xpool','v2','xauth','l2tp','psk','name','password'],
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
        label('p',(d.host||'—')+' · '+(d.listen||d.address||'—')+' · DNS '+(d.dns||'—')+' · '+(d.out||'No forwarding / 不转发')),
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
return view.extend({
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
        const host=field(d.host,'vpn.example.com'),addr=field(d.listen||d.address,'IPv4 / device'),dns=field(d.dns,'IPv4'),out=field(d.out,'Optional / 可选');
        host.readOnly=d.initialized;
        const pool=field(d.pool),lp=field(d.lpool),xp=field(d.xpool),psk=field('',d.hasPsk?'Keep / 留空保留':'24+','password');

        const name=field(),password=field('','12+','password');
        root.append(label('h3','1 · Protocols / 协议'),row(toggle('IKEv2',v),toggle('L2TP/IPsec',l),toggle('Cisco XAuth',x)),
            label('p','IKEv1 is optional. 兼容协议使用共享 PSK，直接填写 IP 即可接入。旧 CA 迁移请先在 IKEv2 页面离线导入。'),
            label('h3','2 · Network / 网络'),
            row(item('Server domain / 证书域名',host),item('Listen / 监听地址或设备',addr),item('DNS',dns),item('Egress / 转发设备',out)),
            label('p','Blank egress disables forwarding. 填写出口将允许隧道用户访问该出口并启用地址转换。'),
            row(item('IKEv2 /24',pool),item('L2TP /24',lp),item('XAuth /24',xp)));
        const auth=E('div',{},[label('h3','3 · Shared access / 兼容协议凭据'),
            row(secret('PSK',psk),item('New user / 新用户',name),secret('Password / 密码',password)),
            label('p','Save generated credentials before applying. 先保存生成的凭据。已有账号可留空，独立权限在兼容接入页管理。')]);
        const sync=()=>{auth.hidden=!(l.checked||x.checked);auth.style.display=auth.hidden?'none':'';};
        l.onchange=x.onchange=sync;sync();
        root.append(auth,row(button('Review / 核对配置',()=>{
            const values=[host,addr,out,dns,pool,lp,xp].map(e=>e.value.trim());
            const [h,a,o,r,p,b,c]=values;
            if(v.checked&&!h)throw Error('IKEv2 requires a domain / 请输入证书域名');
            const flags=[v.checked,x.checked,l.checked];
            const credentials=auth.hidden?['','','']:[psk.value,name.value.trim(),password.value];
            ui.showModal('Confirm / 确认配置',[
                ...summary({host:h,address:a,out:o,dns:r,pool:p,lpool:b,xpool:c,v2:v.checked,xauth:x.checked,l2tp:l.checked}),
                label('p','Changes may disconnect VPN clients. 应用后可能断开受影响的 VPN 会话。'),
                row(button('Cancel / 取消',close),button('Apply / 确认应用',async()=>{
                    await calls.save(...values,...flags,...credentials);location.reload();
                },true))
            ]);
        },true)),label('p','Next, issue client certificates under IKEv2. 初始化后可前往 IKEv2 页面签发客户端证书。'));
        return root;
    }
});
