// Offline contract test for the software rasterizer. Runs with plain Node, no browser.
const fs=require('node:fs')
const vm=require('node:vm')
const zlib=require('node:zlib')
const path=require('node:path')
const input=fs.readFileSync(process.argv[2],'utf8')
const data=JSON.parse(input.match(/<script type="application\/json" id="build">([\s\S]*?)<\/script>/)[1])
const script=input.match(/<script>\s*([\s\S]*?)<\/script>/)[1]
const png=(w,h,pixels)=>{
 const u32=x=>{let b=Buffer.alloc(4);b.writeUInt32BE(x>>>0);return b}
 function chunk(t,b) {
  const payload=Buffer.concat([Buffer.from(t),b])
  let crc=0xffffffff
  for(const c of payload) {
    crc^=c
    for(let k=0;k<8;k++)crc=(crc>>>1)^((crc&1)?0xedb88320:0)
  }
  return Buffer.concat([u32(b.length),payload,u32(~crc)])
 }
 const rows=[]
 for(let i=0;i<h;i++)rows.push(Buffer.from([0]),Buffer.from(pixels.buffer,i*w*4,w*4))
 return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',Buffer.concat([u32(w),u32(h),Buffer.from([8,6,0,0,0])])),chunk('IDAT',zlib.deflateSync(Buffer.concat(rows))),chunk('IEND',Buffer.alloc(0))])
}
const destination=process.argv[3]
fs.mkdirSync(destination,{recursive:true})
let buffer, frames=0
const ctx=new Proxy({
 createImageData:(width,height)=>({width,height,data:new Uint8ClampedArray(width*height*4)}),
 putImageData:a=>{buffer=a;frames++}
},{get:(o,k)=>o[k]||(()=>{})})
const canvas={getContext:()=>ctx,addEventListener:()=>{},getBoundingClientRect:()=>({width:680,height:450})}
const label={textContent:JSON.stringify(data)}
const nodes={model:canvas,build:label}
const document={getElementById:id=>nodes[id]??=( {dataset:{}} ),querySelector:()=>label,querySelectorAll:()=>[],addEventListener:()=>{}}
const sandbox=vm.createContext({atob,document,console,ResizeObserver:class {observe(){}},requestAnimationFrame:f=>f()})
vm.runInContext(script,sandbox)
function capture(key){
 const {width,height,data:pixels}=buffer
 let painted=0
 for(let k=0;k<pixels.length;k+=4)painted+=pixels[k]!==244
 if(painted/(width*height)<.01)throw Error('empty projection '+key)
 fs.writeFileSync(path.join(destination,key+'.png'),png(width,height,pixels))
}
capture('overview')
for(let i=1;i<=data.steps.length;i++){
 vm.runInContext('choose('+i+')',sandbox)
 if(!nodes.instructions.innerHTML.includes(data.steps[i-1].title))throw Error('missing step')
 if(i===5){
   capture('gears')
   if(data.report.insertion){
     const target=nodes.movingPart,slider=nodes.seat
     slider.setAttribute=()=>{};target.value='2';target.onchange()
     capture('open')
     const from=Buffer.from(buffer.data)
     slider.value=100;slider.setAttribute=()=>{};slider.oninput()
     if(from.equals(Buffer.from(buffer.data))||nodes.distance.textContent!=='Seated')throw Error('no insertion motion')
     capture('seated')
   }
 }
}
for(const page of ['parts','wiring','verification']){
 vm.runInContext('page="'+page+'";render()',sandbox)
 if(!nodes.bottom.innerHTML||!nodes.instructions.innerHTML)throw Error('empty tab '+page)
}
if(data.routes?.length){
 vm.runInContext("page='parts';isolated='3711';refreshParts()",sandbox)
 capture('links')
}
console.log('Software canvas:',frames,'frames,',data.steps.length,'steps, all detail sections')
