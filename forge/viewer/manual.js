'use strict'
const data=JSON.parse(document.querySelector('#build').textContent)
const $=id=>document.getElementById(id)
const {meta,report,parts,steps,inventory,verdict,stress}=data
const stats=report.stats, program=report.schedule
const pick=id=>inventory.find(item=>item.id===id)
const fmt=n=>Number(n.toFixed(2)).toString()
const stageCount=steps.length
const rope=meta.variant==='rope-retest'
const routes=data.routes||[]
const plan=report.insertion?.placements||[]
const routeLabel=r=>r.links+' links · '+r.name+' · '+Math.abs(r.slack_mm).toFixed(2)+' mm '+(r.slack_mm<0?'short of pitch path':'nominal slack')
const stepMoves=()=>plan.filter(m=>m.step===step)
const allNames=new Map(parts.map(p=>[p.name,p]))
let moving=null
const prints=inventory.reduce((s,p)=>s+(p.id.startsWith('p3d_')?p.used:0),0)
const printInfo=prints?prints+' × wheel.stl':'None'
if(meta.dry_only)$('status').textContent='Fit review required · dry run only'
const titles=['Completed robot',...steps.map(s=>s.title)]
const total=inventory.reduce((n,item)=>n+item.used,0)
const mark=n=>String(n).padStart(2,'0')
const stepLabel=i=>i===0?'Overview':mark(i)+'  '+titles[i]
const joinList=names=>names.map(n=>'<code>'+n+'</code>').join(', ')
const row=(a,b)=>'<div class="row"><span>'+a+'</span><span>'+b+'</span></div>'
const button=(id,label,extra='')=>'<button class="'+extra+'" id="'+id+'">'+label+'</button>'
const head=(k,h)=>'<p class="sub">'+k+'</p><h2>'+h+'</h2>'
const cell=n=>'<td>'+n+'</td>'
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const table=(labels,body)=>'<div class="scroll"><table><thead><tr>'+labels.map(h=>'<th>'+h+'</th>').join('')+
  '</tr></thead><tbody>'+body+'</tbody></table></div>'
const info=(v,n)=>'<div><small>'+v+'</small><b>'+n+'</b></div>'
const detail=p=>'<code>'+p.name+' · '+p.id+'</code><span>X, Y, Z &nbsp; '+p.xyz.map(fmt).join(', ')+' mm &nbsp; · &nbsp; '+p.yaw+'° yaw</span>'
const showPart=name=>'<button data-instance="'+name+'"><code>'+name+'</code></button>'
let step=0,page='assembly',isolated=null,selected=null
const model=assemblyCanvas($('model'),data.hardware,parts,part=>{
  if(moving)return
  selected=part?.name||null
  refreshParts()
},routes)

function refreshParts() {
  const current = page==='assembly' && step ? steps[step-1] : null
  const shown = current ? new Set(steps.slice(0,step).flatMap(s=>s.parts)) : null
  if(moving&&shown){
    const batch=stepMoves(),i=batch.findIndex(m=>m.part===moving.part)
    batch.slice(i+1).forEach(m=>shown.delete(m.part))
  }
  const marked = moving?[moving.part]:selected?[selected]:current?current.parts:page==='wiring'?['receiver','battery',...program.motors.map(m=>m.motor)]:[]
  const activeRoutes=routes.filter(r=>r.gears.every(n=>marked.includes(n))||current?.parts.some(n=>r.gears.includes(n))&&r.gears.every(n=>shown.has(n)))
  model.set(shown,[...marked,...activeRoutes.map(r=>r.name)],isolated,moving)
  const route=routes.find(r=>r.name===selected)
  $('detail').innerHTML=moving?'<code>'+moving.part+'</code><span>Approach from '+moving.from+'</span>'
   :route?esc(routeLabel(route))
   :selected?detail(allNames.get(selected))
   :isolated?'<code>'+isolated+'</code> '+pick(isolated).item
   :current?'<span>New parts in teal</span><span>'+shown.size+' of '+parts.length+' placements</span>'
   :'<span>Select a part to inspect its position</span><span>+X forward · +Y left</span>'
  document.querySelectorAll('[data-row]').forEach(r=>r.classList.toggle('current',r.dataset.row===isolated))
}

