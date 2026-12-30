"""Load the actual LuCI PO for offline browser tests."""
import gettext
import io
import json
from pathlib import Path
import subprocess


def runtime():
    po = 'po/zh_Hans/ikev2-manager.po'
    mo = subprocess.check_output(['msgfmt', '--check', '-o', '-', po])
    catalog = gettext.GNUTranslations(io.BytesIO(mo))
    translations = {k: v for k, v in catalog._catalog.items() if k}
    errors = Path('root/www/luci-static/resources/ike-errors.js').read_text()
    return """
const translations = %s;
const english = location.hash === '#en';
const _ = key => english ? key : translations[key] ?? key;
String.prototype.format = function(...args) { return this.replace(/%%s/g, () => args.shift()); };
const errors = (function(baseclass){%s})({extend: x => x});
const failure = errors.message('UDP 1701 已占用（未知进程），请手动检查，未停用服务。');
if (!failure.includes(english ? 'Unknown process' : '未知进程')) throw Error(failure);
if (_('Setup wizard') !== (english ? 'Setup wizard' : '初始化向导')) throw Error('language');
""" % (json.dumps(translations), errors)
