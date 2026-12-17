// WHFPC 2026 / ICPC Tools 2.7.1470. The ICPC Software License is embedded in #license.
// This offline renderer uses the official Java graphics, resolver pause sequence and Animator samples.
'use strict';
const $=id=>document.getElementById(id),stage=$('stage'),g=stage.getContext('2d',{alpha:false})
const D=JSON.parse($('data').textContent),L=D.layout,H=L.rh
$('data').remove()
const img=src=>{let im=new Image();im.src=src;return im}
const logo=$('cover'),header=img(D.header),pages=D.sheets.map(img),listHead=img(D.listHead),listArt=D.listArt.map(img)
const masters=D.emblems.map(img),starIds=new Set(D.starred)
D.emblems=null
let ready=false,scene='logo',tm=0,prevTime=0,cam,focus=0,problem=-1,style='NORMAL',blink=false,dirty=true,movingLast=false
let rows=[],stats,pos=0,idx=-1,card=0,flow=0,flyIdx=0
const clamp=(n,a,b)=>Math.min(b,Math.max(a,n)),total=D.manual.length
const Q=D.queue,judgeBg=img(Q.background),judgeArt=img(Q.tiles)
// Keep cue times in the original Judge Queue timeline.
const queueSpeed=2
const names=new Map(D.init.map(r=>[r[0],r[3]]))
Q.background=Q.tiles=null
// The Java coordinates stay in 1920x1080 space. At higher pixel densities
// the projector gets native emblem pixels, up to a 3840x2160 backing store.
let density=0
const sizes=new Map()
function sizeStage(){
 const factor=clamp(Math.ceil(Math.min(innerWidth/1920,innerHeight/1080)*(devicePixelRatio||1)*4)/4,1,2)
 if(factor===density)return
 density=factor
 stage.width=1920*density;stage.height=1080*density
 g.setTransform(density,0,0,density,0,0)
 sizes.clear();dirty=true
}
function emblem(id,d){
 const index=D.badgeFor[id],key=index*1000+d
 if(sizes.has(key))return sizes.get(key)
 const src=masters[index],tile=document.createElement('canvas')
 tile.width=Math.round(d*density)
 tile.height=Math.round(tile.width*src.naturalHeight/src.naturalWidth)
 const c=tile.getContext('2d',{willReadFrequently:true})
 c.imageSmoothingEnabled=true;c.imageSmoothingQuality='high'
 c.drawImage(src,0,0,tile.width,tile.height)
 sizes.set(key,tile)
 return tile
}
function drawEmblem(id,d,x,cy,scale=1){
 const tile=emblem(id,d),w=d*scale,h=tile.height/density*scale
 g.drawImage(tile,x,cy-h/2,w,h)
}
function warmEmblems(){
 for(const [id] of D.init)emblem(id,78)
 for(const id of D.early)emblem(id,69)
 for(const key of Object.keys(D.cards))emblem(+key,starIds.has(+key)?188:266)
}
const cards=new Map()
const listTeamIds=new Set(D.early)
let highlightSince=0
const prizePlaces=Object.keys(D.indexByPlace).map(Number).sort((a,b)=>b-a)
function cacheArt(place){
 const keep=new Set()
 const at=prizePlaces.indexOf(place)
 if(at<0)return
 for(const n of prizePlaces.slice(Math.max(0,at-1),at+3)){
   const id=D.manual[D.indexByPlace[n]][4];keep.add(id)
   if(!cards.has(id)){
     const pic=img(D.cards[id])
     cards.set(id,pic)
     pic.decode().then(()=>{if(id===card)dirty=true}).catch(()=>{})
   }
 }
 for(const id of cards.keys())if(!keep.has(id))cards.delete(id)
}
// The Java Animator generated a trajectory for every integer row and scroll distance.
// Retargeted moves retain their current velocity using the same acceleration/coast/brake rules.
class Track{
 constructor(x,kind){this.kind=kind;this.max=kind==='row'?7:6;this.reset(x)}
 reset(x){this.from=this.to=x;this.start=tm;this.ms=0;this.samples=null;this.a=4;this.ramp=0;this.coast=0}
 value(){
   const t=tm-this.start;
   if(t>=this.ms)return this.to;
   if(this.samples){
     let f=Math.max(0,t*120/this.ms),i=Math.min(119,Math.floor(f));
     let a=this.samples[i+1],b=this.samples[i+2];
     return this.from+Math.sign(this.to-this.from)*(a+(b-a)*(f-i))/10000
   }
   const s=t/1000;
   if(s<this.ramp)return this.from+this.a*s*s/2;
   if(s<this.ramp+this.coast)return this.from+this.a*this.ramp*this.ramp/2+(s-this.ramp)*this.max*Math.sign(this.to-this.from);
   return this.to-this.a*(2*this.ramp+this.coast-s)**2/2
 }
 velocity(){
   if(!this.busy())return 0;
   const s=(tm-this.start)/1000;
   if(s<this.ramp)return this.a*s;
   if(s<this.ramp+this.coast)return this.max*Math.sign(this.to-this.from);
   return this.a*(2*this.ramp+this.coast-s)
 }
 busy(){return tm<this.start+this.ms}
 target(x){
   if(this.to===x)return;
   const v=this.velocity(),start=this.value();this.reset(start);this.to=x;this.a=x<start?-4:4;
   if(v){
     const dt=Math.abs(v/4),stop=start+v*dt-Math.sign(v)*2*dt*dt;
     if(stop<Math.min(start,x)||stop>Math.max(start,x)){
       this.start+=Math.floor(dt*1000);
       if(Math.sign(x-stop)!==Math.sign(x-start))this.a=-this.a
     }else this.start-=Math.floor(dt*1000);
     this.from-=this.a*dt*dt/2
   }
   const d=Math.abs(x-this.from),max=this.max/4;
   this.ramp=Math.min(Math.sqrt(d/4),max);this.coast=Math.max(0,(d-4*max*max)/this.max);
   this.samples=!v&&Number.isInteger(d)?D.motion[this.kind][d]:null;
   this.ms=this.samples?this.samples[0]:1000*(2*this.ramp+this.coast)
 }
}