function pathPanel(){
  const panel=$('insertion')
  const batch=stepMoves()
  panel.hidden=page!=='assembly'||!step||!batch.length
  if(panel.hidden)return
  const select=$('movingPart')
  select.innerHTML='<option value="">Show complete step</option>'+batch.map((m,i)=>
    '<option value="'+i+'">'+(i+1)+' · '+m.part+' from '+m.from+'</option>').join('')
  const slider=$('seat')
  $('fit').hidden=true
  select.onchange=()=>{
    selected=null
    const m=batch[select.value]
    moving=m?{...m,amount:1}:null
    $('fit').hidden=!moving
    slider.value=0
    refreshParts()
    if(moving)slider.oninput()
  }
  slider.oninput=()=>{
    if(!moving)return
    const amount=1-Number(slider.value)/100
    const mm=Math.hypot(...moving.offset_mm)*amount
    model.slide(amount)
    const label=mm>0?mm.toFixed(1)+' mm to seat':'Seated'
    $('distance').textContent=label
    slider.setAttribute('aria-valuetext',label)
  }
}

function choose(n){
  step=n
  page='assembly'
  selected=null
  isolated=null
  render()
}

function partTable() {
  return table(['ID','Part','Pick','Stock','Left'],inventory.map(item=>
    '<tr data-row="'+item.id+'"><td><button data-solo="'+item.id+'"><code>'+item.id+'</code></button></td>'+
    '<td class="left">'+esc(item.item)+'</td>'+cell(item.used)+cell(item.available)+cell(item.left)+'</tr>').join(''))
}

function placements(s,print=false) {
  const rows=s.parts.map(n=>{
    const p=parts.find(q=>q.name===n)
    const move=plan.find(m=>m.part===n)
    return '<tr>'+cell(print?n:showPart(n))+cell(p.id)+(move?cell(move.from):'')+p.xyz.map(x=>cell(fmt(x))).join('')+
      cell(p.yaw+'°')+cell(p.spin+'°')+'</tr>'
  }).join('')
  return table(['Instance','ID',...(plan.length?['From']:[]),'X','Y','Z','Yaw','Spin'],rows)
}

function driveTable() {
  return table(['From GO','Channel','A · red','B · blue'],program.ir.map(c=>'<tr>'+
     cell(c.t.toFixed(2)+' s')+cell(c.ch)+cell(c.A)+cell(c.B)+'</tr>').join(''))
}

function timeline(){
  const rows=program.ir
  const end=rows[rows.length-1].t+.3, sx=t=>34+t/end*600
  let path='',text=''
  rows.forEach((c,i)=>{
    const level=c.A==='brake'?0:Number(c.A), endT=rows[i+1]?.t||end
    const y=81-level*8
    path+=(i?'L':'M')+sx(c.t)+' '+y+' H'+sx(endT)
    text+='<text x="'+sx(c.t)+'" y="158" text-anchor="middle">'+c.t.toFixed(2)+' s</text>'
    text+='<text x="'+(sx(c.t)+4)+'" y="'+(y-10)+'">'+(c.A==='brake'?'Brake':level?'Level '+level:'Float')+'</text>'
  })
  return '<svg class="timeline" viewBox="0 0 660 172" role="img" aria-label="Signed output A program">'+
    '<g stroke="#d7dee0"><path d="M34 25H634M34 81H634M34 137H634"/></g>'+
    '<path d="'+path+'" fill="none" stroke="#13667a" stroke-width="3"/>'+
    '<g font-size="14" fill="#303d40">'+text+'</g></svg>'
}

