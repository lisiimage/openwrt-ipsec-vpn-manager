'use strict';
// Internal operations only. The parent transaction holds the configuration lock.
import { stdin } from 'fs';
import { resolve, validate, deploy, stockIdle } from './compat.uc';
import { require, message } from './runtime.uc';

try {
    let raw = stdin.read(1048577);
    require(raw && length(raw) <= 1048576, '配置过大');
    let q = json(raw);
    if (ARGV[0] == 'check') {
        resolve(q.config);
        validate(q.config);
        print(sprintf('%J', {address:q.config.address, stockIdle:q.config.l2tp && stockIdle()}));
    } else if (ARGV[0] == 'apply') {
        deploy(q.config, q.old);
        print('{"ok":true}');
    } else die('IKE: 未知操作');
} catch (e) {
    print(sprintf('%J', {error:message(e)}));
    exit(1);
}
