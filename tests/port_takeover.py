"""Print an isolated ucode test. Pipe to ucode on OpenWrt. No filesystem or service calls."""
from pathlib import Path
source = Path('root/usr/libexec/ike-manager/compat.uc').read_text()
block = source[source.index('export function stockIdle'):source.index('function disconnect(')]
print(r"""
'use strict';
let running=true, enabled=true, foreign=false, custom=false, active=false, fail='', calls=[];
function require(ok, msg) { if (!ok) die('IKE: '+msg); }
function message(e) { return e.message; }
const fs={readfile:(file)=>{
    if (file == '/proc/net/pppol2tp') return active ? '1\n2\n3\n4\n5\n6\n7' : '';
    if (file == '/etc/xl2tpd/xl2tp-secrets') return '# empty';
    return custom ? '[global]\n[lns test]' : '[global]';
}};
function command(args) {
    let op=args[1];
    if (op=='enabled') return {rc:enabled?0:1};
    push(calls,op);
    if (op==fail) die('IKE: injected '+op);
    if (op=='start') running=true;
    if (op=='stop') running=false;
    if (op=='enable') enabled=true;
    if (op=='disable') enabled=false;
    return {rc:0};
}
function run(args) {
    if (args[0]=='netstat') return (foreign||running) ? 'udp  0  0  0.0.0.0:1701  0.0.0.0:*  '+(foreign?'999/other':'123/xl2tpd')+'\n' : '';
    if (args[0]=='ubus') return running ? '{"xl2tpd":{"instances":{"one":{"running":true,"pid":123,"command":["xl2tpd","/etc/xl2tpd/xl2tpd.conf"]}}}}':'{}';
    if (args[0]=='uci') return "xl2tp.globals.use_legacy_config='1'";
    return command(args);
}
""")
print(block.replace('export function', 'function'))
print(r"""
function attempt(consent) {
    calls=[];
    try { releaseStock(consent,()=>{ die('IKE: injected apply'); }); }
    catch(e){ return e.message; }
    die('unexpected success');
}
require(portState().takeover=='running','detection');
require(attempt('stopped') && !length(calls),'stale');
foreign=true; require(portState().blocked && attempt('running') && !length(calls),'foreign'); foreign=false;
custom=true; require(portState().blocked && attempt('running') && !length(calls),'custom'); custom=false;
active=true; require(portState().blocked && attempt('running') && !length(calls),'session'); active=false;
for (let fault in ['stop','disable','']) {
    fail=fault;
    require(index(attempt('running'),'已恢复')>=0 && running && enabled,'rollback '+fault);
}
running=false;
require(index(attempt('stopped'),'已恢复')>=0 && !running && enabled,'stopped rollback');
running=true; fail='start';
require(index(attempt('running'),'回滚未确认')>=0,'failed rollback');
running=true; fail='';
require(releaseStock('running',()=>true) && !running && !enabled,'commit');
require(!portState().blocked && !portState().takeover,'free');
print('PORT-TEST-PASS\n');
""")
