/* Software rasterization keeps this file usable offline without a GPU.
   Coordinates are millimetres. No network, texture downloads or WebGL extensions. */
function assemblyCanvas(canvas, hardware, parts, onPick, routes=[]) {
  const unpack = (s, Type) => {
    const raw = atob(s), bytes = new Uint8Array(raw.length)
    for (let i=0; i<raw.length; i++) bytes[i] = raw.charCodeAt(i)
    return new Type(bytes.buffer)
  }
  const meshes = {}
  for (const [id,m] of Object.entries(hardware)) {
    meshes[id] = {v:unpack(m.vertices,Int16Array), i:unpack(m.triangles,Uint16Array),
                  c:unpack(m.colors,Uint8Array)}
  }
  const links = routes.map(r=>({
    name:r.name, id:'3711', kind:'route', model:'chain/'+r.name, xyz:r.xyz,
    R:[1,0,0,0,1,0,0,0,1], gears:r.gears, count:r.links, slack:r.slack_mm
  }))
  const instances=parts.concat(links)
  const objects = instances.map((part,index) => {
    const {R,xyz,id} = part, {v,i,c} = meshes[part.model||id]
    const p = new Float32Array(v.length)
    for (let k=0;k<v.length;k+=3) {
      for (let j=0;j<3;j++) {
        const n=3*j
        p[k+j] = xyz[j]+(R[n]*v[k]+R[n+1]*v[k+1]+R[n+2]*v[k+2])/100
      }
    }
    return {index,part,p,i,c,projected:new Float32Array(v.length)}
  })
  const ctx = canvas.getContext('2d',{alpha:false})
  let yaw=.56, pitch=.43, zoom=1, solo=null, visible=null, focus=new Set(), hit
  let pending=false, dragging=null, cached=null, insertion=null
  const clamp=(n,a,b)=>Math.max(a,Math.min(b,n))
  function draw() {
    pending=false
    const bounds = canvas.getBoundingClientRect()
    if (!bounds.width || !bounds.height) return
    const scale = dragging ? .80 : Math.min(2,1450/bounds.width,1100/bounds.height)
    const w=Math.max(1,Math.round(bounds.width*scale)), h=Math.max(1,Math.round(bounds.height*scale))
    if (!cached || cached.width!==w || cached.height!==h) {
      canvas.width=w
      canvas.height=h
      cached=ctx.createImageData(w,h)
    }
    const pixels = new Uint32Array(cached.data.buffer)
    pixels.fill(0xfff8f6f4)
    const z = new Float32Array(w*h)
    z.fill(-Infinity)
    hit = new Uint16Array(w*h)
    const cs=Math.cos(yaw), sn=Math.sin(yaw), ct=Math.cos(pitch), st=Math.sin(pitch)
    let left=Infinity, right=-Infinity, bottom=Infinity, top=-Infinity
    const view = objects.filter(({part}) => {
      const present=part.kind==='route'?(!visible||part.gears.every(g=>visible.has(g))):(!visible||visible.has(part.name))
      return present&&(!solo||part.id===solo)
    })
    if (!view.length) return
    for (const {p,projected:v,part} of view) {
      const active=insertion&&part.name===insertion.part
      const [dx,dy,dz]=active?insertion.offset_mm:[0,0,0]
      const f=active?insertion.amount:0
      const du=cs*dx+sn*dy, dv=-st*(-sn*dx+cs*dy)-ct*dz, dw=-ct*(-sn*dx+cs*dy)+st*dz
      for (let k=0;k<p.length;k+=3) {
        const x=p[k], y=p[k+1], a=p[k+2], u=cs*x+sn*y, b=-sn*x+cs*y
        const height = -st*b-ct*a
        v[k]=u+f*du
        v[k+1]=height+f*dv
        v[k+2]= -ct*b+st*a+f*dw
        // Keep the framing constant across the whole insertion.
        left=Math.min(left,u,u+du)
        right=Math.max(right,u,u+du)
        bottom=Math.min(bottom,height,height+dv)
        top=Math.max(top,height,height+dv)
      }
    }
    const s = zoom*Math.min(.86*w/Math.max(right-left,1),.79*h/Math.max(top-bottom,1))
    const tx=w*.5-s*(right+left)/2, ty=h*.5-s*(top+bottom)/2
    for (const o of view) {
      const {projected:v,i:indices,c,part} = o
      const selected=focus.has(part.name)||solo
      const rubber=part.kind==='wheel'
      for(let n=0;n<indices.length;n+=3) {
        const a=indices[n]*3,b=indices[n+1]*3,d=indices[n+2]*3
        const ax=v[a],ay=v[a+1],az=v[a+2]
        const ux=v[b]-ax,uy=v[b+1]-ay,uz=v[b+2]-az
        const vx=v[d]-ax,vy=v[d+1]-ay,vz=v[d+2]-az
        const nx=uy*vz-uz*vy,ny=uz*vx-ux*vz,nz=ux*vy-uy*vx
        if (Math.abs(nz)<1e-7) continue
        const X=ax*s+tx,Y=ay*s+ty
        const x0=Math.max(0,Math.ceil(X+s*Math.min(0,ux,vx)))
        const x1=Math.min(w-1,Math.floor(X+s*Math.max(0,ux,vx)))
        const y0=Math.max(0,Math.ceil(Y+s*Math.min(0,uy,vy)))
        const y1=Math.min(h-1,Math.floor(Y+s*Math.max(0,uy,vy)))
        if(x0>x1||y0>y1)continue
        const sign=nz<0?-1:1
        const normal=sign/Math.sqrt(nx*nx+ny*ny+nz*nz)
        const light=clamp((-.39*nx-.65*ny+.65*nz)*normal,0,1)
        const bounce=clamp((.7*nx+.35*ny+.55*nz)*normal,0,1)
        const gain=.51+.55*light+.18*bounce
        const darkness=(c[a]+c[a+1]+c[a+2])/3
        let r,g,bv
        if (selected) {
          r=23; g=154; bv=172
        } else if (rubber && darkness<83) {
          r=38;g=46;bv=51
        } else if (part.kind==='gear') {
          r=44;g=108;bv=120
        } else {
          const l=clamp(darkness*.95+49,63,224)
          r=l*.94;g=l*.97;bv=l
        }
        const shine=18*Math.pow(light,8)
        const color=0xff000000 | (clamp(bv*gain+shine,0,255)<<16)
              | (clamp(g*gain+shine,0,255)<<8) | clamp(r*gain+shine,0,255)
        const inv=1/(s*nz)
        for (let y=y0;y<=y1;y++) {
          let p=y*w+x0
          for(let x=x0;x<=x1;x++,p++) {
            const beta=((x-X)*vy-(y-Y)*vx)*inv
            if(beta<0||beta>1)continue
            const gamma=(ux*(y-Y)-uy*(x-X))*inv
            if(gamma<0||gamma+beta>1)continue
            const depth=az+beta*uz+gamma*vz
            if(depth<=z[p])continue
            z[p]=depth
            pixels[p]=color
            hit[p]=o.index+1
          }
        }
      }
    }
    ctx.putImageData(cached,0,0)
    // Orientation key is drawn using the same rotation as the parts.
    ctx.save()
    ctx.scale(scale,scale)
    ctx.translate(48,bounds.height-44)
    ctx.font='12px system-ui'
    ctx.lineWidth=1.5
    ctx.textAlign='center'
    ctx.textBaseline='middle'
    function axis(x,y,label,color){
      ctx.beginPath()
      ctx.moveTo(0,0)
      ctx.lineTo(x*21,y*21)
      ctx.strokeStyle=color
      ctx.stroke()
      ctx.fillStyle=color
      ctx.fillText(label,x*31,y*31)
    }
    axis(cs,sn*st,'X','#1b6c80')
    axis(sn,-cs*st,'Y','#474f54')
    axis(0,-ct,'Z','#474f54')
    ctx.restore()
  }
  function scheduleDraw() {
    if(!pending) { pending=true; requestAnimationFrame(draw) }
  }
  function preset(view) {
    ;[yaw,pitch] = ({iso:[.56,.43],side:[0,0],top:[0,Math.PI/2],front:[Math.PI/2,0]})[view]
    zoom=1
    scheduleDraw()
  }
  canvas.addEventListener('pointerdown',e=>{
    canvas.setPointerCapture(e.pointerId)
    dragging={x:e.clientX,y:e.clientY,yaw,pitch,moved:false}
  })
  canvas.addEventListener('pointermove', e=>{
    if(!dragging)return
    const dx=e.clientX-dragging.x,dy=e.clientY-dragging.y
    if(Math.abs(dx)+Math.abs(dy)>3)dragging.moved=true
    if(dragging.moved){
      yaw=dragging.yaw-dx/130
      pitch=clamp(dragging.pitch+dy/130,-1.57,1.57)
      scheduleDraw()
    }
  })
  canvas.addEventListener('pointerup',e=>{
    if(dragging && !dragging.moved && hit){
      const rect=canvas.getBoundingClientRect()
      const x=Math.floor((e.clientX-rect.left)*canvas.width/rect.width)
      const y=Math.floor((e.clientY-rect.top)*canvas.height/rect.height)
      onPick(instances[hit[y*canvas.width+x]-1]||null)
    }
    dragging=null
    scheduleDraw()
  })
  canvas.addEventListener('pointercancel',()=>{dragging=null;scheduleDraw()})
  canvas.addEventListener('keydown',e=>{
    const deltas={ArrowLeft:[.16,0],ArrowRight:[-.16,0],ArrowUp:[0,.16],ArrowDown:[0,-.16]}
    if(!deltas[e.key])return
    e.preventDefault()
    const delta=deltas[e.key]
    yaw+=delta[0]
    pitch=clamp(pitch+delta[1],-1.57,1.57)
    scheduleDraw()
  })
  new ResizeObserver(scheduleDraw).observe(canvas)
  return {
    preset,
    set:(all,marked,pid=null,move=null)=>{
      visible=all;focus=new Set(marked);solo=pid;insertion=move;zoom=1;scheduleDraw()
    },
    slide:f=>{if(insertion){insertion.amount=f;scheduleDraw()}},
    zoom:d=>{zoom=clamp(zoom*d,.55,3);scheduleDraw()},
    refresh:scheduleDraw
  }
}
