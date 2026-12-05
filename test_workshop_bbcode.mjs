import assert from 'node:assert/strict';
import {renderWorkshopBbcode as render} from './frontend/workshopBbcode.mjs';
const cases=[
 ['[h1]标题[/h1]','<h4>标题</h4>'],['[b][i]nested[/i][/b]','<strong><em>nested</em></strong>'],
 ['[hr][/hr]','<hr>'],['[list][*]one[*]two[/list]','<ul><li>one</li><li>two</li></ul>'],
 ['[olist][*]1[*]2[/olist]','<ol><li>1</li><li>2</li></ol>'],['[noparse][b]x[/b][/noparse]','<span>[b]x[/b]</span>'],
 ['[code]<script>[/code]','<pre>&lt;script&gt;</pre>'],['[table][tr][th]a[/th][td]b[/td][/tr][/table]','<table><tr><th>a</th><td>b</td></tr></table>'],
 ['[url=javascript:alert(1)]x[/url]','x'],['[url=https://example.org/]x[/url]','<a href="https://example.org/" rel="noopener noreferrer">x</a>'],
 ['[url=store.steampowered.com]store[/url]','<a href="https://store.steampowered.com/" rel="noopener noreferrer">store</a>'],
 ['[img]file:///C:/test.png[/img]','[图片地址不可用]'],['[img]data:image/svg+xml,bad[/img]','[图片地址不可用]'],
 ['<img src=x onerror=alert(1)>','&lt;img src=x onerror=alert(1)&gt;'],['[quote=<script>]x[/quote]','<blockquote><strong>&lt;script&gt;</strong><br>x</blockquote>'],
 ['[url=https://user:pass@example.org/]x[/url]','x'],['[unknown]hi[/unknown]','[unknown]hi[/unknown]']
];
for (const [input,expected] of cases) assert.equal(render(input),expected,input);
assert.match(render('[img]https://example.org/x.png[/img]'),/src="https:\/\/example.org\/x.png"/);
assert.match(render('[img]{STEAM_CLAN_IMAGE}/123/abc.png[/img]'),/clan.fastly.steamstatic.com\/images\/123\/abc.png/);
assert.doesNotThrow(()=>render('[b]'.repeat(50000)+'x'));
assert.doesNotMatch(render('[url=https://example.org/\"onmouseover=\"x]hello[/url]'),/"onmouseover="/);
assert.equal(render('[br][/br]'),'<br>');
assert.equal(render('[center]a[/center]'),'<div class="wh3lm-center">a</div>');
assert.equal(render('[ul][*]a[/ul]'),'<ul><li>a</li></ul>');
assert.equal(render('[color=#123456]x[/color]'),'<span style="color:#123456">x</span>');
assert.equal(render('[color=red;position:fixed]x[/color]'),'x');
assert.equal(render('[size=large]x[/size]'),'<span style="font-size:18px">x</span>');
assert.equal(render('[size=constructor]x[/size]'),'x');
assert.match(render('[previewyoutube=dQw4w9WgXcQ;full]'),/youtube.com\/watch/);
assert.equal(render('[previewyoutube=javascript:bad]'),'');
assert.match(render('[spoiler]隐藏[/spoiler]'),/<details/);
console.log('31 BBCode checks passed');
