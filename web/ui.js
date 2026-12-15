'use strict';
const $ = id=>document.getElementById(id);
const config = {style:'mist',ratio:'9:16',duration:15};
const picks = [];
let sampleFields = null;
let id = '', running = false, timer, dirty = false, stopRequested = false;
const sizes = {'9:16':'720 × 1280','1:1':'960 × 960','16:9':'1280 × 720'};
const sleep = ms=>new Promise(done=>setTimeout(done,ms));
const headers = {'X-FrameMint':'1'};
function message(s, bad=false){
  $('message').textContent=s;
  $('message').classList.toggle('bad',bad);
}
function selected(){
  document.querySelectorAll('.choices').forEach(box=>{
    for (const btn of box.children){
      const yes = String(config[box.dataset.field])===btn.dataset.v;
      btn.classList.toggle('active',yes);
      btn.setAttribute('aria-pressed',yes);
    }
  });
  $('spec').textContent=sizes[config.ratio]+'　·　'+config.duration+' 秒';
}
function change(){
  selected();
  if(picks.length){
    dirty=true;
    message('设置已修改，点击生成后更新成片。');
    $('make').querySelector('span').textContent='生成广告视频';
  }
}
document.querySelectorAll('.choices').forEach(box=>{
  for(const btn of box.children) btn.onclick=()=>{
    config[box.dataset.field]=box.dataset.field==='duration'?Number(btn.dataset.v):btn.dataset.v;
    change();
  };
});
document.querySelectorAll('details input, .tools input').forEach(input=>input.oninput=change);
function controls(){
  for(const el of document.querySelectorAll('.settings button, .settings input')){
    el.disabled=running || (el===$('cutout') && el.dataset.off==='yes');
  }
  $('busy').hidden=!running;
  $('make').querySelector('span').textContent=running?'正在生成…':!picks.length?'上传图片并生成':dirty?'生成广告视频':'重新生成';
}
function strip(){
  const row=$('strip');
  row.replaceChildren();
  row.hidden=!picks.length;
  $('drop').hidden=!!picks.length;
  for(const item of picks){
    const div=document.createElement('div'), pic=new Image(), remove=document.createElement('button');
    pic.src=item.url; pic.alt=item.file.name;
    remove.textContent='×';remove.setAttribute('aria-label','移除 '+item.file.name);
    remove.onclick=()=>{
      clearTimeout(timer);
      URL.revokeObjectURL(item.url);
      picks.splice(picks.indexOf(item),1);
      if(item.sample && sampleFields){
        for(const key of ['name','tagline','cta'])$(key).value=sampleFields[key];
        config.style=sampleFields.style;
        sampleFields=null;
      }
      strip(); change();
      if(!picks.length){
        $('movie').pause();$('movie').hidden=true;$('movie').removeAttribute('src');$('movie').load();
        $('poster').hidden=$('tag').hidden=false;
        $('download').removeAttribute('href');$('download').setAttribute('aria-disabled','true');
        $('result').textContent='MP4　·　24 fps　·　无水印';message('');
      }
      controls();
    };
    div.append(pic,remove);row.append(div);
  }
  if(picks.length<4){
    const add=document.createElement('button');add.className='add';add.textContent='+';
    add.setAttribute('aria-label','添加产品图');add.onclick=()=>$('files').click();row.append(add);
  }
}
async function add(files,sample=false){
  if(running||!files.length)return;
  if(files.length+picks.length>4)return message('每条短片最多 4 张图。',true);
  if(files.some(f=>!['image/jpeg','image/png','image/webp'].includes(f.type)||!f.size||f.size>12*1024**2))
    return message('请使用 12 MB 以内的 JPG、PNG 或 WebP 图片。',true);
  if([...picks.map(p=>p.file),...files].reduce((s,f)=>s+f.size,0)>40*1024**2)
    return message('图片总大小请控制在 40 MB 内。',true);
  clearTimeout(timer);
  for(const file of files)picks.push({file,url:URL.createObjectURL(file),sample});
  dirty=true;strip();controls();message('已添加图片，即将自动生成…');
  timer=setTimeout(generate,450);
}
$('files').onchange=e=>{add([...e.target.files]);e.target.value=''};
$('drop').onclick=()=>$('files').click();
document.ondragover=e=>{e.preventDefault();$('drop').classList.add('over')};
document.ondragleave=()=>$('drop').classList.remove('over');
document.ondrop=e=>{e.preventDefault();$('drop').classList.remove('over');add([...e.dataTransfer.files])};
$('demo').onclick=async()=>{
  if(picks.length)return message('请先移除已选图片，再试用示例图。');
  const canvas=document.createElement('canvas');
  canvas.width=880;canvas.height=1640;
  await $('can').decode();
  canvas.getContext('2d').drawImage($('can'),0,0);
  canvas.toBlob(blob=>{
    if(picks.length)return;
    sampleFields={style:config.style,name:$('name').value,tagline:$('tagline').value,cta:$('cta').value};
    config.style='peach';$('name').value='橙意满满';$('tagline').value='一口清爽，满是橙香';$('cta').value='';
    selected();add([new File([blob],'Melo.png',{type:'image/png'})],true);
  });
};
async function cancel(){
  stopRequested=true;
  $('cancel').disabled=true;
  if(id)await fetch('/cancel/'+id,{method:'POST',headers});
}
$('cancel').onclick=cancel;
$('make').onclick=()=>picks.length?generate():$('files').click();
async function generate(){
  clearTimeout(timer);
  if(running||!picks.length)return;
  id='';running=true;stopRequested=false;controls();
  $('cancel').disabled=false;
  $('movie').pause();
  $('progress').textContent='正在准备画面';
  document.querySelector('progress').value=1;
  $('thumb').src=picks[0].url;
  message('请保持本地服务运行。');
  if(matchMedia('(max-width:930px)').matches)$('stage').scrollIntoView({behavior:'smooth',block:'center'});
  try{
    const files=picks.map(p=>p.file);
    const opts={...config,music:$('music').checked,cutout:$('cutout').checked,sizes:files.map(f=>f.size)};
    for(const field of ['name','tagline','cta'])opts[field]=$(field).value.trim();
    const meta=new TextEncoder().encode(JSON.stringify(opts));
    const prefix=new DataView(new ArrayBuffer(4));prefix.setUint32(0,meta.length);
    const response=await fetch('/make',{method:'POST',headers,body:new Blob([prefix,meta,...files])});
    const job=await response.json();
    if(!response.ok)throw Error(job.error||'无法创建任务');
    id=job.id;
    if(stopRequested)await cancel();
    for(;;){
      await sleep(380);
      const r=await fetch('/status/'+id);
      if(!r.ok)throw Error('任务状态不可用，请检查本地服务。');
      const state=await r.json();
      $('progress').textContent=state.message+'　'+state.percent+'%';
      document.querySelector('progress').value=state.percent;
      if(state.status==='failed')throw Error(state.message);
      if(state.status==='cancelled'){message('已停止，可修改设置后重新生成。');break;}
      if(state.status==='done'){
        const url='/movie/'+id;
        $('movie').src=url;
        $('movie').hidden=false;
        $('poster').hidden=$('tag').hidden=true;
        $('movie').muted=true;
        $('movie').play().catch(()=>{});
        $('download').href=url;$('download').download='FrameMint-'+id.slice(0,8)+'.mp4';
        $('download').setAttribute('aria-disabled','false');
        $('result').textContent='MP4　·　'+[...new Set(state.kinds)].join(' / ');
        message('已保存到 outputs 文件夹。'+(opts.music?'预览默认静音，可在播放器中开启声音。':''));
        dirty=false;
        break;
      }
    }
  }catch(err){message(err.message==='Failed to fetch'?'连接中断，请重新启动本地工具。':err.message,true)}
  finally{running=false;controls()}
}
fetch('/info').then(r=>r.json()).then(info=>{
  if(!info.model){
    $('cutout').checked=false;$('cutout').dataset.off='yes';$('cutout').disabled=true;
    $('cutout').parentElement.lastChild.textContent='抠图模型未安装';
    message('将保留原图。请运行 vision.py 安装抠图模型。');
  }
}).catch(()=>message('请通过 Start.cmd 打开本地工具。',true));
selected();
