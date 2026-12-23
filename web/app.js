const $=s=>document.querySelector(s)
const clock=t=>new Date(t*1000).toLocaleTimeString('zh-CN',{hour12:false})
function size(n){
  let i=0
  while(n>=1024 && i<4){n/=1024;i++}
  return n.toFixed(i?2:0)+' '+['B','KiB','MiB','GiB','TiB'][i]
}
let data,by=1,expanded=new Set()
function chart(){
  const c=$('canvas'),w=c.clientWidth,h=c.clientHeight,r=devicePixelRatio
  c.width=w*r;c.height=h*r
  const ctx=c.getContext('2d');ctx.scale(r,r)
  const {trend,since,step,now}=data
  const count=Math.floor((now-since)/step)+1,dx=(w-94)/count
  const peak=Math.max(1,...trend.flatMap(t=>t.slice(1)))
  ctx.font='11px sans-serif';ctx.fillStyle='#667687'
  for(let j=0;j<=4;j++){
    const y=20+j*40
    ctx.fillText(size(peak*(4-j)/4),9,y+4)
    ctx.fillStyle='#e4ebef';ctx.fillRect(78,y,w-93,1);ctx.fillStyle='#667687'
  }
  const ticks=w<550?3:6
  for(let j=0;j<ticks;j++){
    const i=Math.floor((count-1)*j/(ticks-1)),t=since+i*step
    const label=step<8640?clock(t).slice(0,5):new Date(t*1000).toLocaleDateString('zh-CN',{month:'numeric',day:'numeric'})+' '+clock(t).slice(0,2)+'时'
    ctx.fillText(label,Math.min(w-70,75+i*dx),202)
  }
  for(const [i,u,d] of trend){
    for(const [k,v] of [u,d].entries()){
      ctx.fillStyle=k?'#069879':'#6765d5'
      if(v)ctx.fillRect(78+(i+k/2)*dx,180,Math.max(1,dx*.42),-Math.max(2,v/peak*160))
    }
  }
  c.onmousemove=e=>{
    const i=Math.floor((e.offsetX-78)/dx),[,u,d]=trend.find(t=>t[0]===i)||[i,0,0]
    c.title=clock(since+i*step)+' 起 ↑ '+size(u)+' ↓ '+size(d)
  }
}
function group(rows,key){
  const map=new Map()
  for(const row of rows){
    const name=row[key]
    if(!map.has(name))map.set(name,{name,u:0,d:0,rows:[]})
    const g=map.get(name);g.u+=row[3];g.d+=row[4];g.rows.push(row)
  }
  return [...map.values()].sort((a,b)=>b.u+b.d-a.u-a.d)
}
function add(parent,tag,text,cls=''){
  const el=document.createElement(tag);el.textContent=text;el.className=cls;parent.append(el);return el
}
function render(){
  if(!data)return
  const {rows,rules,alerts}=data
  const sums=group(rows,0),get=k=>sums.find(g=>g.name===k)||{u:0,d:0}
  const p=get('代理'),d=get('直连'),m=get('未知')
  $('#metrics').replaceChildren()
  for(const [label,v] of [['代理合计',p.u+p.d],['↑ 上传',p.u],['↓ 下载',p.d],['直连',d.u+d.d],['未归因',m.u+m.d]]){
    add(add($('#metrics'),'div',label),'b',size(v))
  }
  function wrong([route,,domain]){
    return route!=='未知' && rules[route==='代理'?'expected_direct':'expected_proxy'].some(x=>domain===x||domain.endsWith('.'+x))
  }
  const issues=rows.filter(wrong).length
  const notices=issues?[issues+' 条连接分组与预期不符，可选择「分流异常」查看']:[]
  if(alerts.enabled){
    if(data.daily>1048576*alerts.daily_limit_mb)notices.push('今日代理流量超过阈值')
    if(data.minute>1048576*alerts.upload_limit_mb)notices.push('近一分钟上传超过阈值')
  }
  $('#alerts').textContent=notices.join(' · ')
  const mode=$('#route').value,q=$('input').value.toLowerCase()
  const selected=rows.filter(r=>(mode==='全部'||mode===r[0]||(mode==='分流异常'&&wrong(r)))&&(r[1]+' '+r[2]).toLowerCase().includes(q))
  const table=$('#table');table.replaceChildren()
  function line(el,values){
    el.className='row'
    values.forEach((v,i)=>add(el,'span',v,['','up','down'][i]))
  }
  line(add(table,'small',''),[by===1?'应用 / 域名':'域名 / 应用','↑ 上传','↓ 下载','总计','线路'])
  for(const g of group(selected,by)){
    const det=add(table,'details',''),routes=new Set(g.rows.map(r=>r[0]))
    det.open=expanded.has(g.name)
    det.ontoggle=()=>{if(det.isConnected)det.open?expanded.add(g.name):expanded.delete(g.name)}
    line(add(det,'summary',''),[(det.open?'▾ ':'▸ ')+g.name,size(g.u),size(g.d),size(g.u+g.d),routes.size>1?'混合':[...routes][0]])
    for(const row of g.rows){
      const [route,,,u,v]=row
      line(add(det,'div',''),[row[3-by],size(u),size(v),size(u+v),route+(wrong(row)?' ⚠':'')])
    }
  }
  if(!selected.length)add(table,'p','暂无匹配的流量记录')
  $('footer').textContent='每 '+data.interval+' 秒采集 · 保留 '+data.days+' 天 · 仅统计 Clash 可见流量。未归因包含采样间隔内结束的连接，无法判断其线路。'
  $('#step').textContent='每 '+(data.step<3600?data.step/60+' 分钟':data.step/3600+' 小时')+' 汇总'
  chart()
}
let timer,seq=0
async function refresh(){
  const id=++seq
  clearTimeout(timer)
  try{
    const next=await (await fetch('/api?'+$('#period').value)).json()
    if(id!==seq)return
    data=next
    $('#state').textContent=data.error||'●  已采样 · '+clock(data.time)
    render()
  }catch{$('#state').textContent='数据暂不可用'}
  if(id===seq)timer=setTimeout(refresh,(data?.interval||10)*1000)
}
$('input').oninput=render
$('#period').onchange=refresh
$('#route').onchange=render
document.querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{
  $('button[aria-pressed=true]').setAttribute('aria-pressed','false')
  b.setAttribute('aria-pressed','true');by=i+1;expanded.clear();render()
})
window.onresize=()=>data&&chart()
refresh()
