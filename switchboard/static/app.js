/* Factory Switchboard front end. Painted rooms (from switchboard_painted), the black-and-gold tab bar, DEMO mode
   (demo.js, sample data, no network) and LIVE mode (the switchboard API, after Dee signs in).
   Overlay positions are % of each 1376x768 picture, sized from --u (1% of the picture's width). */
(function(){
"use strict";
var $=function(s,r){return (r||document).querySelector(s)};
var $$=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
var esc=function(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
var REDUCE=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches;
var IMG_W=1376,IMG_H=768;
var FILE=location.protocol==="file:";
var MODE="demo";try{MODE=localStorage.getItem("sbMode")==="live"&&!FILE?"live":"demo"}catch(e){}
var S={state:null,cache:{},business:null,reviewIdx:0,openJob:null,outAfter:0};

/* ---------- api: DEMO goes to demo.js, LIVE to the switchboard ---------- */
function api(method,path,body){
 if(MODE==="demo"){
  return new Promise(function(res,rej){try{res(JSON.parse(JSON.stringify(window.DEMO_API(method,path,body))))}catch(e){rej(e)}});
 }
 var opt={method:method,credentials:"same-origin",headers:{}};
 if(method!=="GET"){opt.headers["X-Switchboard"]="1";opt.headers["Content-Type"]="application/json";opt.body=JSON.stringify(body||{})}
 return fetch(path,opt).then(function(r){return r.json().catch(function(){return {}}).then(function(j){
  if(!r.ok){var e=new Error(j.message||j.detail||("Error "+r.status));e.status=r.status;e.switchOff=j.switch==="off";throw e}return j})});
}
var GET=function(p){return api("GET",p)}, POST=function(p,b){return api("POST",p,b)};
function toast(msg){var t=$("#toast");t.textContent=msg;t.classList.add("on");clearTimeout(t._h);t._h=setTimeout(function(){t.classList.remove("on")},3200)}
function fail(e){if(e&&e.status===401&&MODE==="live"){signIn();return}toast(e&&e.message?e.message:"Something went wrong")}
function when(iso){if(!iso)return "";var d=new Date(iso);return isNaN(d)?String(iso).slice(0,16):d.toLocaleString([], {month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"})}
function on(k){return !!(S.state&&S.state.switches&&S.state.switches[k]&&S.state.switches[k].on)}
function fs(f,min,extra){return 'fs" style="--f:'+f+(min?';--min:'+min+'px':'')+(extra?';'+extra:'')}

/* ---------- overlay helpers ---------- */
function ov(x,y,w,h,cls,html,act,arg,label){
 var tag=act?"button":"div";
 return '<'+tag+' class="ov '+cls+'" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%"'+
  (act?' data-act="'+act+'" data-arg="'+esc(arg==null?"":arg)+'" aria-label="'+esc(label||act)+'"':' aria-hidden="true"')+'>'+html+'</'+tag+'>';
}
function plaque(big,sm,f){return '<div class="big '+fs(f||1.1)+'">'+big+'</div>'+(sm?'<div class="sm '+fs(.5,7)+'">'+sm+'</div>':'')}
function screen(nm,st,f){return '<div class="nm '+fs(f||.9)+'">'+esc(nm)+'</div>'+(st?'<div class="st '+fs(.46,7)+'">'+st+'</div>':'')}
function lines(arr,f){var h=arr.map(function(l){return '<div class="ln">'+(l.charAt(0)==="$"||l.charAt(0)==="["?'<b>'+esc(l)+'</b>':esc(l))+'</div>'}).join("");return '<div class="'+fs(f||.45,6)+';width:100%">'+h+'</div>'}
var FOLDER='<svg viewBox="0 0 24 18"><path d="M1 3a2 2 0 0 1 2-2h6l2 2.5h10a2 2 0 0 1 2 2V15a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2z" fill="url(#fg)" stroke="#90682B" stroke-width=".6"/></svg>';

/* ---------- the rooms ---------- */
var SCR=[[10.8,17.1],[25.4,31.6],[39.9,46.1],[54,60.2],[68.4,74.7],[83,89.3]];
var LAMPS=[[11,15.4],[25.8,30.4],[40.6,45],[55,59.3],[69.4,73.9],[84.3,88.8]];
var PLQ=[18.5,28.2,37.9,47.5,57.2,66.7,76.3];
var CRATES=[[13.7,14.2],[21.9,18.2],[13.7,29.2],[21.9,31.8],[13.7,44.2],[21.9,45.6],[13.6,59.6],[21.8,59.4]];
var STAGES=["new","replied","onboarding","live"],STAGE_NAME={new:"New",replied:"Replied",onboarding:"Onboarding",live:"Live"};
var LAUNCH_SLOTS=["avatar_start","avatar_stop","avatar_restart",null,null,null,"Start_Factory.bat"];   // Dee, Dec 2: Brea's three levers, three Spares, and the chained Start_Factory (banned)

var ROOMS=[
 {k:"entrance",n:"Entrance",img:"entrance",ico:'<path d="M6 21V4h12v17M3 21h18M14 12.5h.5"/>'},
 {k:"floor",n:"Main floor",img:"floor",ico:'<path d="M3 20h18M5 20V9l7-5 7 5v11M9 20v-5h6v5"/>',load:function(){return GET("/api/activity?limit=30")}},
 {k:"dock",n:"Loading dock",img:"dock",sw:"INTAKE",ico:'<path d="M4 9h16v10H4zM4 9l3-4h10l3 4M12 9v10"/>',load:function(){return GET("/api/leads")}},
 {k:"bay",n:"Service bay",img:"bay",sw:"SUPPORT",ico:'<path d="M14.5 5.5a4 4 0 0 0 4.9 4.9L11 18.8 8.2 16l8.3-8.4M5 19l3-3"/>',load:loadBay},
 {k:"bench",n:"Workshop",img:"workshop",sw:"BENCHES",ico:'<path d="M3 5h18v12H3zM7 9l3 3-3 3M12 15h5M8 21h8"/>',load:function(){return GET("/api/benches")}},
 {k:"review",n:"Review room",tab:"Review",img:"review",sw:"REVIEW",ico:'<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',load:function(){return GET("/api/review")}},
 {k:"launcher",n:"Launcher room",tab:"Launcher",img:"launcher",sw:"LAUNCHERS",ico:'<path d="M7 21h10M9 21v-4h6v4M12 17l5-11"/><circle cx="17.6" cy="4.6" r="1.6"/>',load:function(){return GET("/api/launchers")}},
 {k:"office",n:"Dee's office",img:"office",ico:'<path d="M3 4h18v12H3zM8 20h8M12 16v4"/>'},
 {k:"storage",n:"File room",tab:"File room",img:"storage",sw:"FILE_ROOM",ico:'<path d="M4 3v18M20 3v18M4 9h16M4 15h16M7 6h3M13 12h3M8 18h3"/>'},
 {k:"vault",n:"The Vault",tab:"Vault",img:"vault",sw:"VAULT",ico:'<path d="M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4M12 15v2"/>'},
 {k:"night",n:"Night shift",img:"night",ico:'<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>',load:function(){return GET("/api/night")}},
 {k:"projects",n:"Projects",img:"projects",ico:'<path d="M3 20h18M6 20v-7M11 20V6M16 20v-10"/>',load:function(){return GET("/api/projects")}},
 {k:"architect",n:"Architect desk",tab:"Architect",img:"architect",sw:"ARCHITECT",ico:'<path d="M12 3l-8 18M12 3l8 18M7 14h10M12 3v3"/>',load:function(){return GET("/api/architect")}},
 {k:"design",n:"Design room",tab:"Design",img:"design",sw:"DESIGN_ROOM",ico:'<path d="M3 21l3-1 11-11-2-2L4 18l-1 3zM14 6l2-2 4 4-2 2M3 3h7M3 7h4"/>',load:function(){return GET("/api/design")}},
 {k:"marketing",n:"Marketing wing",tab:"Marketing",img:"marketing",sw:"MARKETING",ico:'<path d="M3 10v4h4l9 5V5L7 10H3zM19 9a4 4 0 0 1 0 6"/>',load:function(){return GET("/api/marketing")}}
];
var R={};ROOMS.forEach(function(r){R[r.k]=r});
function loadBay(){return GET("/api/support/businesses").then(function(bs){
 if(!S.business||bs.indexOf(S.business)<0)S.business=bs[0]||null;
 return S.business?GET("/api/support/cases?business="+encodeURIComponent(S.business)).then(function(cs){return {businesses:bs,cases:cs}}):{businesses:bs,cases:[]}})}

/* ---------- what each room shows ---------- */
/* DESIGN RULE (Dee, Dec 1): tap the real object painted in the picture. Labels stay quiet: thin engraved gold lettering
   (eng on dark surfaces, engl on light ones) or a small dark-glass plate with a hairline gold edge (glass). Never a solid
   gold slab. brass() is only for the Vault, which Dee likes as it is. */
function eng(x,y,w,h,text,act,arg,label,f,cls){return ov(x,y,w,h,"eng"+(cls?" "+cls:""),'<span class="'+fs(f||.75,9)+'">'+text+'</span>',act,arg,label)}
function glass(x,y,w,h,text,act,arg,label,f,cls){return ov(x,y,w,h,"glass"+(cls?" "+cls:""),'<span class="'+fs(f||.66,9)+'">'+text+'</span>',act,arg,label)}
/* a painted button: the whole shape is tappable; its engraved label shows under it on hover, focus or tap */
function dome(x,y,w,h,cls,text,act,arg,label){return ov(x,y,w,h,"dome "+cls,'<span class="dl '+fs(.82,11)+'">'+text+'</span>',act,arg,label)}
var touchTap=false;document.addEventListener("pointerdown",function(e){touchTap=e.pointerType==="touch"},true);
function showLabel(b,ms){b.classList.add("armed");clearTimeout(b._h);b._h=setTimeout(function(){b.classList.remove("armed");var s=b.firstChild;if(s&&b._txt)s.textContent=b._txt},ms||2600)}
function brass(x,y,w,h,text,act,arg,label,f,cls){return ov(x,y,w,h,"brass"+(cls?" "+cls:""),'<span class="'+fs(f||.7,8)+'">'+text+'</span>',act,arg,label)}
/* Where each room's small "Switch off" lettering is engraved: its door, desk, board or wall. */
var SIGN={design:[38.2,29.4,8,3.4],dock:[44,28.6,12,3.6],bay:[45,38.4,10,3.6],bench:[44.8,74.4,10.4,3.6],review:[42.6,73,9,3.6],launcher:[22.4,20.6,11.2,3.8],
 storage:[25.6,42.6,5,5.6],vault:[45.2,61.6,9.6,3.4],night:[45,56.2,10,3.4],architect:[43.6,49.6,12,4],marketing:[45.4,29.4,9.2,3.3]};
function offSign(k){var p=SIGN[k];return p?ov(p[0],p[1],p[2],p[3],k==="vault"?"brass off":(k==="architect"||k==="launcher"?"engl":"eng")+" off",'<span class="'+fs(.78,10)+'">'+(k==="storage"?"Switch<br>off":"Switch off")+'</span>',"offSign",k,"Switch off: what this means"):""}
function shown(list,n){return list.slice(0,n)}

var RENDER={
 entrance:function(){
  return ov(35.6,19.6,28.8,14.4,"plaque",'<div style="width:46%;height:52%;background:url(brand/brea-wordmark.webp) center/contain no-repeat"></div><div class="big gold-text '+fs(1.1)+'">Factory</div>',"mode",null,"Demo or live")+
   ov(38.5,38.9,23.2,44,"doors",'<i class="leaf l"></i><i class="leaf r"></i>',"enter",null,"Open the doors and enter the factory");
 },
 floor:function(d){
  var a=(S.state&&S.state.aurora&&S.state.aurora.data)||{},online=S.state&&S.state.agent_online;
  var ram=a.ram||{},gpu=(a.vram||[])[0],cdisk=(a.disks||[])[0],av=a.avatar||{},br=(a.benches_running||[]).length;
  var vp=gpu?Math.round(gpu.used_mb/gpu.total_mb*100):null;
  var st=[
   ["Agent link",online?"online":"offline",online?"g":"r"],
   ["RAM",ram.used_pct!=null?ram.used_pct+"% used":"no status",ram.used_pct>90?"r":ram.used_pct>75?"a":ram.used_pct!=null?"g":"o"],
   ["VRAM",vp!=null?vp+"% used":"no status",vp>92?"r":vp>80?"a":vp!=null?"g":"o"],
   ["Disk C",cdisk?Math.round(cdisk.free_gb)+" GB free":"no status",cdisk&&cdisk.free_gb<50?"r":cdisk&&cdisk.free_gb<120?"a":cdisk?"g":"o"],
   ["Benches",on("BENCHES")?br+" of 3 busy":"switch off",on("BENCHES")?(br===3?"a":"g"):"o"],
   ["Avatar",av.running?(av.private_gb!=null?av.private_gb+" GB":"running"):"not running",av.running?(av.private_gb>14?"r":av.private_gb>10?"a":"g"):"o"]];
  var h="";st.forEach(function(s,i){h+=ov(SCR[i][0],50.5,SCR[i][1]-SCR[i][0],6.5,"screen",screen(s[0],esc(s[1]),.72),"station",i,s[0]);
   LAMPS[i].forEach(function(x){h+=ov(x-1,58.6,2,3.6,"lamp "+s[2],"")})});
  return h;
 },
 dock:function(d){
  d=Array.isArray(d)?d:[];var by={};STAGES.forEach(function(s){by[s]=d.filter(function(l){return l.stage===s})});
  var P=[[12.4,52.9,7.2,6.2],[39.3,46,5.6,15.4],[56.8,46,5.6,15.4],[76.1,46,5.6,15.4]],h="";
  STAGES.forEach(function(s,i){var p=P[i];h+=ov(p[0],p[1],p[2],p[3],"plaque",'<div class="nm '+fs(.62,8,"font-family:var(--display);color:var(--gold-hi)")+'">'+STAGE_NAME[s]+'</div><div class="'+fs(i?1.2:.85,10,"font-family:var(--display);color:var(--gold-hi);line-height:1.15")+'">'+by[s].length+'</div>',"stage",s,STAGE_NAME[s])});
  /* The belt slides; boxes ride in from New, pausing at each sign, and stop at the sign of their real stage (never past it). */
  var boxes="";STAGES.forEach(function(s){shown(by[s],2).forEach(function(l,j){
   boxes+='<div class="ride '+s+'" style="--o:'+(j*9)+'%"><button class="cbox" data-act="lead" data-arg="'+l.id+'" title="'+esc(l.name)+'" aria-label="'+esc(l.name+", "+STAGE_NAME[s])+'"><span>'+esc(l.name)+'</span></button></div>'})});
  return '<div class="beltbed" aria-hidden="true"><div class="beltplane"><div class="slats"></div></div></div>'+h+'<div class="ov belt" style="left:12.6%;top:60%;width:82%;height:5.4%">'+boxes+'</div>';
 },
 bay:function(d){
  d=d||{cases:[],businesses:[]};var open=d.cases.filter(function(c){return c.status!=="closed"});
  var h=ov(36.6,21.2,26.8,21.6,"board",'<div class="big gold-text '+fs(1.2)+'">Service bay</div><div class="'+fs(.85,10,"font-family:var(--display);color:var(--gold-hi);margin-top:.4em")+'">'+esc(S.business||"No cases yet")+'</div><div class="sm '+fs(.58,8)+'">'+open.length+' open · '+(d.cases.length-open.length)+' closed</div>',"business",null,"Choose a business or open a case");
  var CP=[[25.5,54.1],[40.2,53.9],[54.3,53.9],[69.9,54.1]];
  shown(open,4).forEach(function(c,i){h+=eng(CP[i][0]-.2,53.2,5.8,13.4,"Case "+c.id+"<br>"+(c.status==="waiting_approval"?"waiting":"step "+c.step+" of 4"),"case",c.id,"Case "+c.id+": "+c.title,.72,"cab")});
  return h;
 },
 desk:function(d){
  var n=d&&d.pending?d.pending.length:0;
  return dome(37,57.6,7.2,5.6,n?"glowbtn":"",n?"Approve":"All clear","approve",null,n?n+" waiting: open the next approval":"Nothing is waiting")+
   ov(55.2,50.3,9,9.2,"screen",'<div class="nm '+fs(.62)+'">Waiting</div><div class="gold-text '+fs(1.9,null,"font-family:var(--display);line-height:1")+'">'+n+'</div><div class="st '+fs(.46,7)+'">Brea alerts '+(on("ALERTS_TO_BREA")?"on":"off")+'</div>',"approvals",null,"All approvals")+
   ov(38,72.5,24,6,"",'<div class="gold-text '+fs(1.25,null,"font-family:var(--title);letter-spacing:.3em;font-weight:600")+'">APPROVALS</div>');
 },
 bench:function(d){
  d=d||{benches:{},queue:[],shelf:[],awaiting_approval:[],review:[]};
  var BIG=[[15.9,52.9,7.8,8.1],[45.8,52.9,7.6,8.1],[74.9,52.9,7.9,8.1]],h="";
  var PLATE=[[13.2,69.2,13.4,5.2],[43.2,68.6,13.2,5.2],[74,69.2,13.4,5.2]];
  [1,2,3].forEach(function(b,i){var j=d.benches[b],p=BIG[i],q=PLATE[i];
   h+=ov(p[0],p[1],p[2],p[3],"screen",j?'<div class="nm '+fs(.62,9)+'">'+esc(j.status==="pausing"?"Pausing":"Building")+'</div><div class="st '+fs(.48,7)+'">'+esc(j.lane_name||j.lane)+'</div>':'<div class="nm '+fs(.75,10)+'">Free</div><div class="st '+fs(.48,7)+'">send a job</div>',"benchScreen",b,"Bench "+b);
   h+=eng(q[0],q[1],q[2],q[3],j?esc(j.title):"Bench "+b,"benchScreen",b,j?"Bench "+b+": "+j.title:"Bench "+b+", free",j?.82:.95,"name")});
  var c=((S.state&&S.state.aurora&&S.state.aurora.data)||{}).claude||{live:[],saved:[]},saved=(c.saved||[]).reduce(function(n,f){return n+(f.sessions||0)},0);
  h+=ov(28.6,53.6,5,5.1,"screen",screen("Queue",String(d.queue.length),.5),"queue",null,"Queue");
  h+=ov(34,53.5,3.8,4.9,"screen",'<div class="nm '+fs(.5,8)+'">Shelf</div><div class="st '+fs(.4,7.5)+'">'+(c.live||[]).length+' open<br>'+saved+' saved</div>',"shelf",null,"Shelf: Claude Code sessions, "+(c.live||[]).length+" open and "+saved+" saved");
  h+=ov(61.7,53.5,3.7,4.9,"screen",screen("Needs OK",String(d.awaiting_approval.length),.36),"approvals",null,"Waiting for your OK");
  h+=ov(65.5,53.5,4.7,5.2,"screen",screen("Review",String(d.review.length),.48),"reviewList",null,"Review");
  return h;
 },
 review:function(d){
  var list=(d&&d.items)||[],it=list[S.reviewIdx%Math.max(1,list.length)];
  if(!it)return ov(36.5,21,27,30.5,"screen",screen("Review room","Nothing waiting. Everything that needs your tap lands here.",1.1))+
   ov(21.5,38,10.5,10.6,"screen",screen("Screenshots","none",.6))+ov(68,38,10.5,10.6,"screen",screen("Previews","none",.6));
  var ln=function(t,f,c){return '<div class="rl '+fs(f,8,c?"color:"+c:"")+'">'+esc(t)+'</div>'};
  var j=it.job||{},a=it.approval||{},pv=(j.previews||[]).concat(j.changed_files||[]);
  var st=it.kind==="job"?(j.status==="verified"?"Verified":j.status==="unverified"?"Unverified (no proof)":"Failed"):(a.status==="waiting_tap"?"Brea heard yes · tap to finish":it.changes_code?"Changes code: needs your tap":"Waiting for you");
  return ov(36.5,21,27,30.5,"screen rv",ln(it.title,1.05,"var(--gold-hi)")+ln((it.from||"factory")+" · "+(it.kind==="job"?"job ":"item ")+it.id,.62)+ln(st,.8,it.kind==="job"&&j.status==="verified"?"#8fe0ab":"#f3c46b")+
    '<div class="rt '+fs(.6,8)+'">'+esc((it.summary||"").slice(0,260))+'</div>'+ln(list.length>1?(S.reviewIdx%list.length+1)+" of "+list.length:"Tap for details",.5),"inboxItem",it.kind+":"+it.id,"Review: "+it.title)+
   ov(21.5,38,10.5,10.6,"screen rv",ln("Screenshots",.62,"var(--gold-hi)")+shown((j.screenshots||[]).length?j.screenshots:["none"],3).map(function(x){return ln(x,.46)}).join(""),"inboxItem",it.kind+":"+it.id,"Screenshots")+
   ov(68,38,10.5,10.6,"screen rv",ln("Previews, files",.62,"var(--gold-hi)")+shown(pv.length?pv:["none"],3).map(function(x){return ln(x,.46)}).join(""),"inboxItem",it.kind+":"+it.id,"Previews and files")+
   dome(36.9,57.8,7,5.4,"glowbtn","Open","inboxItem",it.kind+":"+it.id,"Open "+it.title)+
   dome(56.3,58.5,6.2,4.7,"sb",list.length>1?"Next":"List","inboxNext",null,list.length>1?"Next item":"Everything waiting");
 },
 launcher:function(d){
  var L={};((d&&d.launchers)||[]).forEach(function(x){L[x.file.toLowerCase()]=x});var h="";
  var LEVER={avatar_start:"Start Brea",avatar_stop:"Stop Brea",avatar_restart:"Restart Brea"};   // names show even before the list loads (switch off)
  LAUNCH_SLOTS.forEach(function(f,i){var x=f&&(L[f.toLowerCase()]||(LEVER[f]&&{name:LEVER[f],kind:"avatar",banned:false})),start=f==="Start_Factory.bat",gold=x&&x.kind==="avatar";
   var txt=start?'Start_Factory<br>— banned':x?esc(x.name.replace(/\s*\(.*\)/,""))+(x.banned?'<br>banned':''):'<span class="spare">Spare</span>';
   h+=ov(PLQ[i]-.5,38,6,34.5,"lever",'<div class="lv eng"><span class="'+fs(gold?.58:.52,8,"color:"+(start||(x&&x.banned)?"#ffb3ab":"var(--gold-hi)"))+'">'+txt+'</span></div>',f?"launch":null,f,x?x.name:"Spare panel")});
  return h;
 },
 office:function(){
  var lanes=((S.state&&S.state.lanes)||[]),top=shown(lanes,9);
  return ov(42.4,33.6,15.6,21.6,"screen desk-screen",'<div class="nm '+fs(.82,11,"margin:.25em 0 .6em")+'">Danielle\'s Desktop</div><div class="folders '+fs(.66,9)+'">'+top.map(function(l){return '<div>'+FOLDER+'<span>'+esc(l.name)+'</span></div>'}).join("")+'</div>'+(lanes.length>9?'<div class="st '+fs(.46,7)+'">and '+(lanes.length-9)+' more</div>':''),"desktop",null,"Danielle's Desktop")+
   eng(35.6,67,8,7.5,"Talk to<br>Brea","breaOffice",null,"Talk to Brea, full page",.8)+
   eng(67.6,67,11,7.5,"Idea pad","ideas",null,"Your idea pad",.9)+
   eng(48.6,64.5,9.5,5.5,"Calendar","calendar",null,"Timeline and calendar",.8);
 },
 storage:function(){
  var h="";roots().slice(0,8).forEach(function(r,i){var c=CRATES[i];h+=ov(c[0]-3.4,c[1]-4,6.8,8.4,"crate",'<div class="glass" style="transform:skewY('+[14,7,2,0][i>>1]+'deg)"><span class="'+fs(.6,8)+'">'+esc(r.name)+'</span></div>',"crate",r.key,r.name)});
  var a=(S.state&&S.state.aurora&&S.state.aurora.data)||{},ds=a.disks||[],gp=(a.vram||[])[0];
  var G=[ds[0]?ds[0].used_pct:0,ds[1]?ds[1].used_pct:0,a.ram?a.ram.used_pct:0,gp?Math.round(gp.used_mb/gp.total_mb*100):0];
  [61.4,64,66.9,69.8].forEach(function(x,i){h+='<div class="ov gauge" style="left:'+(x-1.1)+'%;top:43.4%;width:2.2%;height:3.95%;--p:'+(G[i]||0)+'" aria-hidden="true"></div>'+
   ov(x-1.3,43,2.6,7.6,"engl gl",'<span class="'+fs(.5,7)+'">'+["C:","D:","RAM","VRAM"][i]+'</span>',"station",i<2?3:i-1,["Disk C","Disk D","RAM","VRAM"][i]+" "+G[i]+"% used")});
  return h+eng(82.9,60.5,5.6,5.6,"Backup D:<br>"+(ds[1]?Math.round(ds[1].free_gb)+" GB free":"not seen"),"night",null,"Backup drive",.58);
 },
 vault:function(){
  return ov(37.3,27,25.3,46.4,"doorglow","")+ov(44.8,40.7,10.4,18.6,"wheel","")+
   '<div class="ov plaque" id="vaultEntries" style="left:41.5%;top:34%;width:17%;height:32%;opacity:0;pointer-events:none;justify-content:flex-start;padding:.8em;background:linear-gradient(180deg,#fff,#F6F1E8);color:var(--ink)"></div>'+
   ov(63.6,47.3,2.8,9,"keypad","","pin",null,"Vault PIN pad")+brass(63.4,57.2,3.2,2.3,"PIN","pin",null,"Vault PIN pad",.66);
 },
 night:function(d){
  d=d||{};var sum=(d.summary||"No morning summary yet.").split("\n").map(function(l){return l.replace(/^[#\-\s]+/,"").replace(/\(sample\)/g,"").trim()}).filter(Boolean);
  var w=d.watch||{},h=ov(41.5,43.7,17,16.4,"board nightboard",'<div class="'+fs(.66,9,"font-family:var(--display);color:var(--gold-hi);letter-spacing:.06em;margin-bottom:.35em")+'">Morning summary</div>'+shown(sum.slice(1).length?sum.slice(1):sum,4).map(function(l){return '<div class="nl '+fs(.44,7)+'">'+esc(l)+'</div>'}).join(""),"night",null,"Morning summary");
  var br=d.backup_report;var M=[[0,"Backup",!d.backup_on?"switch off":br&&br.ran?String(br.result):"no run yet"],[1,"Cleanup",d.cleanup_on?"report only":"switch off"],[4,"Watch",w.ram_pct!=null?"RAM "+w.ram_pct+"%":"no data"],[5,"Avatar",w.avatar_private_gb!=null?w.avatar_private_gb+" GB":"no data"]];
  M.forEach(function(m){var s=SCR[m[0]];h+=ov(s[0],50.5,s[1]-s[0],6.5,"screen",screen(m[1],esc(m[2]),.72),"night",null,m[1])});
  return h;
 },
 projects:function(d){
  var pick=shown((Array.isArray(d)?d:[]).slice(),5);
  var PP=[[11.4,36,11.8,19.5],[25.4,41,5.4,14.6],[41.6,45.4,16.8,10],[68.9,41,5.4,14.6],[77,36,11.8,19.5]],order=[2,0,4,1,3],h="";
  pick.forEach(function(l,n){var i=order[n],p=PP[i],sm=p[2]<7;
   h+=ov(p[0],p[1],p[2],p[3],"plaque",'<div class="'+fs(sm?.5:.85,8,"font-family:var(--display);color:var(--gold-hi);line-height:1.15;padding:0 .3em")+'">'+esc(l.name)+'</div><div style="width:82%"><div class="bar '+fs(.55,null,"--l:"+l.progress_live+";--b:"+l.progress_built)+'"><i class="built"></i><i class="live"></i></div></div><div class="sm '+fs(sm?.4:.5,7)+'">'+l.progress_live+'% live<br>'+l.progress_built+'% built</div>',"projects",null,l.name)});
  return h;
 },
 architect:function(d){
  d=d||{};
  return ov(37.6,21.6,24.8,10.4,"",'<div class="engraved '+fs(1.7,16)+'">Architect</div><div class="engraved small '+fs(.6,9)+'">plans, never builds</div>',"architect",null,"Architect desk")+
   ov(45.5,41.2,12,8,"paper",'<div class="'+fs(.95,10,"color:#6b4e16;font-family:var(--display)")+'">Hand me a spec</div>',"architect",null,"Architect desk")+
   glass(59.4,66.9,11,3.2,"Cap $"+Number(d.cap_usd||0).toFixed(0)+" · Spent $"+Number(d.spent_usd||0).toFixed(2),"architect",null,"Monthly cap and spending",.66);
 },
 design:function(d){
  d=d||{specs:[],designs:[]};
  /* Quiet engraved lettering / dark glass on the painted objects (design Part A2). The door plate is the painting's own
     engraved name, so nothing is added there and it isn't a button. */
  return glass(55.5,30,17,4.2,"Designs and mock-ups · "+(d.designs||[]).length,"designScreens",null,"Website designs and mock-ups",.62,"wide")+
   glass(86.8,33,10.4,4.6,"Checklists<br>and bars","statusBoard",null,"Each build's checklist and bars",.6)+
   eng(49.5,52.5,17,5,"Specs · "+(d.specs||[]).length,"designSpecs",null,"Specs for every build",.85)+
   eng(11.5,62,11.5,5.5,"Idea pad","ideas",null,"Your idea pad",.85);
 },
 marketing:function(d){
  var h=ov(35.6,19.6,28.8,14.4,"plaque",plaque('<span class="gold-text">Marketing</span>',"wing"));
  if(!on("MARKETING")||!d||!window.MKT)return h+glass(44.4,50.4,11.2,4.2,"Coming soon",null,null,"Coming soon",1,"wide");
  return h+window.MKT.room(d,{ov:ov,glass:glass,eng:eng});   // marketing.js: the doors open the posts preview
 }
};

/* ---------- the black-and-gold picker (no native menus anywhere). Keyboard: arrows, Home/End, Enter, Esc. ---------- */
function picker(id,label,opts,value){
 var cur=opts.filter(function(o){return o.v===value})[0]||opts.filter(function(o){return !o.off})[0]||{v:"",t:"Choose"};
 var last="",items=opts.map(function(o,i){var g=o.g&&o.g!==last?'<div class="pk-g" role="presentation">'+esc(o.g)+'</div>':"";last=o.g||last;
  return g+'<div class="pk-o" id="'+id+'_o'+i+'" role="option" data-v="'+esc(o.v)+'" aria-selected="'+(o.v===cur.v)+'"'+(o.off?' aria-disabled="true"':'')+'><b>'+esc(o.t)+'</b>'+(o.n?'<span>'+esc(o.n)+'</span>':'')+'</div>'}).join("");
 return '<div class="pk" id="'+id+'_pk"><input type="hidden" id="'+id+'" value="'+esc(cur.v)+'"><button type="button" class="pk-b" aria-haspopup="listbox" aria-expanded="false" aria-label="'+esc(label)+': '+esc(cur.t)+'" data-label="'+esc(label)+'"><span>'+esc(cur.t)+'</span><i aria-hidden="true"></i></button><div class="pk-l" role="listbox" tabindex="-1" aria-label="'+esc(label)+'" hidden>'+items+'</div></div>'}
function pkOpen(pk,open){$$(".pk").forEach(function(o){if(o!==pk||!open){$(".pk-l",o).hidden=true;$(".pk-b",o).setAttribute("aria-expanded","false")}});
 if(open){var l=$(".pk-l",pk);l.hidden=false;$(".pk-b",pk).setAttribute("aria-expanded","true");pkMark(pk,$('[aria-selected="true"]',l)||$(".pk-o:not([aria-disabled])",l));l.focus({preventScroll:true});if(l.scrollIntoView)l.scrollIntoView({block:"nearest"})}}
function pkMark(pk,o){var l=$(".pk-l",pk);$$(".pk-o",l).forEach(function(x){x.classList.toggle("at",x===o)});if(o){l.setAttribute("aria-activedescendant",o.id);var t=o.offsetTop,b=t+o.offsetHeight;if(t<l.scrollTop)l.scrollTop=t;else if(b>l.scrollTop+l.clientHeight)l.scrollTop=b-l.clientHeight}}
function pkPick(pk,o){if(!o||o.getAttribute("aria-disabled")){if(o)toast($("span",o)?$("b",o).textContent+": "+$("span",o).textContent:"Not available");return}
 var i=$("input",pk),b=$(".pk-b",pk),t=$("b",o).textContent;i.value=o.getAttribute("data-v");$("span",b).textContent=t;b.setAttribute("aria-label",b.getAttribute("data-label")+": "+t);
 $$(".pk-o",pk).forEach(function(x){x.setAttribute("aria-selected",x===o)});pkOpen(pk,false);b.focus();i.dispatchEvent(new Event("change",{bubbles:true}))}
document.addEventListener("click",function(e){var o=e.target.closest(".pk-o"),b=e.target.closest(".pk-b"),pk=e.target.closest(".pk");
 if(o)pkPick(pk,o);else if(b)pkOpen(pk,$(".pk-l",pk).hidden);else if(!pk)pkOpen(null,false)});
document.addEventListener("keydown",function(e){var pk=e.target.closest&&e.target.closest(".pk");if(!pk)return;var l=$(".pk-l",pk),open=!l.hidden;
 if(!open){if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();pkOpen(pk,true)}return}
 var os=$$(".pk-o:not([aria-disabled])",l),at=os.indexOf($(".pk-o.at",l)),k=e.key;
 if(k==="ArrowDown"||k==="ArrowUp"||k==="Home"||k==="End"){e.preventDefault();pkMark(pk,os[k==="Home"?0:k==="End"?os.length-1:Math.max(0,Math.min(os.length-1,at+(k==="ArrowDown"?1:-1)))])}
 else if(k==="Enter"||k===" "){e.preventDefault();pkPick(pk,$(".pk-o.at",l))}
 else if(k==="Escape"){e.preventDefault();e.stopPropagation();pkOpen(pk,false);$(".pk-b",pk).focus()}
 else if(k==="Tab")pkOpen(pk,false)
 else if(k.length===1){var m=os.filter(function(x){return x.textContent.toLowerCase().indexOf(k.toLowerCase())===0})[0];if(m)pkMark(pk,m)}
},true);

/* ---------- build the world ---------- */
var world=$("#world"),els={},cur=null,trail=[],hinted=false;
/* Gold code INSIDE the glass (tubes.js). Each tube is a straight piece of glass with its own clip, so nothing can show
   outside it. Runs read left to right along the tube; drops carry upright letters. SVG's own animation, no JS loop;
   paused when the room isn't showing; still under reduced motion. */
function tubeSvg(k){
 var t=(window.TUBES||{})[k];if(!t)return "";
 var id="tb_"+k,deep=t.tone==="deep",n=0,dn=0;
 var fill=deep?["#6b4c12","#b98a2c","#7a5816"]:["#C6A258","#FDFCDB","#DFC274"];
 var h='<svg class="tubes" viewBox="0 0 1376 768" preserveAspectRatio="none" aria-hidden="true" focusable="false"><defs><linearGradient id="'+id+'_g"><stop offset="0" stop-color="'+fill[0]+'"/><stop offset=".5" stop-color="'+fill[1]+'"/><stop offset="1" stop-color="'+fill[2]+'"/></linearGradient>';
 var body="",ink='fill="url(#'+id+'_g)" stroke="'+(deep?"rgba(255,251,232,.8)":"rgba(20,12,0,.5)")+'" stroke-width="1.4" paint-order="stroke"';
 t.lines.forEach(function(l,i){
  var f=l.font||t.font,cid=id+"_c"+i,anim=function(a,b){return REDUCE?"":'<animateTransform attributeName="transform" type="translate" from="'+a+'" to="'+b+'" dur="'+l.dur+'s" begin="-'+(i*2.3).toFixed(1)+'s" repeatCount="indefinite"/>'};
  if(l.kind==="run"){
   var p=l.p,len=Math.hypot(p[2]-p[0],p[3]-p[1]),ang=Math.atan2(p[3]-p[1],p[2]-p[0])*180/Math.PI,txt=window.TUBE_CODE[n++%window.TUBE_CODE.length],tl=txt.length*f*.6;
   h+='<clipPath id="'+cid+'">'+l.win.map(function(w){return '<rect x="'+w[0]+'" y="'+(-l.w/2)+'" width="'+(w[1]-w[0])+'" height="'+l.w+'"/>'}).join("")+'</clipPath>';
   body+='<g transform="translate('+p[0]+' '+p[1]+') rotate('+ang.toFixed(2)+')"><g clip-path="url(#'+cid+')"><g'+(REDUCE?' transform="translate(6 0)"':'')+'>'+anim((-tl).toFixed(0)+" 0",len.toFixed(0)+" 0")+'<text y="0.34em" style="white-space:pre" font-size="'+f+'" '+ink+'>'+esc(txt)+'</text></g></g></g>';
  }else{
   var H=l.y2-l.y1,words=H>80?window.TUBE_WORDS_LONG:window.TUBE_WORDS,word=words[dn++%words.length],step=f*1.08,th=word.length*step;
   h+='<clipPath id="'+cid+'"><rect x="'+(-l.w/2)+'" y="0" width="'+l.w+'" height="'+H+'"/></clipPath>';
   body+='<g transform="translate('+l.x+' '+l.y1+')"><g clip-path="url(#'+cid+')"><g'+(REDUCE?' transform="translate(0 '+Math.max(0,(H-th)/2).toFixed(0)+')"':'')+'>'+anim("0 "+(-th).toFixed(0),"0 "+H.toFixed(0))+'<text text-anchor="middle" font-size="'+f+'" '+ink+'>'+word.split("").map(function(c,m){return '<tspan x="0" y="'+((m+.85)*step).toFixed(1)+'">'+esc(c)+'</tspan>'}).join("")+'</text></g></g></g>';
  }});
 return h+'</defs><g font-family="DM Mono, ui-monospace, monospace" font-weight="500">'+body+'</g></svg>';
}
function tubesPlay(k,play){var s=els[k]&&$("svg.tubes",els[k]);if(!s||REDUCE||!s.pauseAnimations)return;if(play)s.unpauseAnimations();else s.pauseAnimations()}
ROOMS.forEach(function(r){
 var el=document.createElement("section");el.className="room";el.id="room-"+r.k;el.setAttribute("aria-label",r.n);
 el.innerHTML='<div class="stage"><img class="bg" alt="'+esc(r.n)+' (painted room)" decoding="async" data-src="rooms/'+r.img+'.webp">'+tubeSvg(r.img)+'<div class="layer"></div></div><span class="swipe-hint">◀ swipe to look around ▶</span>';
 world.appendChild(el);els[r.k]=el;
});
ROOMS.forEach(function(r){tubesPlay(r.k,false)});   // all still until their room shows
function paint(k){
 var r=R[k],el=els[k];if(!el)return;
 var html="";try{html=RENDER[k](S.cache[k])}catch(e){html=""}
 if(S.state&&(r.sw?!on(r.sw):k==="night"&&!on("NIGHT_BACKUP")&&!on("NIGHT_CLEANUP")))html+=offSign(k);
 if(el._html!==html){el._html=html;if(k==="dock"){var now=Date.now();if(!S.dockT)S.dockT=now;el.style.setProperty("--t0",(-(now-S.dockT)/1000).toFixed(1)+"s")}$(".layer",el).innerHTML=html}
 if(k==="vault"&&VAULT.open)el.classList.add("vault-open");
}
function load(k){
 var r=R[k];if(!r)return Promise.resolve();
 var p=(r.load&&(!r.sw||on(r.sw)))?r.load():Promise.resolve(null);
 return p.then(function(d){S.cache[k]=d;paint(k)}).catch(function(e){if(e&&e.status===401&&MODE==="live")return signIn();if(!(e&&e.status===409))toast(e.message||"Couldn't load");paint(k)});
}
function refreshState(){return GET("/api/state").then(function(s){S.state=s;renderTabs();var ab=$("#askBreaBtn");if(ab)ab.hidden=!on("ARCHITECT")}).catch(function(e){if(e&&e.status===401&&MODE==="live")signIn();else if(MODE==="live")toast("The switchboard isn't answering.")})}

/* ---------- sizing + panning (from switchboard_painted) ---------- */
function size(){
 var W=world.clientWidth,H=world.clientHeight,s=Math.max(W/IMG_W,H/IMG_H),sw=IMG_W*s,sh=IMG_H*s,st=document.documentElement.style;
 st.setProperty("--sw",sw+"px");st.setProperty("--sh",sh+"px");st.setProperty("--u",(sw/100)+"px");
 ROOMS.forEach(function(r){center(els[r.k])});
}
var FOCUS={desk:49,architect:55,dock:48.2,office:52,review:47.8,vault:52,storage:17,night:50,launcher:29.5};   // where a phone looks first (% across the picture)
function center(el){var f=FOCUS[el.id.slice(5)]||50;el.scrollLeft=Math.max(0,el.scrollWidth*f/100-el.clientWidth/2);el.scrollTop=(el.scrollHeight-el.clientHeight)/2}
addEventListener("resize",size);
var drag=null;
world.addEventListener("pointerdown",function(e){if(e.pointerType!=="mouse"||e.button!==0)return;var el=els[cur];drag={x:e.clientX,y:e.clientY,l:el.scrollLeft,t:el.scrollTop,moved:false}});
addEventListener("pointermove",function(e){if(!drag)return;var el=els[cur],dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.abs(dx)+Math.abs(dy)>4)drag.moved=true;el.scrollLeft=drag.l-dx;el.scrollTop=drag.t-dy});
addEventListener("pointerup",function(){setTimeout(function(){drag=null},0)});
world.addEventListener("click",function(e){if(drag&&drag.moved){e.stopPropagation();e.preventDefault()}},true);

/* ---------- navigation ---------- */
function img(k){var i=$("img.bg",els[k]);if(!i.src)i.src=i.getAttribute("data-src")}
function go(k,fromBack){
 if(!R[k]||k===cur)return;
 if(cur&&!fromBack)trail.push(cur);
 img(k);var i=ROOMS.indexOf(R[k]);[i-1,i+1].forEach(function(j){if(ROOMS[j])img(ROOMS[j].k)});
 var el=els[k];center(el);
 if(cur){els[cur].classList.remove("on");tubesPlay(cur,false)}
 void el.offsetWidth;el.classList.add("on");cur=k;tubesPlay(k,true);
 $("#roomName").innerHTML='<span class="gold-text">'+esc(R[k].n)+'</span>';
 if(k==="dock"){S.dockT=0;el._html=null}   // each visit starts with the boxes riding in
 renderTabs();paint(k);load(k);
 if(el.scrollWidth>el.clientWidth*1.15&&!hinted){hinted=true;var h=$(".swipe-hint",el);h.classList.add("show");setTimeout(function(){h.classList.remove("show")},3200)}
 try{history.replaceState({sb:1},"","#"+k)}catch(e){}
}
function renderTabs(){
 var waiting=S.state&&(S.state.review_waiting||0);
 $("#tabrow").innerHTML=ROOMS.map(function(r){return '<button data-tab="'+r.k+'"'+(r.k===cur?' aria-current="page"':'')+'><svg viewBox="0 0 24 24" aria-hidden="true">'+r.ico+'</svg>'+esc(r.tab||r.n)+(r.k==="review"&&waiting?'<i class="dot" aria-label="'+waiting+' waiting"></i>':'')+'</button>'}).join("");
 var a=$('#tabrow [aria-current="page"]');if(a&&a.scrollIntoView)a.scrollIntoView({block:"nearest",inline:"center",behavior:REDUCE?"auto":"smooth"});
}
$("#tabrow").addEventListener("click",function(e){var b=e.target.closest("button[data-tab]");if(b)go(b.getAttribute("data-tab"))});

/* ---------- sheet ---------- */
var sheetOn=false,lastFocus=null,onClose=null;
function sheet(html,closeFn){lastFocus=document.activeElement;$("#sheet").classList.remove("wide");if(onClose){var f=onClose;onClose=null;f()}$("#shBody").innerHTML=html;$("#sheet").classList.add("on");$("#scrim").classList.add("on");sheetOn=true;onClose=closeFn||null;setTimeout(function(){$("#shX").focus()},50)}
function closeSheet(){if(!sheetOn)return;$("#sheet").classList.remove("on");$("#scrim").classList.remove("on");sheetOn=false;if(onClose){var f=onClose;onClose=null;f()}if(lastFocus&&lastFocus.focus)lastFocus.focus()}
$("#shX").onclick=closeSheet;$("#scrim").onclick=closeSheet;
document.addEventListener("keydown",function(e){if(e.key==="Escape"){if(sheetOn)closeSheet();else if(listOn)closeList()}});
function logList(rows){return '<ul class="log">'+rows.map(function(r){return '<li><time>'+esc(r[0])+'</time><span>'+esc(r[1])+'</span></li>'}).join("")+'</ul>'}

/* ---------- clicks on overlays and in sheets ---------- */
document.addEventListener("click",function(e){var b=e.target.closest("[data-act]");if(!b)return;var act=b.getAttribute("data-act"),arg=b.getAttribute("data-arg");if(ACT[act]){e.preventDefault();ACT[act](arg,b)}});
var ACT={
 go:function(k){closeSheet();go(k)},
 enter:function(_,b){if(REDUCE){go("floor");return}b.classList.add("open");setTimeout(function(){if(cur==="entrance")go("floor");setTimeout(function(){b.classList.remove("open")},800)},950)},
 mode:function(){ACT.modeSwitch()},
 modeSwitch:function(){
  if(FILE){toast("LIVE needs the switchboard server. Opened from a file, only DEMO works.");return}
  var next=MODE==="demo"?"live":"demo";
  sheet('<div class="kicker">Mode</div><h2 id="shT">'+(next==="live"?"Go LIVE?":"Back to DEMO?")+'</h2><p>'+(next==="live"?"LIVE reads the real switchboard and needs Dee's sign-in. Every switch there starts OFF.":"DEMO shows sample data only. Nothing is read or changed.")+'</p><div class="btns"><button class="btn gold" data-act="setMode" data-arg="'+next+'">'+(next==="live"?"Go LIVE":"Show DEMO")+'</button><button class="btn line" data-act="close">Not now</button></div>');
 },
 setMode:function(m){MODE=m;try{localStorage.setItem("sbMode",m)}catch(e){}S.cache={};closeSheet();updateMode();start()},
 close:function(){closeSheet()},
 switches:function(){showSwitches()},
 toggle:function(k){askToggle(k)},
 station:function(i){showStation(+i)},
 stage:function(s){var d=S.cache.dock||[];sheet('<div class="kicker">Loading dock · '+STAGE_NAME[s]+'</div><h2 id="shT">'+STAGE_NAME[s]+'</h2>'+(d.filter(function(l){return l.stage===s}).map(function(l){return '<div class="row2"><div class="l"><b>'+esc(l.name)+'</b><span>'+esc(l.business+" · "+l.kind+" · "+(l.email||""))+'</span></div><button class="btn line" data-act="lead" data-arg="'+l.id+'">Open</button></div>'}).join("")||"<p>No boxes here.</p>"))},
 lead:function(id){var l=(S.cache.dock||[]).filter(function(x){return String(x.id)===String(id)})[0];if(!l)return;
  sheet('<div class="kicker">Loading dock · '+esc(l.source)+'</div><h2 id="shT">'+esc(l.name)+'</h2><p class="kicker" style="color:var(--on-night-soft)">'+esc(l.business+" · "+l.kind+" · "+(l.email||""))+'</p>'+
   '<h3>History</h3>'+logList(l.history.map(function(h){return [when(h.at),STAGE_NAME[h.stage]+" · "+h.actor+(h.note?" · "+h.note:"")]}))+
   '<h3>Move the box</h3><div class="btns">'+STAGES.map(function(s){return '<button class="btn '+(s===l.stage?"gold":"line")+'" data-act="moveLead" data-arg="'+l.id+':'+s+'"'+(s===l.stage?" disabled":"")+'>'+STAGE_NAME[s]+'</button>'}).join("")+'</div>')},
 moveLead:function(a){var p=a.split(":");POST("/api/leads/"+p[0]+"/stage",{stage:p[1]}).then(function(){toast("Moved to "+STAGE_NAME[p[1]]);return load("dock")}).then(function(){ACT.lead(p[0])}).catch(fail)},
 approve:function(_,b){if(b&&b.classList.contains("dome"))showLabel(b);showInbox()},
 approvals:function(){showInbox()},
 decide:function(a){var p=a.split(":"),id=p[0],dec=p[1],note=($("#apNote")||{}).value||"";
  POST("/api/approvals/"+id+"/decide",{decision:dec,note:note}).then(function(r){toast(r.status==="approved"?"Approved":r.status==="rejected"?"Rejected":"Saved");closeSheet();S.reviewIdx=0;refreshState().then(function(){load(cur)})}).catch(fail)},
 business:function(){showBusiness()},
 case:function(id){showCase(+id)},
 benchScreen:function(b){var d=S.cache.bench||{benches:{}};var j=d.benches[b];if(j)showBench(j);else showNewJob(b)},
 queue:function(){showQueue()},shelf:function(){showShelf()},
 reviewList:function(){go("review")},
 reviewJob:function(id){showReviewJob(+id)},
 reviewApprove:function(id,b){
  if(b&&b.classList.contains("dome")&&touchTap&&!b.classList.contains("armed")){b._txt="Approve";b.firstChild.textContent="Approve · tap again";showLabel(b,4000);return}   // on a touch screen the label shows first, so a stray tap never approves
  POST("/api/jobs/"+id+"/review",{decision:"approve"}).then(function(){toast("Approved in the Review room");S.reviewIdx=0;return load("review")}).catch(fail)},
 reviewBack:function(id,b){if(b&&b.classList.contains("dome"))showLabel(b);sheet('<div class="kicker">Review room</div><h2 id="shT">Send job '+esc(id)+' back</h2><label class="f" for="rbNote">What should change?</label><textarea id="rbNote" placeholder="A short note (it becomes the next job on the same session)"></textarea><div class="btns"><button class="btn gold" data-act="reviewBackSend" data-arg="'+id+'">Send back with this note</button></div>')},
 reviewBackSend:function(id){POST("/api/jobs/"+id+"/review",{decision:"send_back",note:$("#rbNote").value}).then(function(r){toast("Sent back. New job "+(r.new_job||"")+" is in the queue.");closeSheet();load("review")}).catch(fail)},
 launch:function(f){showLauncher(f)},
 launchGo:function(f){POST("/api/launchers/run",{file:f}).then(function(r){toast("Asked. Approval "+r.approval_id+" is in the Review room.");closeSheet();refreshState()}).catch(fail)},
 desktop:function(){showDesktop()},
 crate:function(k){showFiles(k,"")},
 files:function(a){var i=a.indexOf("|");showFiles(a.slice(0,i),a.slice(i+1))},
 file:function(a){var i=a.indexOf("|");openFile(a.slice(0,i),a.slice(i+1))},
 pin:function(){showPin()},
 night:function(){showNight()},
 projects:function(){showProjects()},
 architect:function(){showArchitect()}
};

/* ---------- switches ---------- */
var SW_NOTE={INTAKE:"Lead copies from BOSS HQ and askbrea HQ land on the Loading dock",ALERTS_TO_BREA:"Approvals go to Brea 3; Brea can take voice decisions",NIGHT_BACKUP:"Report on the avatar lane's backup (the one backup to D:)",NIGHT_CLEANUP:"The cleanup REPORT is made (nothing moved)",SUPPORT:"Service bay cases",BENCHES:"Claude Code jobs on up to 3 benches",ARCHITECT:"Brea's brain: talk to her (Sonnet everyday, Opus when you ask) and the planning desk, inside the $40 monthly cap",FILE_ROOM:"Read-only browsing of allow-listed folders",LAUNCHERS:"Approved launchers can run",VAULT:"Encrypted vault",REVIEW:"The Review room: one inbox for everything that needs your tap",MARKETING:"Marketing wing: a week of posts, your tap on each exact version, queued in the Factory",MARKETING_BUFFER:"Hands approved posts to Buffer (sending isn't built yet: OFF means nothing ever leaves)",
 BREA_VOICE:"Talk to Brea by voice: push to talk, and she answers in her own voice (needs ARCHITECT on too)",STATUS_BOARD:"The status board, free pings and your idea pad (no AI, $0)",
 DOOR_BREA3:"Brea 3 can send items into the Review room, and gets your answers back (signed)",DOOR_BOSS_REBUILD:"The BOSS can send items into the Review room, and gets your answers back (signed)",
 DOOR_BREA_EXECUTIVE:"Brea Executive can send items into the Review room, and gets your answers back (signed)",
 SUPPORT_CHAT:"Customers chat with support Brea (one business each; the support page and the app's Support button)",SUPPORT_EMAIL:"Support emails open or update a case and get a reply with the page link",
 WATCHDOG:"Apps report errors, failed requests and slow pages (no customer data); one problem = one case",FALLBACK_ALERTS:"When Brea 3 isn't answering, urgent alerts text and email you directly (once an hour per problem)",
 DESIGN_ROOM:"The design room: specs, website designs, checklists and your idea pad, shown read-only (FILE_ROOM too)",
 BREA_SEES_ALL:"Brea: can read the Review room, status board, calendar and switches (read-only; never approves or changes anything)",
 KEYS_ROOM:"Keys and connections: paste an outside key once (like Buffer's); it's stored locked and only shows Connected. Changes need your PIN"};
function showSwitches(){var sw=(S.state&&S.state.switches)||{};
 sheet('<div class="kicker">'+(MODE==="demo"?"DEMO · pretend switches":"LIVE · every switch starts OFF")+'</div><h2 id="shT">Switches</h2>'+Object.keys(SW_NOTE).map(function(k){var o=sw[k]&&sw[k].on;
  return '<div class="row2"><div class="l"><b>'+k+'</b><span>'+esc(SW_NOTE[k])+'</span></div><button class="sw" role="switch" aria-checked="'+!!o+'" aria-label="'+k+'" data-act="toggle" data-arg="'+k+'"></button></div>'}).join("")+
  '<div class="btns"><button class="btn gold" data-act="keys">Keys and connections</button></div>')}
/* ---------- Keys and connections (KEYS_ROOM): paste once, then only "Connected"; changes need the PIN ---------- */
ACT.keys=function(){GET("/api/keys").then(function(k){
 if(!k.on){sheet('<div class="kicker">Keys and connections</div><h2 id="shT">Switch off</h2><p>Turn <b>KEYS_ROOM</b> on in Switches to paste keys here.</p><div class="btns"><button class="btn line" data-act="switches">Switches</button></div>');return}
 if(!k.ready){sheet('<div class="kicker">Keys and connections</div><h2 id="shT">Not ready yet</h2><p>The page\'s own lock key isn\'t set up yet. Ask Claude Code.</p>');return}
 if(!k.pin_set){sheet('<div class="kicker">Keys and connections</div><h2 id="shT">Choose your PIN</h2><p>6 to 12 digits. You\'ll need it to add, change or remove a key.</p><label class="f" for="kPin1">PIN</label><input id="kPin1" type="password" inputmode="numeric" autocomplete="new-password" maxlength="12"><label class="f" for="kPin2">Again</label><input id="kPin2" type="password" inputmode="numeric" autocomplete="new-password" maxlength="12"><div class="btns"><button class="btn gold" data-act="keysPin">Save my PIN</button></div>');return}
 sheet('<div class="kicker">Keys and connections</div><h2 id="shT">Keys and connections</h2><p class="fine">Paste a key once. It\'s stored locked, and afterwards this page only shows Connected. Nobody, Brea included, can read it back.'+(k.locked?' <b>Changes are locked for 15 minutes after too many wrong PINs.</b>':'')+'</p>'+
  k.slots.map(function(s){return '<div class="row2"><div class="l"><b>'+esc(s.service)+': '+esc(s.name)+'</b><span>'+esc(s.what)+'</span><span>'+(s.connected?'\u2713 Connected '+esc(when(s.set_at)):s.on_railway_for_now?'On Railway for now (move it here)':'Not connected')+'</span></div>'+
   (s.secret?'<button class="btn line small" data-act="keyPaste" data-arg="'+esc(s.name)+'">'+(s.connected?'Replace':'Paste')+'</button>':'')+'</div>'}).join(""))}).catch(fail)};
ACT.keysPin=function(){var a=$("#kPin1").value,b=$("#kPin2").value;if(a!==b){toast("The two PINs don't match.");return}
 POST("/api/keys/pin",{pin:a}).then(function(){toast("PIN saved");ACT.keys()}).catch(fail)};
ACT.keyPaste=function(n){sheet('<div class="kicker">Keys and connections</div><h2 id="shT">'+esc(n)+'</h2><p class="fine">Paste it here only. Never in a chat, a note or a message.</p><label class="f" for="kVal">Key</label><input id="kVal" type="password" autocomplete="off" spellcheck="false"><label class="f" for="kPin">Your PIN</label><input id="kPin" type="password" inputmode="numeric" autocomplete="off" maxlength="12"><div class="btns"><button class="btn gold" data-act="keySave" data-arg="'+esc(n)+'">Save</button><button class="btn line" data-act="keys">Back</button></div>')};
ACT.keySave=function(n){var v=$("#kVal").value,p=$("#kPin").value;
 POST("/api/keys/"+encodeURIComponent(n),{value:v,pin:p}).then(function(){$("#kVal").value="";toast("Connected");ACT.keys()}).catch(fail)};
function askToggle(k){var o=on(k);
 if(MODE==="live"&&!o){sheet('<div class="kicker">LIVE</div><h2 id="shT">Turn '+esc(k)+' on?</h2><p>'+esc(SW_NOTE[k]||"")+'.</p><p class="fine" id="swWhy"></p><div class="btns"><button class="btn gold" data-act="flip" data-arg="'+k+':1">Turn on</button><button class="btn line" data-act="switches">Not now</button></div>');
  if(on("BREA_SEES_ALL"))GET("/api/switches/"+k+"/explain").then(function(r){var p=$("#swWhy");if(p&&r.text)p.textContent=r.text}).catch(function(){});return}
 flip(k,!o)}
["studio","liveList","mktDraft","mktInfo"].forEach(function(k){ACT[k]=function(a,b){if(window.MKT)window.MKT[k](a,b)}});
ACT.flip=function(a){var p=a.split(":");flip(p[0],p[1]==="1")};
function flip(k,v){POST("/api/switches/"+k,{on:v}).then(function(){toast(k+(v?" on":" off"));return refreshState()}).then(function(){if(sheetOn)showSwitches();paint(cur);load(cur)}).catch(fail)}

/* ---------- Main floor stations ---------- */
function showStation(i){var a=(S.state&&S.state.aurora&&S.state.aurora.data)||{},at=S.state&&S.state.aurora?when(S.state.aurora.at):"never";
 var body="";
 if(i===0)body=logList([["Link",S.state&&S.state.agent_online?"online":"offline (15 s with no status)"],["Agent",(S.state&&S.state.agent&&S.state.agent.version)||"—"],["Last status",at]]);
 if(i===1)body=logList([["RAM",a.ram?a.ram.used_gb+" of "+a.ram.total_gb+" GB ("+a.ram.used_pct+"%)":"—"]])+'<h3>Biggest processes</h3>'+logList((a.processes||[]).map(function(p){return [p.rss_mb+" MB",p.name+" (PID "+p.pid+")"]}));
 if(i===2)body=logList((a.vram||[]).map(function(g){return [g.util_pct+"%",g.name+": "+g.used_mb+" of "+g.total_mb+" MB"]}))||"<p>No GPU status.</p>";
 if(i===3)body=logList((a.disks||[]).map(function(d){return [d.drive,d.free_gb+" GB free of "+d.total_gb+" GB"]}))+'<h3>Listening ports</h3>'+logList((a.ports||[]).map(function(p){return [p.ip+":"+p.port,p.name+" (PID "+p.pid+")"]}));
 if(i===4)body='<p>Benches busy: '+(a.benches_running||[]).length+' of 3.</p><div class="btns"><button class="btn line" data-act="go" data-arg="bench">Go to the Workshop</button></div>';
 if(i===5)body=logList([["Avatar",a.avatar&&a.avatar.running?"running":"not running"],["Memory",a.avatar&&a.avatar.private_gb!=null?a.avatar.private_gb+" GB private":"—"]]);
 sheet('<div class="kicker">Main floor · Aurora status · '+esc(at)+'</div><h2 id="shT">'+["Agent link","RAM","VRAM","Disks + ports","Benches","Brea's avatar"][i]+'</h2>'+body)}

/* ---------- Approval desk ---------- */
function inbox(){return on("REVIEW")?GET("/api/review"):Promise.reject(Object.assign(new Error("The Review room's switch (REVIEW) is off."),{status:409}))}
function showInbox(){inbox().then(function(d){S.cache.review=d;
 sheet('<div class="kicker">Review room · one inbox</div><h2 id="shT">'+d.items.length+' waiting</h2>'+d.items.map(function(it){return '<div class="row2"><div class="l"><b>'+esc(it.title)+'</b><span>'+esc((it.from||"factory")+" · "+(it.kind==="job"?"finished job":"item")+(it.status==="waiting_tap"?" · Brea heard yes, waiting for your tap":it.changes_code?" · changes code":"")+" · "+when(it.at))+'</span></div><button class="btn line" data-act="inboxItem" data-arg="'+it.kind+":"+it.id+'">Open</button></div>'}).join("")+
  (d.recent&&d.recent.length?'<h3>Recent</h3>'+logList(d.recent.slice(0,10).map(function(a){return [a.status,a.title+(a.channel?" · "+a.channel:"")+(a.confirmation_text?" · “"+a.confirmation_text+"”":"")]})):""))}).catch(fail)}
ACT.inboxNext=function(){var list=((S.cache.review||{}).items)||[];if(list.length<2){showInbox();return}S.reviewIdx=(S.reviewIdx+1)%list.length;paint("review")};
ACT.inboxItem=function(a){var p=String(a).split(":");if(p[0]==="job")showReviewJob(+p[1]);else showApproval(+p[1])};
ACT.copyLink=function(a){copy(location.origin+a)};
function showApproval(id){inbox().then(function(d){S.cache.review=d;var items=d.items.filter(function(x){return x.kind==="approval"}),i=0;
 items.forEach(function(x,n){if(x.id===id)i=n});var it=items[i],a=it&&it.approval;
 if(!a){sheet('<div class="kicker">Review room</div><h2 id="shT">All clear</h2><div class="voice"><b>Brea:</b> Nothing is waiting for you.</div>');return}
 var draft=a.details&&a.details.draft,drafts=(a.details&&a.details.drafts)||[],rest=Object.assign({},a.details||{});delete rest.draft;delete rest.drafts;delete rest.fingerprint;
 sheet('<div class="kicker">Review room · item '+a.id+' · '+esc(a.kind)+(a.changes_code?" · changes code: needs your tap":"")+(a.from_lane?" · from "+esc(a.from_lane):"")+'</div><h2 id="shT">'+esc(a.title)+'</h2><div class="voice"><b>Brea:</b> '+esc(a.summary)+'</div>'+
  (a.status==="waiting_tap"?'<p class="stamp">Brea heard “'+esc(a.confirmation_text||"yes")+'” · tap to finish</p>':'')+
  (it.explain?'<h3>In plain English</h3><div class="out">'+esc("What it is: "+it.explain.what+"\nWhy it needs you: "+it.explain.why+"\nApprove: "+it.explain.approve+"\n"+it.explain.not_now+"\nReject: "+it.explain.reject)+'</div>':'')+
  (draft?'<h3>The draft</h3><div class="out">'+esc(draft)+'</div>':'')+
  (drafts.length?'<h3>The drafts</h3>'+drafts.map(function(d){return '<details class="drf"><summary>'+esc(d.lane||d.name)+' · '+esc(d.name)+'</summary><div class="out">'+esc(d.text)+'</div>'+(on("FILE_ROOM")?'<div class="btns"><button class="btn line small" data-act="openDraft" data-arg="'+esc(d.path)+'">Open in the file room</button></div>':'')+'</details>'}).join(''):'')+
  (a.details&&a.details.link==="/#marketing"?'<div class="btns"><button class="btn gold" data-act="go" data-arg="marketing">Open the post preview</button></div>':'')+
  '<h3>Read-back</h3><p style="font-family:var(--mono);font-size:13px">'+esc(a.readback)+'</p>'+
  (Object.keys(rest).length?'<h3>Details</h3><div class="out">'+esc(JSON.stringify(rest,null,2))+'</div>':'')+
  (a.kind==="critical"?'<label class="f" for="apNote">Written note (at least 20 characters)</label><textarea id="apNote" placeholder="Why this is OK to do"></textarea>':'')+
  '<div class="btns"><button class="btn gold big" data-act="decide" data-arg="'+a.id+':approve">Approve</button><button class="btn line" data-act="close">Not now</button><button class="btn red" data-act="decide" data-arg="'+a.id+':reject">Reject</button></div>'+
  '<div class="btns">'+(on("ARCHITECT")&&on("BREA_SEES_ALL")?'<button class="btn line small" data-act="askBreaItem" data-arg="'+a.id+'">Ask Brea about this</button>':'')+'<button class="btn line small" data-act="copyLink" data-arg="/r/a'+a.id+'">Copy the link to this item</button>'+(items.length>1?'<button class="btn line small" data-act="openApproval" data-arg="'+items[(i+1)%items.length].id+'">Next waiting ('+(items.length-1)+' more)</button>':'')+'</div>')}).catch(fail)}
ACT.openApproval=function(id){showApproval(+id)};
ACT.askBreaItem=function(id){var it=((S.cache.review||{}).items||[]).filter(function(x){return x.approval&&x.approval.id===+id})[0],t=it?it.approval.title:"";
 showBrea();breaSend("Explain Review room item "+id+(t?" (“"+t+"”)":"")+" for me.",false,+id)};
ACT.openDraft=function(p){openFile("EMPIRE_COMMAND",String(p))};

/* ---------- Service bay ---------- */
function showBusiness(){var d=S.cache.bay||{businesses:[]};
 sheet('<div class="kicker">Service bay · each business kept separate</div><h2 id="shT">Business</h2>'+d.businesses.map(function(b){return '<div class="row2"><div class="l"><b>'+esc(b)+'</b></div><button class="btn '+(b===S.business?"gold":"line")+'" data-act="pickBiz" data-arg="'+esc(b)+'">'+(b===S.business?"Showing":"Show")+'</button></div>'}).join("")+
  '<h3>Open a case</h3><label class="f">Business</label><input id="cBiz" value="'+esc(S.business||"")+'"><label class="f">Platform</label>'+picker("cPlat","Platform",["The BOSS","Brea 3","askbrea.com","Factory"].map(function(x){return {v:x,t:x}}))+'<label class="f">Who reported it</label><input id="cRep" placeholder="owner, staff, client…"><label class="f">What\'s wrong</label><textarea id="cTitle"></textarea><div class="btns"><button class="btn gold" data-act="openCase">Open case</button></div>'+
  '<h3>Safe-fix playbook</h3><p style="font-size:13px">DRAFT · needs Dee\'s review · inactive. Step 2 stays off until Dee activates it.</p>')}
ACT.pickBiz=function(b){S.business=b;closeSheet();load("bay")};
ACT.openCase=function(){POST("/api/support/cases",{business:$("#cBiz").value,platform:$("#cPlat").value,reporter:$("#cRep").value,title:$("#cTitle").value}).then(function(c){S.business=c.business;toast("Case "+c.id+" opened");closeSheet();load("bay")}).catch(fail)};
var STEP4=["investigate","test_copy","plan","approval","build","verify"];
function showCase(id){var c=((S.cache.bay||{}).cases||[]).filter(function(x){return x.id===id})[0];if(!c)return;
 var done=c.steps.filter(function(s){return s.step===4}).map(function(s){return s.stage}),next4=STEP4.filter(function(s){return done.indexOf(s)<0})[0];
 sheet('<div class="kicker">Case '+c.id+' · '+esc(c.business)+' · '+esc(c.platform)+' · '+esc(c.status)+'</div><h2 id="shT">'+esc(c.title)+'</h2><p style="font-size:13px">Reported by '+esc(c.reporter)+' · step '+c.step+' of 4</p>'+
  '<h3>Every step tried</h3>'+logList(c.steps.map(function(s){return [when(s.at),"Step "+s.step+(s.stage?" · "+s.stage:"")+" · "+s.action+(s.result?" → "+s.result:"")]}))+
  (c.status==="closed"?'<h3>Proof</h3><div class="out">'+esc(c.proof)+'</div>':
  '<h3>Next step</h3>'+picker("sStep","Next step",[{v:"1",t:"1. Look and explain"},{v:"2",t:"2. Safe fix from the playbook",n:"draft, off until Dee reviews it"},{v:"3",t:"3. Data change",n:"needs approval"},{v:"4",t:"4. Code change",n:"next: "+(next4||"done").replace("_"," ")}])+'<label class="f">What was done</label><textarea id="sAct"></textarea><label class="f">What happened</label><input id="sRes"><div class="btns"><button class="btn gold" data-act="addStep" data-arg="'+c.id+'">Log this step</button></div>'+
  '<h3>Close with proof</h3><textarea id="sProof" placeholder="What was checked, and how it shows it\'s fixed"></textarea><div class="btns"><button class="btn line" data-act="closeCase" data-arg="'+c.id+'">Close case</button></div>'))}
ACT.addStep=function(id){var step=+$("#sStep").value,c=((S.cache.bay||{}).cases||[]).filter(function(x){return x.id===+id})[0];
 var done=c.steps.filter(function(s){return s.step===4}).map(function(s){return s.stage}),next4=STEP4.filter(function(s){return done.indexOf(s)<0})[0];
 POST("/api/support/cases/"+id+"/steps",{business:S.business,step:step,stage:step===4?next4:"",action:$("#sAct").value,result:$("#sRes").value}).then(function(r){toast(r.approval_id?"Sent to the Approval desk ("+r.approval_id+")":"Step logged");return load("bay")}).then(function(){showCase(+id);refreshState()}).catch(fail)};
ACT.closeCase=function(id){POST("/api/support/cases/"+id+"/close",{business:S.business,proof:$("#sProof").value}).then(function(){toast("Case closed with proof");closeSheet();load("bay")}).catch(fail)};

/* ---------- Workshop ---------- */
var outTimer=null;
function stopOut(){clearInterval(outTimer);outTimer=null;S.openJob=null}
function roots(){var a=(S.state&&S.state.aurora&&S.state.aurora.data)||{},by={};((S.state&&S.state.lanes)||[]).forEach(function(l){by[l.key]=l});
 return (a.file_roots||[]).filter(function(k){return by[k]||k==="EMPIRE_COMMAND"}).map(function(k){return {key:k,name:by[k]?by[k].name:"Empire Command"}})}
function areaOpts(){var ls=(S.state&&S.state.lanes)||[];
 return [{v:"__new",t:"New project…",n:"a fresh, empty folder",g:"Start something"}].concat(
  ls.filter(function(l){return l.kind==="project"}).map(function(l){return {v:l.key,t:l.name,n:l.state!=="open"?"being archived":l.busy?"a job is building here":"project",off:l.state!=="open",g:"Projects"}}),
  ls.filter(function(l){return l.kind!=="project"}).map(function(l){return {v:l.key,t:l.name,n:l.unlocked?(l.busy?"a job is building here":"unlocked"):"locked — needs Dee's OK to unlock",off:!l.unlocked,g:"Lanes on the Desktop"}}))}
function keepDraft(){["jTitle","jPrompt","jArt","jNew"].forEach(function(i){if($("#"+i))S.draft[i]=$("#"+i).value})}
function showNewJob(b){S.draft=S.draft||{};S.draftBench=b||S.draftBench||1;var D=S.draft,ls=(S.state&&S.state.lanes)||[];
 if(!D.area||(D.area!=="__new"&&!ls.some(function(l){return l.key===D.area&&l.unlocked&&l.state!=="archived"})))D.area=(ls.filter(function(l){return l.unlocked&&l.kind!=="project"})[0]||{key:"__new"}).key;
 var a=ls.filter(function(l){return l.key===D.area})[0];
 sheet('<div class="kicker">Workshop · bench '+esc(S.draftBench)+'</div><h2 id="shT">Send a job</h2>'+
  '<label class="f" for="jTitle">Name this job</label><input id="jTitle" maxlength="80" autocomplete="off" placeholder="Leave it blank and it names itself" value="'+esc(D.jTitle||"")+'">'+
  '<label class="f">Where it works</label>'+picker("jLane","Where it works",areaOpts(),D.area)+
  (D.area==="__new"?'<div class="inset"><label class="f" for="jNew">Project name</label><input id="jNew" maxlength="60" autocomplete="off" placeholder="e.g. Holiday gift cards" value="'+esc(D.jNew||"")+'"><div class="btns"><button class="btn gold" data-act="newProject">Make the folder</button></div></div>':'')+
  (a&&a.busy?'<p class="warn" role="status">Another job is building in this area right now.</p>':'')+
  (a&&a.kind==="project"&&a.state==="open"?'<div class="btns"><button class="btn line small" data-act="archive" data-arg="'+esc(a.key)+'">Archive this project</button></div>':'')+
  '<label class="f" for="jPrompt">Prompt</label><textarea id="jPrompt" placeholder="What should the bench do?">'+esc(D.jPrompt||"")+'</textarea><div class="btns"><button class="btn line small" data-act="paste">Paste</button></div>'+
  '<label class="f" for="jArt">The file it must write (its proof)</label><input id="jArt" autocomplete="off" placeholder="e.g. out/result.md" value="'+esc(D.jArt||"")+'">'+
  '<div class="btns"><button class="btn gold big" data-act="sendJob"'+(D.area==="__new"?" disabled":"")+'>Send</button></div><p class="fine">Your own prompts go straight to the queue. No proof file means Unverified, never success. Up to 3 benches; the rest wait.</p>');
 $("#jLane").addEventListener("change",function(){keepDraft();S.draft.area=this.value;showNewJob()})}
ACT.newProject=function(){keepDraft();POST("/api/areas/new",{name:S.draft.jNew||""}).then(function(r){S.draft.area=r.key;S.draft.jNew="";toast("Made "+r.name);return refreshState()}).then(function(){showNewJob()}).catch(fail)};
ACT.archive=function(k){keepDraft();var l=((S.state&&S.state.lanes)||[]).filter(function(x){return x.key===k})[0]||{name:k};
 sheet('<div class="kicker">Workshop · projects</div><h2 id="shT">Archive '+esc(l.name)+'?</h2><p>The folder moves to FACTORY_PROJECTS / _archive. Nothing is deleted. It waits for your approval first.</p><div class="btns"><button class="btn gold" data-act="archiveGo" data-arg="'+esc(k)+'">Ask to archive</button><button class="btn line" data-act="benchForm">Not now</button></div>')};
ACT.benchForm=function(){showNewJob()};
ACT.archiveGo=function(k){POST("/api/areas/"+k+"/archive",{}).then(function(r){toast("Approval "+r.approval_id+" is in the Review room.");S.draft.area=null;closeSheet();refreshState()}).catch(fail)};
ACT.paste=function(){if(!navigator.clipboard||!navigator.clipboard.readText){toast("Paste with your keyboard (Ctrl+V) here.");$("#jPrompt").focus();return}navigator.clipboard.readText().then(function(t){$("#jPrompt").value=t}).catch(function(){toast("Paste with your keyboard (Ctrl+V) here.")})};
ACT.sendJob=function(){keepDraft();POST("/api/jobs",{lane:$("#jLane").value,title:$("#jTitle").value,prompt:$("#jPrompt").value,expected_artifact:$("#jArt").value}).then(function(r){toast((r.title||"Job "+r.job)+" is in the queue."+(r.warning?" "+r.warning:""));S.draft={area:S.draft.area};closeSheet();refreshState();load("bench")}).catch(fail)};
function showBench(j){S.openJob=j.id;S.outAfter=0;
 sheet('<div class="kicker">Workshop · bench '+(j.bench||"–")+' · '+esc(j.status)+'</div><div class="plate">'+esc(j.title)+'</div><h2 id="shT">'+esc(j.lane_name||j.lane)+'</h2><p style="font:12px var(--mono);color:var(--on-night-soft)">Must write: '+esc(j.expected_artifact)+'</p><div class="out" id="jOut"></div>'+
  '<div class="btns"><button class="btn gold big" data-act="copyReport" data-arg="'+j.id+'">Copy report</button></div>'+
  '<div class="btns"><button class="btn line" data-act="ctl" data-arg="'+j.id+':pause">Pause</button><button class="btn line" data-act="ctl" data-arg="'+j.id+':park">Park</button><button class="btn red" data-act="ctl" data-arg="'+j.id+':stop">Stop now</button></div>'+
  '<label class="f" for="jChange">Add a change</label><input id="jChange" placeholder="On a bench, a change becomes a new job"><div class="btns"><button class="btn line" data-act="change" data-arg="'+j.id+'">Add change</button></div>',stopOut);
 pullOut();clearInterval(outTimer);outTimer=setInterval(pullOut,1500)}
function pullOut(){if(!S.openJob)return;var id=S.openJob;GET("/api/jobs/"+id+"/output?after="+S.outAfter).then(function(rows){var o=$("#jOut");if(!o||S.openJob!==id)return;
 rows.forEach(function(r){S.outAfter=Math.max(S.outAfter,r.id);o.textContent+=r.line+"\n"});if(rows.length)o.scrollTop=o.scrollHeight;if(!o.textContent)o.textContent="Waiting for the first line…"}).catch(function(){})}
ACT.copyReport=function(id){GET("/api/jobs/"+id).then(function(j){var text=(j.title||"Job "+j.id)+" · "+(j.lane_name||j.lane)+" · "+j.status+"\n"+(j.verdict||"")+"\n\n"+(j.report||$("#jOut").textContent||"(no report yet)");copy(text)}).catch(fail)};
function copy(text){if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text).then(function(){toast("Copied")},function(){fallbackCopy(text)})}else fallbackCopy(text)}
function fallbackCopy(text){var t=document.createElement("textarea");t.value=text;document.body.appendChild(t);t.select();try{document.execCommand("copy");toast("Report copied")}catch(e){toast("Couldn't copy")}t.remove()}
ACT.ctl=function(a){var p=a.split(":");POST("/api/jobs/"+p[0]+"/control",{action:p[1]}).then(function(){toast({pause:"Pausing after this step",park:"Parked on the shelf",stop:"Stopped",resume:"Back in the queue"}[p[1]]);if(p[1]!=="pause")closeSheet();load("bench")}).catch(fail)};
ACT.change=function(id){POST("/api/jobs/"+id+"/changes",{text:$("#jChange").value}).then(function(r){toast(r.attached_to?"Added to job "+r.attached_to:"Locked on a bench, so it's new job "+r.new_job);$("#jChange").value="";load("bench")}).catch(fail)};
function showQueue(){var d=S.cache.bench||{queue:[],awaiting_approval:[]};
 sheet('<div class="kicker">Workshop</div><h2 id="shT">Queue</h2>'+(d.queue.map(function(j){return '<div class="row2"><div class="l"><b>'+j.position+'. '+esc(j.title)+'</b><span>'+esc((j.lane_name||j.lane)+" · "+j.waiting)+'</span></div><button class="btn red" data-act="ctl" data-arg="'+j.id+':stop">Remove</button></div>'}).join("")||"<p>Nothing waiting for a bench.</p>")+
  (d.awaiting_approval.length?'<h3>Waiting for approval first</h3>'+logList(d.awaiting_approval.map(function(j){return ["job "+j.id,j.title+" ("+j.origin+")"]})):""))}
function showShelf(){var d=S.cache.bench||{shelf:[]};
 sheet('<div class="kicker">Workshop · parked sessions</div><h2 id="shT">Shelf</h2>'+(d.shelf.map(function(j){return '<div class="row2"><div class="l"><b>'+esc(j.title)+'</b><span>'+esc((j.lane_name||j.lane)+" · "+j.status+" · session "+(j.session_id||"?"))+'</span></div><button class="btn gold" data-act="ctl" data-arg="'+j.id+':resume">Resume</button></div>'}).join("")||"<p>Nothing parked.</p>")+sessionsHtml())}
function sessionsHtml(){var c=((S.state&&S.state.aurora&&S.state.aurora.data)||{}).claude||{live:[],saved:[]};
 return '<h3>Claude Code, open now</h3>'+(logList((c.live||[]).map(function(x){return [x.status||"?",(x.name||"(no name)")+(x.lane?" · "+x.lane:"")]})))+'<h3>Saved sessions</h3>'+logList((c.saved||[]).map(function(f){return [String(f.sessions),f.folder]}))+'<p class="fine">Names and status only, never what was said.</p>'}

/* ---------- Review room ---------- */
function showReviewJob(id){var list=(((S.cache.review||{}).items)||[]).filter(function(x){return x.kind==="job"}).map(function(x){return x.job});var j=list.filter(function(x){return x.id===id})[0];if(!j){toast("That job isn't waiting any more.");return}
 sheet('<div class="kicker">Review room · '+esc(j.status)+'</div><div class="plate">'+esc(j.lane_name||j.lane)+'</div><h2 id="shT">'+esc(j.title)+'</h2><p style="font:12px var(--mono)">'+esc(j.verdict||"")+'</p>'+
  '<h3>Report</h3><div class="out">'+esc(j.report||"(no report)")+'</div>'+
  '<h3>Changed files</h3>'+logList((j.changed_files||[]).map(function(f){return ["file",f]}))+
  '<h3>Previews</h3>'+((j.previews||[]).map(function(p){return /^https?:\/\//.test(p)?'<p><a style="color:var(--gold-hi)" href="'+esc(p)+'" target="_blank" rel="noopener noreferrer">'+esc(p)+'</a></p>':'<p>'+esc(p)+'</p>'}).join("")||"<p>none</p>")+
  '<h3>Screenshots</h3>'+logList((j.screenshots||[]).map(function(s){return ["shot",s]}))+
  '<div class="btns"><button class="btn gold big" data-act="reviewApprove" data-arg="'+j.id+'">Approve</button><button class="btn line" data-act="reviewBack" data-arg="'+j.id+'">Send back with a note</button></div>'+
  (list.length>1?'<div class="btns"><button class="btn line" data-act="nextReview">Next in the Review room</button></div>':''))}
ACT.nextReview=function(){ACT.inboxNext()};

/* ---------- Launcher room ---------- */
var LEVER_SCRIPTS={avatar_start:["brea_start.ps1"],avatar_stop:["brea_stop.ps1"],avatar_restart:["brea_stop.ps1","brea_start.ps1"]};
function leverChanged(x,d){var fp=d.fingerprints||{};return (LEVER_SCRIPTS[x.file]||[]).some(function(n){return fp[n]&&fp[n].match===false})}
function leverFacts(x,d){var fp=d.fingerprints||{};
 return '<h3>Fixed command</h3><p style="font:12px var(--mono);word-break:break-all">powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\\BREA_UNREAL\\BreaControl\\'+esc((LEVER_SCRIPTS[x.file]||[]).join(" then "))+'</p>'+
  '<h3>Fingerprints (SHA-256)</h3>'+logList((LEVER_SCRIPTS[x.file]||[]).map(function(n){var f=fp[n]||{};return [f.match===false?"CHANGED":f.match?"match":"not seen",n+" · pinned "+String(f.pinned||"").slice(0,12)+"…"+(f.on_disk&&f.match===false?" · on disk "+String(f.on_disk).slice(0,12)+"…":"")]}))+
  '<p style="font-size:12px;color:var(--on-night-soft)">Results come back in plain words (0 ok, 2 busy, 3 paused, 4 port held, 5–7 failed, 8 blocked by Smart App Control, never retried) with the latest watchdog.log lines.'+(x.file==="avatar_restart"?" Restart: at most once every 15 minutes.":"")+'</p>'}
ACT.approvePins=function(){POST("/api/launchers/pins",{}).then(function(r){toast("Approval "+r.approval_id+" is in the Review room (critical: add a note)");closeSheet();refreshState()}).catch(fail)};
function showLauncher(f){var d=S.cache.launcher||{launchers:[],runs:[]};var x=d.launchers.filter(function(l){return l.file.toLowerCase()===String(f).toLowerCase()})[0]||{file:f,name:f,banned:true,note:"Not on the allow-list."};
 sheet('<div class="kicker">Launcher room</div><h2 id="shT">'+esc(x.name)+'</h2><p style="font:13px var(--mono)">'+esc(x.file)+'</p><div class="voice">'+esc(x.note)+'</div>'+
  (x.kind==="avatar"?leverFacts(x,d):'')+
  (x.banned?'<p class="stamp">'+(/start_factory/i.test(x.file)?"Permanently banned":"Banned")+'</p>':(leverChanged(x,d)?'<div class="btns"><button class="btn gold" data-act="approvePins">Approve the new fingerprint (critical, with a note)</button></div>':'<div class="btns"><button class="btn gold" data-act="launchGo" data-arg="'+esc(x.file)+'">Ask to run (needs approval + your tap)</button></div>'))+
  (d.runs.length?'<h3>Recent runs</h3>'+logList(d.runs.slice(0,8).map(function(r){return [r.status,r.launcher+(r.result?" · "+r.result:"")]})):""))}

/* ---------- Dee's office ---------- */
function showDesktop(){var a=(S.state&&S.state.aurora&&S.state.aurora.data)||{},g=a.git||{},ls=(S.state&&S.state.lanes)||[];
 sheet('<div class="kicker">Dee\'s office · names and status only</div><h2 id="shT">Danielle\'s Desktop</h2>'+ls.map(function(l){var x=g[l.key];return '<div class="row2"><div class="l"><b>'+esc(l.name)+'</b><span>'+esc(x&&x.git?x.branch+" · "+x.ahead+" ahead · "+x.modified+" changed · "+x.untracked+" new":l.kind==="project"?"project":"no git")+'</span></div></div>'}).join("")+'<div class="btns"><button class="btn line" data-act="go" data-arg="storage">Open the File room</button></div>')}

/* ---------- File room ---------- */
function showFiles(root,path){GET("/api/files?root="+encodeURIComponent(root)+"&path="+encodeURIComponent(path)).then(function(d){
 var up=path.indexOf("/")>=0?path.slice(0,path.lastIndexOf("/")):"";
 sheet('<div class="kicker">File room · read-only · names first</div><h2 id="shT">'+esc(root)+(path?" / "+esc(path):"")+'</h2>'+(path?'<div class="btns"><button class="btn line" data-act="files" data-arg="'+esc(root)+'|'+esc(up)+'">← Up</button></div>':'')+
  d.entries.map(function(e){var p=(path?path+"/":"")+e.name;return '<div class="row2"><div class="l"><b>'+(e.dir?"📁 ":"")+esc(e.name)+'</b><span>'+(e.dir?"folder":Math.max(1,Math.round((e.size||0)/1024))+" KB")+'</span></div><button class="btn line" data-act="'+(e.dir?"files":"file")+'" data-arg="'+esc(root)+'|'+esc(p)+'">'+(e.dir?"Open":"Show")+'</button></div>'}).join("")+
  '<p style="font-size:12px;color:var(--on-night-soft)">Never shown: .env, keys, tokens, secrets, credentials, sign-in and setup-link files.</p>')}).catch(fail)}
function openFile(root,path){GET("/api/files/get?root="+encodeURIComponent(root)+"&path="+encodeURIComponent(path)).then(function(d){
 var text;try{text=decodeURIComponent(escape(atob(d.data)))}catch(e){text="(not a text file: "+d.size+" bytes)"}
 sheet('<div class="kicker">File room · '+esc(root)+'</div><h2 id="shT">'+esc(path)+'</h2><div class="out">'+esc(text.slice(0,200000))+'</div><div class="btns"><button class="btn line" data-act="files" data-arg="'+esc(root)+'|'+esc(path.indexOf("/")>=0?path.slice(0,path.lastIndexOf("/")):"")+'">← Back to the folder</button>'+(on("ARCHITECT")?'<button class="btn gold" data-act="toArchitect">Hand to the Architect</button>':'')+'</div>');S.lastFile=text}).catch(fail)}
ACT.toArchitect=function(){showArchitect(S.lastFile)};

/* ---------- The Vault: client-side encryption only ---------- */
var VAULT={open:false,material:null,timer:null,items:[]};
var ITER=600000;
function b64(buf){var s="",b=new Uint8Array(buf);for(var i=0;i<b.length;i++)s+=String.fromCharCode(b[i]);return btoa(s)}
function unb64(s){var r=atob(s),b=new Uint8Array(r.length);for(var i=0;i<r.length;i++)b[i]=r.charCodeAt(i);return b}
function deriveKey(material,salt){var enc=new TextEncoder();return crypto.subtle.importKey("raw",enc.encode(material),"PBKDF2",false,["deriveKey"]).then(function(base){
 return crypto.subtle.deriveKey({name:"PBKDF2",salt:salt,iterations:ITER,hash:"SHA-256"},base,{name:"AES-GCM",length:256},false,["encrypt","decrypt"])})}
function seal(material,obj){var salt=crypto.getRandomValues(new Uint8Array(16)),iv=crypto.getRandomValues(new Uint8Array(12));
 return deriveKey(material,salt).then(function(k){return crypto.subtle.encrypt({name:"AES-GCM",iv:iv},k,new TextEncoder().encode(JSON.stringify(obj)))}).then(function(ct){
  return {v:1,kdf:"PBKDF2-SHA256",iter:ITER,salt:b64(salt),iv:b64(iv),ct:b64(ct)}})}
function unseal(material,env){return deriveKey(material,unb64(env.salt)).then(function(k){return crypto.subtle.decrypt({name:"AES-GCM",iv:unb64(env.iv)},k,unb64(env.ct))}).then(function(pt){return JSON.parse(new TextDecoder().decode(pt))})}
function showPin(){
 if(!window.crypto||!crypto.subtle){toast("This browser can't do the vault's encryption here.");return}
 if(VAULT.open){showVault();return}
 var pin="";
 sheet('<div class="kicker">The Vault · encrypted on this device · server keeps ciphertext only</div><h2 id="shT">PIN + passphrase</h2><div class="pin" id="pinDots"><i></i><i></i><i></i><i></i><i></i><i></i></div><div class="pad">'+[1,2,3,4,5,6,7,8,9,"⌫",0,"✓"].map(function(k){return '<button data-k="'+k+'" aria-label="'+(k==="⌫"?"Delete":k==="✓"?"Done":k)+'">'+k+'</button>'}).join("")+'</div><label class="f" for="vPass">Passphrase</label><input id="vPass" type="password" autocomplete="off"><div class="btns"><button class="btn gold" id="vOpen">Open the vault</button></div><p class="kicker" id="vMsg" style="color:var(--on-night-soft)"></p>');
 $(".pad").onclick=function(e){var b=e.target.closest("button");if(!b)return;var k=b.getAttribute("data-k");if(k==="⌫")pin=pin.slice(0,-1);else if(k!=="✓"&&pin.length<6)pin+=k;$$("#pinDots i").forEach(function(d,i){d.className=i<pin.length?"f":""});if(k==="✓")$("#vPass").focus()};
 $("#vOpen").onclick=function(){var pass=$("#vPass").value;if(pin.length<4||pass.length<8){$("#vMsg").textContent="At least 4 digits and a passphrase of 8+ characters.";return}
  var material=pin+"\u0000"+pass;$("#vMsg").textContent="Opening… (a strong key takes a moment)";
  GET("/api/vault").then(function(items){if(!items.length)return [];return unseal(material,items[0].envelope).then(function(){return Promise.all(items.map(function(it){return unseal(material,it.envelope).then(function(o){return {id:it.id,label:o.label,secret:o.secret}})}))})}).then(function(dec){
   VAULT.open=true;VAULT.material=material;VAULT.items=dec;pin="";els.vault.classList.add("vault-open");armVault();showVault()}).catch(function(e){if(e&&e.switchOff)return fail(e);$("#vMsg").textContent="Not that one. Nothing opened."})}}
function armVault(){clearTimeout(VAULT.timer);VAULT.timer=setTimeout(lockVault,30000)}
function lockVault(){clearTimeout(VAULT.timer);VAULT.open=false;VAULT.material=null;VAULT.items=[];els.vault.classList.remove("vault-open");var e=$("#vaultEntries");if(e){e.innerHTML="";e.style.opacity=0}if(sheetOn&&$("#vaultBox"))closeSheet()}
function showVault(){armVault();var e=$("#vaultEntries");if(e){e.style.opacity=1;e.innerHTML='<div class="'+fs(.7)+';font-family:var(--title);font-weight:600;letter-spacing:.2em;color:var(--gold-ink)">VAULT · OPEN</div><div class="'+fs(.45,8)+';font-family:var(--mono);color:var(--soft)">'+VAULT.items.length+' items · hides in 30 s</div>'}
 sheet('<div id="vaultBox"><div class="kicker">The Vault · hides itself 30 s after you open it</div><h2 id="shT">'+VAULT.items.length+' items</h2>'+VAULT.items.map(function(it){return '<div class="row2"><div class="l"><b>'+esc(it.label)+'</b><div class="secret">'+esc(it.secret)+'</div></div><button class="btn red" data-act="vaultDel" data-arg="'+it.id+'">Delete</button></div>'}).join("")+
  '<h3>Add</h3><label class="f" for="vLabel">Name</label><input id="vLabel" autocomplete="off"><label class="f" for="vSecret">Secret</label><input id="vSecret" type="password" autocomplete="off"><div class="btns"><button class="btn gold" data-act="vaultAdd">Encrypt and save</button><button class="btn line" data-act="vaultLock">Lock now</button></div></div>',function(){})}
ACT.vaultAdd=function(){var label=$("#vLabel").value.trim(),secret=$("#vSecret").value;if(!label||!secret){toast("Name and secret, please.");return}
 seal(VAULT.material,{label:label,secret:secret}).then(function(env){return api("POST","/api/vault",{envelope:env}).then(function(r){VAULT.items.push({id:r.id,label:label,secret:secret});toast("Saved (encrypted)");showVault()})}).catch(fail)};
ACT.vaultDel=function(id){api("DELETE","/api/vault/"+id).then(function(){VAULT.items=VAULT.items.filter(function(x){return String(x.id)!==String(id)});showVault()}).catch(fail)};
ACT.vaultLock=function(){lockVault();closeSheet()};

/* ---------- Night shift, Projects, Architect ---------- */
function showNight(){GET("/api/night").then(function(d){var w=d.watch||{};
 sheet('<div class="kicker">Night shift · scripts on the Aurora (registered by Dee)</div><h2 id="shT">Overnight</h2><div class="row2"><div class="l"><b>NIGHT_BACKUP</b><span>Report on the avatar lane\'s backup (the one backup to D:)</span></div><button class="sw" role="switch" aria-checked="'+!!d.backup_on+'" data-act="toggle" data-arg="NIGHT_BACKUP"></button></div><div class="row2"><div class="l"><b>NIGHT_CLEANUP</b><span>Cleanup REPORT only; moves need approval</span></div><button class="sw" role="switch" aria-checked="'+!!d.cleanup_on+'" data-act="toggle" data-arg="NIGHT_CLEANUP"></button></div>'+
  (d.backup_report?'<h3>Backup (avatar lane, read-only)</h3>'+logList([["last run",d.backup_report.last_run||"not yet"],["result",String(d.backup_report.result)],["copied",d.backup_report.summary||"—"],["errors",(d.backup_report.errors||[]).join("; ")||"none"],["D: free",d.backup_report.d_free_gb!=null?d.backup_report.d_free_gb+" GB":"drive not plugged in"]]):'')+
  '<h3>Morning summary</h3><div class="out">'+esc(d.summary||"No summary yet.")+'</div>'+(d.cleanup_report?'<h3>Cleanup report</h3><div class="out">'+esc(d.cleanup_report)+'</div>':'')+
  '<h3>Watch</h3>'+logList(Object.keys(w).map(function(k){return [k,String(w[k])]}))+'<p style="font-size:12px;color:var(--on-night-soft)">Quiet-hour avatar restart rule: DRAFTED, inactive.</p>'+
  '<div class="btns"><button class="btn line" data-act="briefing">Today\'s factory summary for Brea</button></div>')}).catch(fail)}
ACT.briefing=function(){GET("/api/briefing").then(function(b){sheet('<div class="kicker">For Brea\'s morning and evening briefings · '+(b.on?"ALERTS_TO_BREA on":"ALERTS_TO_BREA OFF: preview only")+'</div><h2 id="shT">Factory daily summary</h2>'+logList(b.summary.lines.map(function(l,i){return [String(i+1),l]}))+'<p style="font-size:12px;color:var(--on-night-soft)">Levels: URGENT pings Dee right away (system down, backup failed). NEEDS YOU = quiet attention item + next briefing. FYI = briefing only.</p>')}).catch(fail)};
function showProjects(){GET("/api/projects").then(function(ls){
 sheet('<div class="kicker">Projects · gold = proven live · outline = built, not yet tested</div><h2 id="shT">Every lane</h2>'+ls.map(function(l){return '<div style="padding:10px 0;border-bottom:1px solid rgba(198,162,88,.14)"><b>'+esc(l.name)+'</b> <span style="font:12px var(--mono);color:var(--on-night-soft)">'+esc(l.goal||"no goal yet")+'</span><div class="mbar"><i class="built" style="width:'+l.progress_built+'%"></i><i class="live" style="width:'+l.progress_live+'%"></i></div><div style="font:11px var(--mono);color:var(--on-night-soft);margin-top:4px">'+l.progress_live+'% live · '+l.progress_built+'% built <button class="btn line" style="min-height:30px;padding:4px 10px;font-size:12px;margin-left:8px" data-act="editProject" data-arg="'+l.key+'">Edit</button></div></div>'}).join(""))}).catch(fail)}
ACT.editProject=function(k){GET("/api/projects").then(function(ls){var l=ls.filter(function(x){return x.key===k})[0];
 sheet('<div class="kicker">Projects</div><h2 id="shT">'+esc(l.name)+'</h2><label class="f">Goal</label><input id="pGoal" value="'+esc(l.goal)+'"><label class="f">Proven live (%)</label><input id="pLive" type="number" min="0" max="100" value="'+l.progress_live+'"><label class="f">Built (%)</label><input id="pBuilt" type="number" min="0" max="100" value="'+l.progress_built+'"><div class="btns"><button class="btn gold" data-act="saveProject" data-arg="'+k+'">Save</button></div>')})};
ACT.saveProject=function(k){POST("/api/projects/"+k,{goal:$("#pGoal").value,progress_live:+$("#pLive").value,progress_built:+$("#pBuilt").value}).then(function(){toast("Saved");load("projects");showProjects()}).catch(fail)};
function showArchitect(spec){GET("/api/architect").then(function(d){
 sheet('<div class="kicker">Architect · plans jobs, never builds · '+esc(d.model)+'</div><h2 id="shT">'+(d.on?"Planning desk":"Switch off")+'</h2><p style="font:13px var(--mono)">Monthly cap $'+Number(d.cap_usd).toFixed(2)+' · spent $'+Number(d.spent_usd).toFixed(2)+(Number(d.cap_usd)<=0?" · cap $0 = no calls":"")+'</p>'+
  '<label class="f" for="aSpec">Spec (pick an EMPIRE_COMMAND doc in the File room, or paste)</label><textarea id="aSpec">'+esc(spec||"")+'</textarea><div class="btns"><button class="btn gold" data-act="plan"'+(d.on?"":" disabled")+'>Turn into jobs (each waits for approval)</button></div>'+
  '<label class="f" for="aCap">Hard monthly cap (USD)</label><input id="aCap" type="number" min="0" step="1" value="'+Number(d.cap_usd)+'"><div class="btns"><button class="btn line" data-act="saveCap">Save cap</button></div>')}).catch(fail)}
ACT.plan=function(){POST("/api/architect/plan",{spec:$("#aSpec").value}).then(function(r){toast(r.jobs.length+" jobs waiting for approval · $"+r.usd);closeSheet();refreshState()}).catch(fail)};
ACT.saveCap=function(){POST("/api/architect/cap",{usd:+$("#aCap").value}).then(function(){toast("Cap saved");load("architect")}).catch(fail)};

ACT.offSign=function(k){var sw=k==="night"?["NIGHT_BACKUP","NIGHT_CLEANUP"]:[R[k].sw];
 sheet('<div class="kicker">'+esc(R[k].n)+'</div><h2 id="shT">Switch off</h2><p>This room is here to look at, but it does nothing while its switch is off.</p>'+sw.map(function(x){return '<div class="row2"><div class="l"><b>'+esc(x)+'</b><span>'+esc(SW_NOTE[x]||"")+'</span></div><button class="sw" role="switch" aria-checked="'+on(x)+'" aria-label="'+x+'" data-act="toggle" data-arg="'+x+'"></button></div>'}).join(""))};

/* ---------- Brea's bubble: her idle loop, and a chat with the factory's brain (the architect) as Brea ---------- */
var BREA={log:[],busy:false};
(function(){var b=$("#brea");if(!b)return;
 if(!REDUCE){var v=document.createElement("video");v.muted=true;v.loop=true;v.playsInline=true;v.setAttribute("muted","");v.setAttribute("playsinline","");v.setAttribute("aria-hidden","true");v.poster="brea/brea-still.webp";v.preload="auto";
  [["webm","video/webm"],["mp4","video/mp4"]].forEach(function(x){var s=document.createElement("source");s.src="brea/brea-idle."+x[0];s.type=x[1];v.appendChild(s)});
  $(".face",b).appendChild(v);var play=function(){if(document.hidden)v.pause();else{var p=v.play();if(p&&p.catch)p.catch(function(){})}};
  document.addEventListener("visibilitychange",play);play()}
 b.onclick=function(){showBrea()};
})();
function voiceReady(){return on("BREA_VOICE")&&on("ARCHITECT")&&MODE==="live"&&!!window.BREA_VOICE}
function breaCtx(){var t=sheetOn&&$("#shT")?$("#shT").textContent:"";return {room:cur||"",name:(R[cur]&&R[cur].n)||"",panel:t==="Brea"?"":t}}
function showBrea(full){BREA.full=!!full;if(!(sheetOn&&$("#bChat")))BREA.ctx=breaCtx();
 sheet('<div class="breahead"><span class="face small"><img src="brea/brea-still.webp" alt=""></span><div><div class="kicker">'+(full?"Dee's office":"In the factory")+'</div><h2 id="shT">Brea</h2></div><span class="pill static" id="bModel">'+(BREA.deep?"Opus · thinking deeper":"Sonnet · everyday")+'</span></div><div class="chat'+(full?" full":"")+'" id="bChat" aria-live="polite"></div>'+
  '<div class="say"><input id="bMsg" maxlength="4000" autocomplete="off" placeholder="Ask Brea" aria-label="Ask Brea"><button class="btn line mic" id="bMic" aria-label="Hold to talk to Brea" title="Hold to talk"><svg viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg></button><button class="btn gold" data-act="breaSay">Send</button></div>'+
  '<p class="fine">'+(voiceReady()?"Hold the mic and talk; let go when you're done. ":"Voice is off (BREA_VOICE). ")+'Say “think it through properly” for deeper talk. Anything I make waits in the Review room for your tap.</p>'+
  '<div class="btns"><button class="btn line small" data-act="ideas">Idea pad</button>'+(full?'':'<button class="btn line small" data-act="breaOffice">Full page</button>')+'<button class="btn line small" data-act="breaSpend">This month\'s spend</button>'+(on("BREA_SEES_ALL")?'<button class="btn line small" data-act="breaGaps">Brea\'s gaps</button><button class="btn line small" data-act="breaKnows">What Brea knows</button>':'')+'</div>',function(){if(window.BREA_VOICE)window.BREA_VOICE.stopAll()});
 $("#sheet").classList.toggle("wide",!!full);
 if(!BREA.log.length)BREA.log.push({role:"assistant",text:"Hey Danny. What are we working on?"});drawBrea();
 $("#bMsg").addEventListener("keydown",function(e){if(e.key==="Enter")ACT.breaSay()});
 var mic=$("#bMic"),down=function(e){e.preventDefault();if(!voiceReady()){toast(MODE!=="live"?"Voice works in LIVE only.":"Voice is off: turn on BREA_VOICE and ARCHITECT.");return}
   if(BREA.busy||BREA.listening)return;window.BREA_VOICE.stopAll();BREA.listening=true;BREA.heard="";mic.classList.add("on");drawBrea();
   window.BREA_VOICE.listen({heard:function(t){BREA.heard=t;drawBrea()},final:function(t){BREA.listening=false;mic.classList.remove("on");BREA.heard="";drawBrea();if(t&&t.trim())breaSend(t.trim(),true)},
    error:function(m){BREA.listening=false;mic.classList.remove("on");BREA.heard="";drawBrea();toast(m)}})},
  up=function(){if(BREA.listening&&window.BREA_VOICE)window.BREA_VOICE.finish()};
 mic.addEventListener("pointerdown",down);mic.addEventListener("pointerup",up);mic.addEventListener("pointerleave",up);mic.addEventListener("pointercancel",up);
 mic.addEventListener("keydown",function(e){if((e.key===" "||e.key==="Enter")&&!e.repeat)down(e)});mic.addEventListener("keyup",function(e){if(e.key===" "||e.key==="Enter")up()});
 if(!full)setTimeout(function(){if($("#bMsg"))$("#bMsg").focus()},80)}
function drawBrea(){var c=$("#bChat");if(!c)return;
 c.innerHTML=BREA.log.map(function(m){return '<div class="msg '+(m.role==="user"?"me":"her")+'">'+esc(m.shown!=null?m.shown:m.text)+(m.offers&&m.offers.length?'<div class="btns">'+(m.offers.indexOf("approvals")>=0?'<button class="btn gold small" data-act="go" data-arg="review">Open the Review room</button>':'')+(m.offers.indexOf("summary")>=0?'<button class="btn line small" data-act="briefing">Show today\'s summary</button>':'')+'</div>':'')+(m.items&&m.items.length?'<div class="btns">'+m.items.map(function(id){return '<a class="btn line small" href="/r/a'+id+'">Review item '+id+'</a>'}).join("")+'</div>':'')+'</div>'}).join("")+
  (BREA.listening?'<div class="msg me live">'+esc(BREA.heard||"Listening…")+'</div>':'')+(BREA.busy?'<div class="msg her">…</div>':'');
 var mb=$("#bModel");if(mb)mb.textContent=BREA.deep?"Opus · thinking deeper":"Sonnet · everyday";
 c.scrollTop=c.scrollHeight}
function breaSend(t,spoken,item){if(BREA.busy)return;var hist=BREA.log.slice(-12).map(function(m){return {role:m.role,text:m.text}});
 BREA.log.push({role:"user",text:t});BREA.busy=true;drawBrea();
 POST("/api/brea/chat",{message:t,history:hist,deep:!!BREA.deep,voice:!!spoken,item:item||null,screen:BREA.ctx||breaCtx()}).then(function(r){BREA.busy=false;BREA.deep=!!r.deep;
  var m={role:"assistant",text:r.reply,offers:r.offers||[],items:r.review_items||[]};BREA.log.push(m);
  if(spoken&&!r.off&&!r.capped&&voiceReady()){m.shown="";drawBrea();window.BREA_VOICE.say(r.reply,function(sofar){m.shown=sofar;drawBrea()},function(){m.shown=null;drawBrea()},function(msg){m.shown=null;drawBrea();toast(msg)})}
  else drawBrea()}).catch(function(e){BREA.busy=false;drawBrea();fail(e)})}
ACT.breaSay=function(){var i=$("#bMsg"),t=i.value.trim();if(!t||BREA.busy)return;i.value="";breaSend(t,false)};
ACT.breaOffice=function(){showBrea(true)};
ACT.breaKnows=function(){GET("/api/brea/knows").then(function(r){var k=r.knows;
 sheet('<div class="kicker">Brea · read-only</div><h2 id="shT">What Brea already knows</h2><p class="fine">Built by the Factory from its own records (no AI). She reads it at the start of every chat'+(k?' · built '+esc(when(k.built_at))+' ('+esc(k.reason)+')':'')+'.</p>'+
  (k?'<div class="out">'+esc(k.text)+'</div>':'<div class="voice"><b>Brea:</b> Not built yet.</div>')+
  '<div class="btns"><button class="btn gold small" data-act="breaKnowsNow">Rebuild it now</button></div>')}).catch(fail)};
ACT.breaKnowsNow=function(){POST("/api/brea/knows/refresh",{}).then(function(){toast("Rebuilt");ACT.breaKnows()}).catch(fail)};
ACT.askBreaHere=function(){BREA.ctx=breaCtx();showBrea()};
ACT.breaGaps=function(){GET("/api/brea/gaps").then(function(r){
 sheet('<div class="kicker">Brea · read-only</div><h2 id="shT">Brea\'s gaps</h2><p class="fine">What you asked Brea about that she couldn\'t see, and why. She never guesses instead.</p>'+
  (r.gaps.length?r.gaps.map(function(g){return '<div class="row2"><div class="l"><b>'+esc(g.what)+'</b><span>'+esc(when(g.at)+" · "+g.why)+'</span></div></div>'}).join(""):'<div class="voice"><b>Brea:</b> No gaps so far.</div>'))}).catch(fail)};
function designList(kind){var d=S.cache.design||{specs:[],designs:[]},list=d[kind]||[],by={};
 list.forEach(function(x){(by[x.lane_name]=by[x.lane_name]||[]).push(x)});
 sheet('<div class="kicker">Design room · read-only</div><h2 id="shT">'+(kind==="specs"?"Specs for every build":"Website designs and mock-ups")+'</h2>'+(d.note?'<p>'+esc(d.note)+'</p>':'')+
  (Object.keys(by).map(function(l){return '<h3>'+esc(l)+'</h3>'+by[l].map(function(x){return '<div class="row2"><div class="l"><b>'+esc(x.path.split("/").pop())+'</b><span>'+esc(x.path)+(x.mtime?" · "+when(new Date(x.mtime*1000).toISOString()):"")+'</span></div><button class="btn line" data-act="file" data-arg="'+esc(x.lane+"|"+x.path)+'">Open</button></div>'}).join("")}).join("")||(d.note?"":'<p>Nothing found yet.</p>'))+
  '<p class="fine">This room only shows. Speccing stays in your Claude chats; nothing here changes a lane.</p>')}
ACT.designSpecs=function(){designList("specs")};
ACT.designScreens=function(){designList("designs")};
/* ---------- Support (Stage 5): problems the watchdog grouped, and the contacts on file ---------- */
ACT.problems=function(){GET("/api/problems").then(function(ps){
 sheet('<div class="kicker">Service bay · catch it early</div><h2 id="shT">Problems</h2><p class="fine">One problem = one case, counted across businesses. No customer data is kept.</p>'+
  (ps.length?ps.map(function(p){return '<div class="row2"><div class="l"><b>'+esc(p.app+" · "+p.error_type+" on "+p.route)+'</b><span>'+esc(p.status+" · "+p.businesses+" businesses · "+p.reports+" reports · last "+when(p.last_seen)+(p.fixed_version?" · fixed in "+p.fixed_version:""))+'</span></div>'+(p.status==="open"?'<button class="btn line" data-act="problemFixed" data-arg="'+p.id+'">Mark fixed</button>':'')+'</div>'}).join(""):'<p>No problems reported.</p>'))}).catch(fail)};
ACT.problemFixed=function(id){sheet('<div class="kicker">Problem '+esc(id)+'</div><h2 id="shT">Which version has the fix?</h2><label class="f" for="pfV">Version</label><input id="pfV" placeholder="e.g. abc1234"><div class="btns"><button class="btn gold" data-act="problemFixedGo" data-arg="'+esc(id)+'">Close it and tell the customers</button></div>')};
ACT.problemFixedGo=function(id){POST("/api/problems/"+id+"/fixed",{version:$("#pfV").value}).then(function(r){toast("Closed. "+r.told+" customer(s) told.");ACT.problems()}).catch(fail)};
ACT.contacts=function(){GET("/api/support/contacts").then(function(cs){
 sheet('<div class="kicker">Service bay · support sign-in</div><h2 id="shT">Contacts on file</h2><p class="fine">One-time codes go only to these. A business with no contact here can still use the app’s Support button.</p>'+
  cs.map(function(c){return '<div class="row2"><div class="l"><b>'+esc(c.business)+'</b><span>'+esc(c.app+" · "+c.owner_name+" · "+(c.email||"")+" "+(c.phone||""))+'</span></div></div>'}).join("")+
  '<h3>Add or change one</h3><label class="f" for="scB">Business</label><input id="scB"><label class="f" for="scA">App (boss, brea3, brea_executive, site)</label><input id="scA" value="boss"><label class="f" for="scN">Owner’s name</label><input id="scN"><label class="f" for="scE">Email</label><input id="scE"><label class="f" for="scP">Phone</label><input id="scP"><div class="btns"><button class="btn gold" data-act="contactSave">Save</button></div>')}).catch(fail)};
ACT.contactSave=function(){POST("/api/support/contacts",{business:$("#scB").value,app:$("#scA").value,owner_name:$("#scN").value,email:$("#scE").value,phone:$("#scP").value}).then(function(){toast("Saved");ACT.contacts()}).catch(fail)};
ACT.calendar=function(){if(window.BOARD)window.BOARD.open("calendar")};
ACT.statusBoard=function(){if(window.BOARD)window.BOARD.open("status")};
ACT.commandRoom=function(){if(window.BOARD)window.BOARD.open("command")};
ACT.breaSpend=function(){GET("/api/brea/spend").then(function(d){var k=d.by_kind||{},names={talk:"Everyday talk (Sonnet)",deep:"Deeper talk (Opus)",listen:"Listening (Deepgram)",voice:"Her voice (Fish)",plan:"Planning desk",support:"Support chats"};
 sheet('<div class="kicker">This month · one cap</div><h2 id="shT">$'+Number(d.spent_usd).toFixed(2)+' of $'+Number(d.cap_usd).toFixed(0)+'</h2><p>Your talk can use up to $'+Number(d.talk_limit_usd).toFixed(0)+'; $'+Number(d.support_reserve_usd).toFixed(0)+' is kept for support. I warn you once at 80%. At the cap I stop paid calls; the board, pings and your idea pad keep working.</p>'+
  logList(Object.keys(names).map(function(x){return [names[x],"$"+Number(k[x]||0).toFixed(2)]}))+'<p class="fine">Brain '+(d.brain_on?"on":"off")+' · voice '+(d.voice_on?"on":"off")+' · '+esc(d.everyday_model)+' everyday, '+esc(d.deep_model)+' when you ask.</p><div class="btns"><button class="btn line" data-act="breaBack">Back to Brea</button></div>')}).catch(fail)};
ACT.breaBack=function(){showBrea(BREA.full)};

/* ---------- the free idea pad: saved instantly, no AI, searchable ---------- */
function showIdeas(q){if(!on("STATUS_BOARD")){sheet('<div class="kicker">Idea pad</div><h2 id="shT">Switch off</h2><p>Your idea pad lives with the status board. Turn on STATUS_BOARD (free, no AI) to use it.</p>');return}
 GET("/api/ideas"+(q?"?q="+encodeURIComponent(q):"")).then(function(list){
 sheet('<div class="kicker">Idea pad · free · saved instantly</div><h2 id="shT">Ideas</h2><label class="f" for="iNew">A new idea (type, or use your phone\'s own dictation mic)</label><textarea id="iNew" maxlength="8000" placeholder="What\'s the idea?"></textarea>'+
  '<div class="btns"><button class="btn gold" data-act="ideaSave">Save</button></div><label class="f" for="iQ">Search</label><div class="say"><input id="iQ" value="'+esc(q||"")+'" placeholder="Search your ideas"><button class="btn line" data-act="ideaFind">Find</button></div>'+
  (list.length?list.map(function(i){return '<div class="row2"><div class="l"><b>'+esc(i.text)+'</b><span>'+when(i.created_at)+(i.source==="dictated"?" · dictated":"")+(i.handed_at?" · handed to Brea":"")+'</span></div><div class="btns"><button class="btn line small" data-act="ideaCopy" data-arg="'+i.id+'">Copy</button><button class="btn line small" data-act="ideaHand" data-arg="'+i.id+'">Hand to Brea</button></div></div>'}).join(""):'<p>'+(q?"Nothing matches.":"No ideas yet.")+'</p>'));
 S.ideas=list;$("#iQ").addEventListener("keydown",function(e){if(e.key==="Enter")ACT.ideaFind()})}).catch(fail)}
ACT.ideas=function(){showIdeas("")};
ACT.ideaSave=function(){var t=$("#iNew").value.trim();if(!t)return;POST("/api/ideas",{text:t,source:"typed"}).then(function(){toast("Saved");showIdeas("")}).catch(fail)};
ACT.ideaFind=function(){showIdeas($("#iQ").value.trim())};
ACT.ideaCopy=function(id){var i=(S.ideas||[]).filter(function(x){return String(x.id)===String(id)})[0];if(i)copy(i.text)};
ACT.ideaHand=function(id){var i=(S.ideas||[]).filter(function(x){return String(x.id)===String(id)})[0];if(!i)return;
 POST("/api/ideas/"+id+"/handed",{}).catch(function(){});showBrea(BREA.full);$("#bMsg").value="Brea, look at this one: "+i.text;$("#bMsg").focus()};

/* ---------- sign-in (LIVE) ---------- */
var signing=false;
function signIn(){if(signing)return;signing=true;
 sheet('<div class="kicker">LIVE · owner only</div><h2 id="shT">Sign in</h2><label class="f" for="pw">Password</label><input id="pw" type="password" autocomplete="current-password"><div class="btns"><button class="btn gold" id="pwGo">Sign in</button><button class="btn line" data-act="setMode" data-arg="demo">Show DEMO instead</button></div>',function(){signing=false});
 var go_=function(){POST("/api/login",{password:$("#pw").value}).then(function(){signing=false;closeSheet();start()}).catch(function(e){toast(e.message||"That's not it.")})};
 $("#pwGo").onclick=go_;$("#pw").addEventListener("keydown",function(e){if(e.key==="Enter")go_()});setTimeout(function(){$("#pw").focus()},60)}

/* ---------- list view ---------- */
var listOn=false;
function listItems(){
 var out=[],a=(S.state&&S.state.aurora&&S.state.aurora.data)||{};
 var add=function(room,b,s,act,arg){out.push({room:room,b:b,s:s,act:act,arg:arg})};
 add("floor","Agent link",S.state&&S.state.agent_online?"online":"offline","station",0);
 add("floor","RAM",a.ram?a.ram.used_pct+"% used":"no status","station",1);
 add("floor","Disks",(a.disks||[]).map(function(d){return d.drive+" "+d.free_gb+" GB free"}).join(" · "),"station",3);
 (S.cache.dock||[]).forEach(function(l){add("dock",l.name,STAGE_NAME[l.stage]+" · "+l.business,"lead",l.id)});
 ((S.cache.bay||{}).cases||[]).forEach(function(c){add("bay","Case "+c.id+": "+c.title,c.business+" · step "+c.step+" · "+c.status,"case",c.id)});
 var b=S.cache.bench;if(b){[1,2,3].forEach(function(n){var j=b.benches[n];add("bench","Bench "+n,j?j.title+" · "+(j.lane_name||j.lane):"free","benchScreen",n)});add("bench","Queue",b.queue.length+" waiting for a bench","queue");add("bench","Shelf",b.shelf.length+" parked","shelf")}
 add("bay","Problems (watchdog)","one problem = one case, across businesses","problems");
 add("bay","Support contacts","who can get a one-time code","contacts");
 add("review","Everything waiting",(S.state&&S.state.review_waiting||0)+" in the one inbox","approvals");
 (((S.cache.review||{}).items)||[]).forEach(function(it){add("review",it.title,(it.from||"")+" · "+it.status,"inboxItem",it.kind+":"+it.id)});
 LAUNCH_SLOTS.filter(Boolean).forEach(function(f){add("launcher",f,/start_factory/i.test(f)?"permanently banned":"needs approval","launch",f)});
 add("office","Talk to Brea","full page, typing or voice","breaOffice");
 add("office","Idea pad","free, saved instantly","ideas");
 add("office","Calendar","timeline, month and week","calendar");
 add("projects","Status board","every lane, bars from real checklists","statusBoard");
 add("projects","Command room","due today, coming up, late, waiting on you","commandRoom");
 add("office","Danielle's Desktop","lanes and git","desktop");
 roots().forEach(function(r){add("storage",r.name,"read-only browsing","crate",r.key)});
 add("vault","The Vault","PIN + passphrase · ciphertext only","pin");
 add("night","Overnight","summary, cleanup report, watch","night");
 add("projects","Every lane","goals + two-tone bars","projects");
 add("architect","Architect desk","plans jobs, never builds","architect");
 add("design","Specs","every lane's specs, read-only","designSpecs");
 add("design","Designs and mock-ups","website pages and mock-ups","designScreens");
 add("design","Checklists and bars","from the status board","statusBoard");
 add("design","Idea pad","the lectern","ideas");
 var mk=S.cache.marketing,mb=mk&&mk.batch;add("marketing","Marketing wing",mb?mb.label+" · "+mb.decided+" of "+mb.posts.length+" decided":on("MARKETING")?"No week drafted yet":"Coming soon",mb?"studio":null);
 return out}
function openList(){var items=listItems();
 $("#listMode").textContent=MODE==="demo"?"DEMO":"LIVE";
 $("#listBody").innerHTML=ROOMS.filter(function(r){return r.k!=="entrance"}).map(function(r){var its=items.filter(function(i){return i.room===r.k});
  return '<h3>'+esc(r.n)+(r.sw&&!on(r.sw)?' <small>Switch off</small>':'')+'</h3>'+(its.map(function(i){return '<button class="it" data-room="'+r.k+'"'+(i.act?' data-lact="'+i.act+'" data-larg="'+esc(i.arg==null?"":i.arg)+'"':'')+'><b>'+esc(i.b)+'</b><span>'+esc(i.s)+'</span></button>'}).join("")||'<button class="it" data-room="'+r.k+'"><b>Go to the room</b><span>'+esc(r.n)+'</span></button>')}).join("");
 $("#list").classList.add("on");listOn=true;$("#list .back").focus()}
function closeList(){$("#list").classList.remove("on");listOn=false;$("#listBtn").focus()}
$("#listBtn").onclick=openList;$$("[data-back]").forEach(function(b){b.onclick=closeList});
$("#listBody").addEventListener("click",function(e){var b=e.target.closest(".it");if(!b)return;var room=b.getAttribute("data-room"),act=b.getAttribute("data-lact");
 if(!act||(R[room].sw&&!on(R[room].sw))){closeList();go(room);return}
 if(["benchScreen","queue","shelf","case","lead","reviewJob","inboxItem","launch"].indexOf(act)>=0){closeList();go(room);load(room).then(function(){ACT[act](b.getAttribute("data-larg"))});return}
 ACT[act](b.getAttribute("data-larg"))});
$("#switchBtn").onclick=showSwitches;
$("#askBreaBtn").onclick=function(){ACT.askBreaHere()};
$("#modeBtn").onclick=function(){ACT.modeSwitch()};
function updateMode(){var m=$("#modeBtn");m.textContent=MODE==="demo"?"DEMO":"LIVE";m.classList.toggle("live",MODE==="live");}

/* ---------- the browser back button never leaves the app ---------- */
try{history.replaceState({sb:0},"",location.href);history.pushState({sb:1},"",location.href)}catch(e){}
addEventListener("popstate",function(){
 if(sheetOn)closeSheet();else if(window.BOARD&&window.BOARD.isOpen())window.BOARD.close();else if(window.MKT&&window.MKT.isOpen())window.MKT.close();else if(listOn)closeList();else if(trail.length)go(trail.pop(),true);
 try{history.pushState({sb:1},"",location.href)}catch(e){}
});

/* ---------- start ---------- */
var poll=null;
function start(){updateMode();clearInterval(poll);
 var first=function(){return refreshState().then(function(){ROOMS.forEach(function(r){paint(r.k)});return load(cur)}).then(function(){if(S.openAfter){var f=S.openAfter;S.openAfter=null;f()}})};
 if(MODE==="live"){GET("/api/me").then(function(m){if(!m.signed_in)return signIn();first()}).catch(function(){toast("The switchboard isn't answering.")})}else first();
 poll=setInterval(function(){if(document.hidden||(MODE==="live"&&signing))return;refreshState().then(function(){if(!sheetOn||cur!=="vault")load(cur)})},MODE==="demo"?2000:5000)}
size();
var startRoom=(location.hash||"").slice(1),deep=startRoom.match(/^review\/([aj])(\d+)$/),bpage=/^(status|command|calendar)/.exec(startRoom);
if(deep)startRoom="review";
if(bpage){startRoom="office";S.openAfter=function(){var o=function(){if(window.BOARD)window.BOARD.open(bpage[1])};if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",o);else o()}}
go(R[startRoom]?startRoom:"entrance");
if(deep)S.openAfter=function(){if(deep[1]==="a")showApproval(+deep[2]);else inbox().then(function(d){S.cache.review=d;showReviewJob(+deep[2])}).catch(fail)};   // after sign-in too
start();
window.__switchboard={go:go,rooms:ROOMS,mode:function(){return MODE},state:function(){return S.state},GET:GET,POST:POST,toast:toast,fail:fail,sheet:sheet,closeSheet:closeSheet,load:load};
})();