function stamp(n,x,y){
 const [p,u,v,w,h]=D.atlas[n];g.drawImage(pages[p],u,v,w,h,x,y,w,h)
}
function paintBoard(){
 g.drawImage(header,0,0)
 const scroll=Math.trunc(cam.value()*H)
 g.save();g.translate(0,L.head);g.beginPath();g.rect(0,0,1920,1080-L.head);g.clip();g.translate(0,-scroll)
 const first=Math.max(0,Math.floor(scroll/H)),last=Math.min(rows.length,first+13)
 g.fillStyle='rgb('+[L.gray,L.gray,L.gray]+')'
 for(let i=first;i<=last;i++)if(i%2===0)g.fillRect(0,Math.trunc(i*H),1920,Math.trunc(H))
 for(let i=rows.length-1;i>=0;i--){
   const r=rows[i],v=r.y.value()*H
   if(v+H<=scroll||v-scroll>=1080-L.head)continue
   const y=Math.trunc(v),s=r.parts,chosen=focus===s[0]
   if(scene==='prelist'&&style==='TEAM_LIST'&&listTeamIds.has(s[0])){
     // Resolver's cyan group selection, with a slow pulse during the presenter hold.
     const pulse=.5+.5*Math.cos(2*Math.PI*(tm-highlightSince)/1450)
     g.fillStyle='rgba(40,192,192,'+(.10+.74*pulse)+')'
     g.fillRect(0,y,1920,Math.trunc(H+.9))
   }else if(chosen){
     g.fillStyle=style.startsWith('FTS')?'rgb(0,100,0)':'rgba('+L.color.slice(0,3)+','+L.color[3]/255+')'
     g.fillRect(0,y,1920,Math.trunc(H+.9))
     if(style.endsWith('HIGHLIGHT')){
       g.fillStyle='#fff';g.fillRect(0,y,1920,2);g.fillRect(0,y+Math.trunc(H)-1,1920,2)
     }
   }
   stamp(L.ranks[r.rank],0,y);drawEmblem(s[0],78,L.rw+5,y+44);stamp(s[3],L.x,y);stamp(s[4],1670,y)
   for(let j=0;j<14;j++){
     const x=L.x+j*L.pitch
     if(chosen&&problem===j&&blink)stamp(L.blink,x-3,y+L.y-3)
     stamp(s[5+j],x,y+L.y)
   }
 }
 const y=Math.trunc(rows.length*H)
 if(y-scroll<1080-L.head){
  for(let j=0;j<14;j++){
    let x=L.x+j*L.pitch;stamp(stats[j*2],x,y+L.stat);stamp(stats[j*2+1],x,y+L.y)
  }
 }
 g.restore()
}
// Reassemble the native row at 1:1. Enlarging the 120 px atlas slices
// separately would filter their transparent gutters into the problem cells.
const judgeRows=new Map()
function judgeRow(index){
 let strip=judgeRows.get(index)
 if(strip){
   judgeRows.delete(index);judgeRows.set(index,strip)
   return strip
 }
 const [tw,th,nx]=Q.tile,art=Q.art[index]
 if(judgeRows.size>=32){
   const oldest=judgeRows.keys().next().value
   strip=judgeRows.get(oldest);judgeRows.delete(oldest)
 }else{
   strip=document.createElement('canvas');strip.width=1920;strip.height=th
 }
 const c=strip.getContext('2d')
 c.clearRect(0,0,strip.width,strip.height)
 c.imageSmoothingEnabled=false
 for(let k=1;k<art.length;k+=2){
   const n=art[k+1],sx=1+(n%nx)*(tw+2),sy=1+Math.floor(n/nx)*(th+2)
   c.drawImage(judgeArt,sx,sy,tw,th,art[k]*tw,0,tw,th)
 }
 judgeRows.set(index,strip)
 return strip
}
// The queue frames are sampled from ICPC Tools JudgePresentation2 itself.
// Only interpolate the matching record's position and opacity. Judgements
// and the selected submission always change on their own frame boundary.
function paintJudge(){
 const u=flow/Q.step,frame=Math.floor(u),f=Q.frames[frame],next=Q.frames[frame+1]||f
 const mix=u-frame
 g.drawImage(judgeBg,0,0)
 g.save();g.translate(0,Q.top);g.beginPath();g.rect(0,0,1920,1080-Q.top);g.clip()
 for(let i=0;i<f.length;i+=3){
   const art=Q.art[f[i]],group=art[0],[id]=Q.entries[group]
   let y=f[i+1],alpha=Math.abs(f[i+2])
   for(let j=0;j<next.length;j+=3)if(Q.art[next[j]][0]===group){
     y+=(next[j+1]-y)*mix
     alpha+=(Math.abs(next[j+2])-alpha)*mix
     break
   }
   y=Math.round(y*density)/density
   g.globalAlpha=alpha/255
   if(f[i+2]<0){
     g.fillStyle='rgba('+L.color.slice(0,3)+','+L.color[3]/255+')'
     g.fillRect(0,y,1920,Math.trunc(Q.rh))
   }
   drawEmblem(id,Math.trunc(Q.rh)-10,Q.border+5,y+Math.trunc(Q.rh)/2)
   stamp(names.get(id),L.x,y)
   g.drawImage(judgeRow(f[i]),0,y)
 }
 g.restore()
}
// Interpolate 10 ms samples from the native TeamListPresentation scroll animator.
const grid=D.grid,listSpeed=4,listDuration=(grid.samples.length-1)*10/listSpeed
function listOffset(t){
 const f=clamp(t,0,listDuration)*listSpeed/10,i=Math.min(grid.samples.length-2,Math.floor(f))
 return (grid.samples[i]+(grid.samples[i+1]-grid.samples[i])*(f-i))/1e6
}
async function prepareList(){
 await Promise.all(listArt.map(async(pic,i)=>{
   await pic.decode()
   if(typeof createImageBitmap==='function'){
     try{listArt[i]=await createImageBitmap(pic)}catch{}
   }
 }))
 // Upload the small strips once behind the opaque title screen.
 for(const im of listArt)g.drawImage(im,0,0)
 g.drawImage(listHead,0,0)
 D.listArt=null
}
function paintList(){
 const {pitch,columns,cell,rows,visible,perSheet}=grid
 const hh=listHead.height,skip=listOffset(flow),width=columns*cell
 const left=(1920-width)/2,top=hh+(1080-hh-visible*pitch)/2
 g.drawImage(listHead,0,0);g.save();g.beginPath();g.rect(0,hh,1920,1080-hh);g.clip()
 const end=Math.min(rows,Math.ceil(skip)+visible)
 for(let i=Math.floor(skip);i<end;i++){
   const row=i-skip,y=top+row*pitch,sy=(i%perSheet)*pitch
   const art=listArt[Math.floor(i/perSheet)]
   const enter=Math.max(0,row-visible+1),fade=clamp(1-Math.max(-row,enter),0,1)
   const count=Math.min(columns,D.early.length-i*columns),scale=1+.18*enter*enter
   g.globalAlpha=fade*fade*(3-2*fade)
   if(enter<=0){
     g.drawImage(art,0,sy,width,pitch,left,y,width,pitch)
   }else{
     // Keep the entrance zoom inside each column, including the centered partial last row.
     for(let j=0;j<count;j++){
       const x=((columns-count)/2+j)*cell
       g.drawImage(art,x,sy,cell,pitch,left+x+(1-scale)*cell/2,y+(1-scale)*pitch/2,cell*scale,pitch*scale)
     }
   }
   for(let j=0;j<count;j++){
     const k=i*columns+j,x=((columns-count)/2+j)*cell
     const bx=left+x+(1-scale)*cell/2+grid.pads[k]*scale
     drawEmblem(D.early[k],69,bx,y+pitch/2,scale)
   }
 }
 g.restore()
}
function draw(){
 if(card&&(!cards.get(card)?.complete||!cards.get(card)?.naturalWidth)){dirty=true;return}
 dirty=false;g.fillStyle='#000';g.fillRect(0,0,1920,1080)
 if(scene==='logo'){logo.hidden=false;return}
 if(!logo.hidden)logo.hidden=true
 if(scene==='fast'){paintJudge();return}
 if(scene==='listReady'||scene==='list'){paintList();return}
 if(card){
   const a=cards.get(card),x=Math.round((1920-a.width)/2),y=Math.round((1080-a.height)/2)
   g.drawImage(a,x,y)
   drawEmblem(card,starIds.has(card)?188:266,x+4,540)
   return
 }
 paintBoard()
}
function rewindBoard(){
 rows=D.init.map(parts=>({parts,rank:parts[1],y:new Track(0,'row')}))
 rows.forEach((r,i)=>r.y.reset(i));pos=0;stats=D.stats;cam=new Track(0,'scroll')
 focus=0;problem=-1;style='NORMAL';card=0;idx=-1;dirty=true
}
function apply(animate){
 const [from,to,j,parts,ranks,summary]=D.changes[pos]
 const r=rows[from]
 if(r.parts[0]!==parts[0])throw Error('Invalid replay at '+pos)
 r.parts=parts;rows.splice(to,0,...rows.splice(from,1))
 for(let i=0;i<rows.length;i++){
   rows[i].rank=ranks[i]
   if(animate)rows[i].y.target(i);else rows[i].y.reset(i)
 }
 stats=summary;pos++;dirty=true
}
function restoreBoard(n){
 rewindBoard();while(pos<n)apply(false)
}
function showLogo(){
 scene='logo';flow=0;card=0;focus=0;idx=-1;problem=-1;pos=0;dirty=true
}
function startAtBottom(){
 scene='start';rewindBoard();flow=0
 cam.reset(rows.length-11);dirty=true
}
function rapid(){
 scene='fast';flow=0;flyIdx=0;cam.reset(rows.length-11);dirty=true
 runTo(0)
}
function runTo(end){
 while(flyIdx<Q.events.length&&Q.events[flyIdx][0]<=end){apply(false);flyIdx++}
 tm+=end-flow;flow=end;dirty=true
 const f=Q.frames[Math.floor(flow/Q.step)]
 focus=0;problem=-1
 for(let i=0;i<f.length;i+=3)if(f[i+2]<0){
   [focus,problem]=Q.entries[Q.art[f[i]][0]];break
 }
}
function waitForList(){
 // The native TEAM_LIST selection comes before the list presentation. Only an
 // explicit forward input advances this pause, even after skipping the fast run.
 if(scene!=='fast'||pos!==D.lower)restoreBoard(D.lower)
 cam.reset(D.hold.camera)
 scene='prelist';style=D.hold.style;flow=0;idx=-1;card=0;focus=0;problem=-1
 highlightSince=tm;blink=false;dirty=true
}
function openList(atEnd=false){
 if(pos!==D.lower)restoreBoard(D.lower)
 scene=atEnd?'list':'listReady';flow=atEnd?listDuration:0;idx=-1;card=0;focus=0;problem=-1;style='NORMAL'
 dirty=true
}
function pauseAt(i,seek=false){
 if(!D.manual[i])return
 let [n,id,p,s,award,target]=D.manual[i]
 const snap=seek||scene!=='manual'||i!==idx+1||pos>n
 if(snap)restoreBoard(n);else while(pos<n)apply(true)
 scene='manual';idx=i;focus=id;problem=p;style=s;card=award
 if(snap)cam.reset(target);else cam.target(target)
 if(card||style.endsWith('HIGHLIGHT')){
    const place=rows.findIndex(r=>r.parts[0]===id)+1
    cacheArt(place)
 }
 dirty=true
}
function next(){
 switch(scene){
   case 'logo':startAtBottom();break
   case 'start':rapid();break
   case 'fast':waitForList();break
   case 'prelist':openList();break
   case 'listReady':scene='list';flow=0;dirty=true;break
   case 'list':pauseAt(0,true);break
   case 'manual':if(idx<total-1)pauseAt(idx+1);break
 }
}
function previous(){
 if(scene==='manual'){if(idx>0)pauseAt(idx-1,true);else openList(true)}
 else if(scene==='list')openList()
 else if(scene==='listReady')waitForList()
 else if(scene==='prelist'||scene==='fast')startAtBottom()
 else if(scene==='start')showLogo()
}
function advanceClock(dt){
 if(scene==='fast'){
   runTo(Math.min(D.flyStop,flow+dt*queueSpeed))
   if(flow>=D.flyStop)waitForList()
 }else if(scene==='list'){
   const was=flow;flow=Math.min(listDuration,flow+dt);dirty=dirty||flow!==was
 }else tm+=dt
}
function tick(dt){
 advanceClock(dt)
 if(scene==='prelist')dirty=true
 if(scene==='manual'){
   const moving=cam.busy()||rows.some(r=>r.y.busy())
   const light=problem>=0&&(tm*1.75/1000)%1<.6
   if(light!==blink){blink=light;dirty=true}
   dirty=dirty||moving||movingLast;movingLast=moving
 }
 if(dirty)draw()
}
function loop(t){
 if(!prevTime)prevTime=t
 if(!document.hidden)tick(Math.min(100,t-prevTime))
 prevTime=t;requestAnimationFrame(loop)
}
function plain(e){return ready&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!e.shiftKey&&!e.isComposing}
function handle(e){
 if(!plain(e))return
 const forward=[' ','ArrowDown','ArrowRight'].includes(e.key)
 if(!forward&&e.key!=='ArrowUp'&&e.key!=='ArrowLeft')return
 e.preventDefault()
 if(e.repeat)return
 if(forward)next();else previous()
}
async function main(){
 logo.src=D.cover
 await logo.decode();sizeStage();showLogo();draw()
 await Promise.all([header,...pages,listHead,...masters,judgeBg,judgeArt].map(im=>im.decode()))
 g.drawImage(judgeBg,0,0);g.drawImage(judgeArt,0,0)
 for(let i=0;i<12;i++)judgeRow(i)
 warmEmblems()
 await prepareList();draw()
 cacheArt(D.cut);ready=true
 window.addEventListener('resize',sizeStage)
 document.addEventListener('keydown',handle)
 document.addEventListener('click',e=>{if(plain(e)&&e.button===0)next()})
 document.addEventListener('contextmenu',e=>e.preventDefault())
 document.addEventListener('mouseup',e=>{if(plain(e)&&e.button===2)previous()})
 document.addEventListener('visibilitychange',()=>{prevTime=performance.now()})
 requestAnimationFrame(loop)
}
main()
