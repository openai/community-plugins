import { readFileSync } from 'node:fs';
import { mergeHistoryPages } from './ui/history.mjs';

const asset = name => readFileSync(new URL('./ui/' + name, import.meta.url), 'utf8');

export function panelHtml() {
  return '<!doctype html><html><head><meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width, initial-scale=1">' +
    '<title>Worktree 总览</title><style>' + asset('style.css') + '</style></head><body>' +
    '<main id="app"></main><dialog class="detail-dialog" id="detail-dialog" aria-labelledby="dialog-title">' +
    '<header class="detail-title"><h2 id="dialog-title"></h2><button class="close" type="button" id="dialog-close">关闭</button></header>' +
    '<div class="detail-body" id="dialog-body"></div></dialog>' +
    '<script>' + asset('i18n.js') + '</script><script>window.mergeHistoryPages = ' + mergeHistoryPages.toString() +
    ';</script><script>' + asset('app.js') + '</script></body></html>';
}