function render() {
  moving=null
  pathPanel()
  document.querySelectorAll('[data-page]').forEach(b=>b.setAttribute('aria-pressed',page===b.dataset.page))
  document.querySelectorAll('[data-step]').forEach(b=>b.setAttribute('aria-current',page==='assembly'&&step===+b.dataset.step))
  $('selectStep').value=step
  if(data.trajectories) $('motionTab').hidden=false
  const previous=$('experiment')
  if(previous && previous.remove)previous.remove()
  if(page==='motion')return trajectoryView()
  if($('model').parentElement)$('model').parentElement.hidden=false
  $('detail').hidden=false
  let a='',b=''
  if(page==='parts'){
    a=head('Pick list',total+' pieces')
    a+='<p>Choose a part number below to isolate that part in the model.</p>'
    a+=row('Distinct items',inventory.length)+row('Stock shortfall',inventory.filter(i=>i.left<0).length)+row('Robot prints',printInfo)
    if(prints)a+='<p class="notice">The wheel count is print allowance. See print/PRINT.md for its support and bore settings.</p>'
    a+='<h3>Off the parts list</h3><p>Check the AAA cells, IR bridge, emitter, host, camera and course separately.</p>'
    if(routes.length)a+='<p>Chain paths are schematic. Select part 3711 to inspect them.</p>'
    a+='<div class="actions">'+button('clear','Show all')+button('start','Begin build','primary')+'</div>'
    b=partTable()
  }else if(page==='wiring'){
    a=head('Receiver · channel 1','Motor wiring')
    a+=data.wires.map(line=>'<p>'+esc(line)+'</p>').join('')
    a+='<p class="sub">Keep the receiver window clear. Verify both directions with the wheels supported before a trial.</p>'
    if(rope)a+='<p class="notice">Use battL in the diagram. Leave battR disconnected. No powered test.</p>'
    if(prints)a+='<p class="notice">Use the nearer box named ballast for receiver power.</p>'
    a+='<h3>Dry run</h3><code>python3 control.py --dry-run</code>'
    b='<h3>Output A from the start signal</h3>'+timeline()+driveTable()
  }else if(page==='verification'){
    a=head('Simulation only','Acceptance checks')
    a+=row('Inventory and fit',report.ok?'Pass':'Review')
    a+=row('Critical findings',verdict.review_critical.length)
    a+=row('Plain run',verdict.plain.time_s.toFixed(2)+' s')
    verdict.nudges.forEach(c=>{a+=row(c.nudge==='offset_1mm'?'1 mm lateral offset':'50 ms late commands',c.time_s.toFixed(2)+' s')})
    if(plan.length)a+=row('Straight insertions',plan.length+' screened')
    if(meta.landing){
      a+='<h3>Five-second stop</h3>'
      a+=row('Selection settings',meta.landing.screen_passes+' / 4')
      if(meta.landing.checks)a+=row('Separate checks',meta.landing.check_passes+' / '+meta.landing.checks)
      a+='<p>'+esc(meta.landing.note)+'</p>'
    }
    if(stress)a+='<h3>Independent stress screen</h3>'
    if(stress)a+='<p>'+stress.passes+' of '+stress.count+' C++ simulations passed. These are synthetic conditions.</p>'
    a+='<p class="notice">No physical trial of this package. Follow TEST.md before operating.</p>'
    b='<h3>Course</h3><p>'+esc(data.course)+'</p><h3>Robot identity</h3><code>'+meta.design_sha256+'</code>'
    if(rope)b+='<h3>Recorded redesign</h3><p>The authors recorded three successful trials of this exact design. This copy has no bench trials. The brake at 16 s comes well after the simulated crossing.</p>'
    if(routes.length)b+='<h3>Chain routing</h3>'+routes.map(r=>'<p>'+esc(routeLabel(r))+'</p>').join('')+
      '<p>The routes follow the pitch line. Check the fit by hand. Do not force a chain closed.</p>'
    if(plan.length)b+='<h3>Insertion screen</h3><p>'+esc(report.insertion.scope)+'</p>'
    if(report.warnings.length)b+='<h3>Fit warnings</h3>'+report.warnings.map(w=>'<p>'+esc(w)+'</p>').join('')
  }else if(step===0){
    a=head(program.bench.replace('_',' ')+' · level '+program.level,'Build overview')
    a+='<p>'+(total-prints)+' stock pieces'+(prints?' and '+prints+' printed wheels':'')+' in '+stageCount+' steps. Keep the battery off while fitting the drive and receiver.</p>'
    a+=row('Drive',stats.n_motors+(stats.n_motors===1?' motor · ':' motors · ')+(prints?'15:1':stats.drive))+row('Mass',stats.mass_g.toFixed(2)+' g')+
       row('Clearance',fmt(stats.ground_clearance_mm)+' mm')+row('Robot prints',printInfo)
    if(meta.landing)a+='<p class="notice">'+esc(meta.landing.note)+'</p>'
    if(rope)a+='<p class="notice">Historical retest. Two loops of 33 links. Inspect the shaft and battery warnings before assembly.</p>'
    a+='<h3>Before you start</h3><p>Lay out the parts on a flat surface. Identify the socket side of each motor.</p>'
    a+='<div class="actions">'+button('list','Pick list')+button('start','Begin build','primary')+'</div>'
    b='<div class="summary">'+info('Length',fmt(stats.length_mm)+' mm')+info('Width',fmt(stats.width_mm)+' mm')+
      info('Height',fmt(stats.height_mm)+' mm')+info('Simulated crossing',verdict.plain.time_s.toFixed(2)+' s')+'</div>'
  }else{
    const s=steps[step-1]
    a=head('Step '+step+' of '+stageCount,s.title)
    a+='<p>'+s.action+'</p><h3>Check</h3><p>'+s.check+'</p>'
    const picks=new Map()
    for(const n of s.parts){
      const part=parts.find(p=>p.name===n)
      picks.set(part.id,(picks.get(part.id)||0)+1)
    }
    if(rope&&step===9)picks.set('3711',66)
    a+=[...picks.entries()].map(([id,n])=>row('<code>'+id+'</code>',n+' ×')).join('')
    a+='<div class="actions">'+button('prev','Back')+button('next',step===stageCount?'Check wiring':'Next step','primary')+'</div>'
    b='<h3>Placement in millimetres</h3>'+placements(s)
    if(s.joins.length)b+='<h3>Connections</h3>'+s.joins.map(j=>row(joinList([j.child,j.parent]),j.studs?j.studs+' studs':j.kind)).join('')
  }
  $('instructions').innerHTML=a
  $('bottom').innerHTML=b
  refreshParts()
}

