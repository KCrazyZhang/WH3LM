/* WH3LM independent Steam markup renderer, based on Steam public formatting syntax.
 * Plain input only: no arbitrary HTML, attributes, scripts or executable URLs. */
const escapeMarkup = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tags = Object.freeze({h1:'h4',h2:'h5',h3:'h6',b:'strong',i:'em',u:'u',strike:'s',s:'s',list:'ul',olist:'ol', '*':'li',table:'table',tr:'tr',td:'td',th:'th',quote:'blockquote',code:'pre',noparse:'span',spoiler:'span',url:'a',img:'img',hr:'hr',br:'br',center:'div',p:'p',color:'span',size:'span',previewyoutube:'a'});
const literal = new Set(['code','noparse','img']);
const validTag = name => Object.hasOwn(tags,name);
function address(input, image=false) {
  let value = String(input ?? '').trim();
  if (image) value = value.replace(/^\{STEAM_CLAN_IMAGE\}\//i,'https://clan.fastly.steamstatic.com/images/');
  if (!image && /^(?:[a-z0-9-]+\.)+[a-z]{2,}(?::\d+)?(?:[/?#]|$)/i.test(value)) value = 'https://' + value;
  if (!/^https?:\/\//i.test(value) || /[\u0000-\u0020\u007f\\]/.test(value)) return null;
  try { const u = new URL(value); return u.username || u.password || !u.hostname ? null : u.href; } catch { return null; }
}
// Build a bounded tree in one pass. Unrecognized/malformed input remains visible text.
function tokenize(source) {
  const input = String(source ?? '').slice(0,200000);
  const root = {name:'root',children:[]}; const stack=[root];
  const current=()=>stack[stack.length-1];
  const add = value => {if(value) current().children.push(value);};
  const pattern=/\[(\/?)([a-z][a-z0-9]*|\*)(?:=([^\]\r\n]{0,4096}))?\]/gi;
  let end=0, match;
  while ((match=pattern.exec(input))!==null) {
    add(input.slice(end,match.index)); end=pattern.lastIndex;
    const token=match[2].toLowerCase(), name=token==='ul'?'list':token==='ol'?'olist':token, closing=Boolean(match[1]);
    const arg=match[3]?.trim().replace(/^("|')(.*)\1$/,'$2');
    if (!validTag(name)) {add(match[0]);continue;}
    if (closing) {
      if(['hr','br','previewyoutube'].includes(name)) continue;
      let pos=stack.length-1;while(pos>0 && stack[pos].name!==name) pos--;
      if(pos>0) stack.length=pos; else add(match[0]);
      continue;
    }
    if (['hr','br','previewyoutube'].includes(name)) {add({name,arg,children:[]});continue;}
    if (literal.has(name)) {
      const finish=new RegExp('\\[/'+name+'\\]','ig'); finish.lastIndex=end;
      const close=finish.exec(input);
      if(close) {add({name,arg,children:[input.slice(end,close.index)]});end=pattern.lastIndex=finish.lastIndex;continue;}
      add(match[0]);continue;
    }
    if(name==='*') {
      let parent=stack.length-1;while(parent>0 && !['list','olist'].includes(stack[parent].name)) parent--;
      if(parent===0){add(match[0]);continue;}stack.length=parent+1;
    }
    if(stack.length>=40){add(match[0]);continue;}
    const node={name,arg,children:[]};add(node);stack.push(node);
  }
  add(input.slice(end));return root;
}
function rawText(node) {return typeof node==='string'?node:node.children.map(rawText).join('');}
function emit(node) {
  if(typeof node==='string') return escapeMarkup(node);
  const {name,arg,children}=node;
  if(name==='img') {
    const src=address(arg||rawText(node),true);
    return src?`<img src="${escapeMarkup(src)}" alt="工坊图片" loading="lazy" referrerpolicy="no-referrer">`:'[图片地址不可用]';
  }
  if(name==='hr') return '<hr>';
  if(name==='br') return '<br>';
  if(name==='previewyoutube') {const id=(arg||'').split(';')[0];return /^[A-Za-z0-9_-]{11}$/.test(id)?`<a href="https://www.youtube.com/watch?v=${id}" rel="noopener noreferrer">查看视频</a>`:'';}
  const body=children.map(emit).join('');
  if(name==='root') return body;
  if(name==='url') {
    const href=address(arg||rawText(node));
    // No nested links or interactive markup inside link labels.
    const title=escapeMarkup(rawText(node)||arg||'链接');
    return href?`<a href="${escapeMarkup(href)}" rel="noopener noreferrer">${title}</a>`:title;
  }
  if(name==='spoiler')return `<details class="wh3lm-spoiler"><summary>展开隐藏内容</summary>${body}</details>`;
  if(name==='center')return `<div class="wh3lm-center">${body}</div>`;
  if(name==='color')return /^(?:#[0-9a-f]{3}|#[0-9a-f]{6}|[a-z]{3,20})$/i.test(arg||'')?`<span style="color:${arg}">${body}</span>`:body;
  if(name==='size') {const sizes={small:11,large:18,'1':10,'2':11,'3':12,'4':14,'5':16,'6':18,'7':20};const n=Object.hasOwn(sizes,arg?.toLowerCase())?sizes[arg.toLowerCase()]:null;return n?`<span style="font-size:${n}px">${body}</span>`:body;}
  if(name==='quote')return `<blockquote>${arg?`<strong>${escapeMarkup(arg)}</strong><br>`:''}${body}</blockquote>`;
  const tag=tags[name];return `<${tag}>${body}</${tag}>`;
}
export const parseWorkshopBbcode = source => tokenize(source);
export const renderWorkshopBbcode = source => emit(tokenize(source));
