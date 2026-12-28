// Manual scrubber driven by the C++ contact solver. No interpolated outcomes.
function trajectoryView(){
  const trace=data.trajectories
  const m=trace.model
  const [course,segments]=trace.course
  const box=document.createElement('div')
  box.id='experiment'
  const labels=trace.scenarios.map((d,i)=>'<option value="'+i+'">'+d.name+'</option>').join('')
  box.innerHTML='<div class="row"><h3>Projected motion</h3><select id="scene" aria-label="Stress setting">'+labels+'</select></div>'+
    '<svg id="sideView" viewBox="0 0 760 338" role="img" aria-label="Projected ramp trajectory"></svg>'+
    '<div class="scrub"><button id="startTrace">Start</button><input aria-label="Simulation time" id="time" type="range" min="0" step="1">'+
    '<button id="endTrace">End</button></div><p id="readout" class="sub"></p>'
  $('model').parentElement.hidden=true
  $('detail').hidden=true
  document.querySelector('.model').prepend(box)
  const sx=x=>200+660*x
  const sy=z=>296-660*z
  const line=(x,y,u,v,color,width)=>'<line x1="'+x+'" y1="'+y+'" x2="'+u+'" y2="'+v+'" stroke="'+color+'" stroke-width="'+width+'"/>'
  function tyre(ax,ay,angle){
    const r=m.radius*660
    return '<g transform="translate('+ax+' '+ay+') rotate('+angle*180/Math.PI+')">'+
      '<circle r="'+r+'" fill="#26343a"/><circle r="'+r*.67+'" fill="#bdcdd1"/>'+
      line(-r*.5,0,r*.5,0,'#26343a',3)+line(0,-r*.5,0,r*.5,'#26343a',3)+'</g>'
  }
  function update(){
    const scene=trace.scenarios[+$('scene').value]
    const [t,x,z,p,rear,front,v,cmd]=scene.samples[+$('time').value]
    const goal=sx(course[1])
    let svg='<rect width="760" height="338" fill="#f4f6f8"/>'
    for(const [a,b,c,d] of segments)svg+=line(sx(a),sy(b),sx(c),sy(d),'#65767c',3)
    svg+=line(goal,sy(course[2])+4,goal,sy(course[2])+44,'#126478',2)
    svg+='<g font-size="15" fill="#374b54"><text x="'+goal+'" y="'+(sy(course[2])+64)+'" text-anchor="middle">Goal</text>'+
       '<text x="200" y="322" text-anchor="middle">Ramp entry</text></g>'
    const axle=(m.height-m.radius)*660
    const left=-m.front_weight*m.base*660
    const right=left+m.base*660
    const depth=(m.height-m.clearance)*660
    svg+='<g transform="translate('+sx(x)+' '+sy(z)+') rotate('+(-p*180/Math.PI)+')">'+
      '<rect x="'+left+'" y="'+(-depth)+'" width="'+(right-left)+'" height="'+(2*depth)+'" rx="2" fill="#237687"/>'+
      tyre(left,axle,rear+p)+tyre(right,axle,front+p)+
      '<circle r="3" fill="#fff"/></g>'
    $('sideView').innerHTML=svg
    $('readout').textContent=t.toFixed(2)+' s  ·  '+(1000*x).toFixed(0)+' mm along X  ·  '+v.toFixed(2)+' m/s  ·  '+
       (p*180/Math.PI).toFixed(1)+'° pitch  ·  '+(cmd===-8?'Brake':'Level '+cmd)
  }
  function refresh(){
    const s=trace.scenarios[+$('scene').value]
    const outcome=({pass:'Stopped on the deck',tip:'Tipped',stall:'Stalled',drop:'Dropped',rollback:'Rolled back',
      overrun:'Ran beyond the deck',timeout:'Time limit',underresolved:'Step too large'})[s.result.reason]
    const last=s.samples.length-1
    $('time').max=last
    $('time').value=s.samples.findIndex(frame=>frame[0]>=1.1)
    if(s.samples.length<30)$('time').value=last
    const field=s.conditions
    $('instructions').innerHTML=head('C++ stress test',outcome)+
      row('Tyre grip factor',numFixed(field.grip))+row('Motor scale',numFixed(field.power))+
      row('Command delay',Math.round(field.delay*1000)+' ms')+
      row('Reached goal',s.result.reach_s<0?'No':s.result.reach_s.toFixed(3)+' s')+
      '<h3>How to read this</h3><p>Move the time slider to inspect the run. The white dot is the model’s centre of mass. The wheel positions and pitch come from the solver.</p>'
    $('bottom').innerHTML='<p>The side view shows a simplified rigid chassis. The simulated wheel phase is integrated from sampled speeds. The C++ model requires a contained stop. It cannot certify real grip, joint strength, or stopping distance.</p>'
    update()
  }
  const numFixed=n=>n.toFixed(2)
  $('time').oninput=update
  $('scene').onchange=refresh
  $('startTrace').onclick=()=>{$('time').value=0;update()}
  $('endTrace').onclick=()=>{$('time').value=$('time').max;update()}
  refresh()
}
