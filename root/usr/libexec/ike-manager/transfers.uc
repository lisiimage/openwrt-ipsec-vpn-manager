'use strict';
import * as fs from 'fs';
import { require, directory, command } from './runtime.uc';

const cache = '/var/run/ike-transfers';
const limit = 16777216;
const chunk = 12288;

function entry(token) {
    require(type(token) == 'string' && length(token) == 48 && match(token, /^[a-f0-9]{48}$/), '传输标识无效');
    let path = cache + '/' + token;
    let s = fs.lstat(path);
    require(s?.type == 'file' && s.uid == 0 && s.nlink == 1 && !(s.mode & 077) &&
            s.size <= limit, '传输已过期');
    return {path, size:s.size};
}

export function prepare() {
    directory(cache);
    let st = fs.lstat(cache);
    require(st.uid == 0 && fs.chmod(cache, 0700), '传输目录不安全');
    let count = 0;
    for (let name in fs.lsdir(cache)) {
        let path = cache + '/' + name;
        let s = fs.lstat(path);
        if (s && s.type == 'file' && s.mtime < time() - 900 && fs.unlink(path)) continue;
        count++;
    }
    return count;
}

export function transfer(op, q) {
    let count = prepare();
    if (op == 'begin') {
        require(count < 8, '临时文件过多，稍后再试');
        let rng = fs.open('/dev/urandom', 'r');
        let token = hexenc(rng.read(24));
        rng.close();
        let path = cache + '/' + token;
        require(length(token) == 48 && !fs.lstat(path), '生成传输标识失败');
        let f = fs.open(path, 'wx', 0600);
        require(f && f.close(), '无法创建传输文件');
        return {token, size:0, password:''};
    }
    let item = entry(q.token);
    if (op == 'discard') {
        require(fs.unlink(item.path), '清理传输文件失败');
        return {ok:true};
    }
    require(type(q.offset) == 'int' && q.offset >= 0, '传输位置无效');
    if (op == 'read') {
        require(q.offset < item.size, '读取位置无效');
        let f = fs.open(item.path, 'r');
        require(f && f.seek(q.offset), '读取位置无效');
        let bytes = f.read(chunk);
        f.close();
        require(length(bytes) == min(chunk, item.size - q.offset), '读取备份失败');
        return {data:b64enc(bytes)};
    }
    require(op == 'append' && q.offset == item.size && type(q.data) == 'string' &&
            length(q.data) <= 16384, '文件过大或上传顺序错误');
    let block = b64dec(q.data);
    require(length(block) > 0 && length(block) <= chunk && b64enc(block) === q.data &&
            item.size + length(block) <= limit, '分块无效或文件过大');
    let f = fs.open(item.path, 'a');
    require(f, '无法打开传输文件');
    let ok = f.write(block) == length(block) && f.flush();
    if (!f.close() || !ok) {
        fs.unlink(item.path);
        die('IKE: 写入失败，请重新上传');
    }
    return {ok:true};
}

// The returned password is never written into the downloadable archive.
export function backup(helper, pki, config) {
    require(prepare() < 8, '临时文件过多，稍后再试');
    let raw = sprintf('%J', {pki, config});
    let header = 'IPSEC-MANAGER' + hexdec('0002');
    let size = length(raw) + length(header) + 28;
    require(size <= limit, '归档超出 16 MiB');
    let r = command([helper, 'seal'], 30000, raw, true, true);
    require(r.rc === 0 && length(r.data) == size + 32 &&
            substr(r.data, 32, length(header)) === header, '加密备份失败');
    let item = transfer('begin', {});
    let path = cache + '/' + item.token;
    try {
        let f = fs.open(path, 'w', 0600);
        require(f && f.write(substr(r.data, 32)) == size && f.flush() && f.close() &&
                entry(item.token).size == size, '写入备份失败');
        return {token:item.token, size, password:b64enc(substr(r.data, 0, 32))};
    } catch (e) {
        fs.unlink(path);
        die(e.message);
    }
}