$('rail').innerHTML=titles.map((n,i)=>'<button data-step="'+i+'"><span class="index">'+(i?mark(i):'—')+'</span>'+n+'</button>').join('')
$('selectStep').innerHTML=titles.map((n,i)=>'<option value="'+i+'">'+stepLabel(i)+'</option>').join('')
$('selectStep').onchange=e=>choose(+e.target.value)
$('robot').textContent=meta.title
$('scope').textContent=meta.task.replace('_L',' · Level ')+'   /   Assembly manual'
$('hash').textContent='Design '+meta.design_sha256.slice(0,12)
$('plus').onclick=()=>model.zoom(1.25)
$('minus').onclick=()=>model.zoom(.8)
$('print').onclick=()=>window.print()
document.title=meta.title+' · RoboBuilder'
function pose(name){
  model.preset(name)
  document.querySelectorAll('[data-pose]').forEach(p=>p.setAttribute('aria-pressed',p.dataset.pose===name))
}
document.addEventListener('click',e=>{
  const b=e.target.closest('button')
  if(!b)return
  const d=b.dataset
  if(d.pose)return pose(d.pose)
  if(d.step!==undefined)return choose(+d.step)
  if(d.solo){isolated=isolated===d.solo?null:d.solo;selected=null;return refreshParts()}
  if(d.instance){if(moving){moving=null;pathPanel()}selected=d.instance;return refreshParts()}
  if(b.id==='prev')return choose(step-1)
  if(b.id==='next'&&step<stageCount)return choose(step+1)
  if(b.id==='start')return choose(1)
  if(d.page||['list','next','clear'].includes(b.id)){
    page=d.page||(b.id==='next'?'wiring':'parts')
    isolated=null
    selected=null
    render()
  }
})
$('printable').innerHTML='<h1>RoboBuilder · '+meta.title+'</h1><p>'+meta.state+'. Keep power off during assembly.</p>'+
 '<p>Dimensions in millimetres. +X forward, +Y left, +Z up.</p>'+partTable()+
 steps.map(s=>'<section><h2>'+s.number+'. '+s.title+'</h2><p>'+s.action+'</p>'+placements(s,true)+'<p>'+s.check+'</p></section>').join('')+
 '<section><h2>Wiring</h2>'+data.wires.map(w=>'<p>'+esc(w)+'</p>').join('')+driveTable()+
 '<p>Read TEST.md before any operation. Check the design hash against manifest.json.</p><code>'+meta.design_sha256+'</code></section>'
pose('iso')
render()
