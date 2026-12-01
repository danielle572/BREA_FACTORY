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
function fs(f,min){return 'fs" style="--f:'+f+(min?';--min:'+min+'px':'')}

/* ---------- overlay helpers ---------- */
function ov(x,y,w,h,cls,html,act,arg,label){
 var tag=act?"button":"div";
 return '<'+tag+' class="ov '+cls+'" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%"'+
  (act?' data-act="'+act+'" data-arg="'+esc(arg==null?"":arg)+'" aria-label="'+esc(label||act)+'"':' aria-hidden="true"')+'>'+html+'</'+tag+'>';
}
function plaque(big,sm,f){return '<div class="big '+fs(f||1.1)+'">'+big+'</div>'+(sm?'<div class="sm '+fs(.5,7)+'">'+sm+'</div>':'')}
function screen(nm,st,f){return '<div class="nm '+fs(f||.9)+'">'+esc(nm)+'</div>'+(st?'<div class="st '+fs(.46,7)+'">'+st+'</div>':'')}
function lines(arr,f){var h=arr.map(function(l){return '<div class="ln">'+(l.charAt(0)==="$"||l.charAt(0)==="["?'<b>'+esc(l)+'</b>':esc(l))+'</div>'}).join("");return '<div class="'+fs(f||.45,6)+'" style="width:100%">'+h+'</div>'}
var FOLDER='<svg viewBox="0 0 24 18"><path d="M1 3a2 2 0 0 1 2-2h6l2 2.5h10a2 2 0 0 1 2 2V15a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2z" fill="url(#fg)" stroke="#90682B" stroke-width=".6"/></svg>';

/* ---------- the rooms ---------- */
var SCR=[[10.8,17.1],[25.4,31.6],[39.9,46.1],[54,60.2],[68.4,74.7],[83,89.3]];
var LAMPS=[[11,15.4],[25.8,30.4],[40.6,45],[55,59.3],[69.4,73.9],[84.3,88.8]];
var PLQ=[18.5,28.2,37.9,47.5,57.2,66.7,76.3];
var CRATES=[[14,14.2],[22.2,18.2],[14,29.3],[22.2,31.8],[14,44.2],[22.2,45.6],[14,59.8],[22.2,59.8]];
var ROOT_KEYS=["FACTORY_SCRAP","BREA_FACTORY","BREA3","BOSS_REBUILD","BREA_EXECUTIVE_SITE","EMPIRE_COMMAND","MODERN_TOUCH_SITE","BEOS_PLATFORM"];
var STAGES=["new","replied","onboarding","live"],STAGE_NAME={new:"New",replied:"Replied",onboarding:"Onboarding",live:"Live"};
var LAUNCH_SLOTS=["avatar_start","avatar_stop","avatar_restart","restart_brea3.bat","restart_boss.bat","restart_ngrok.bat","Start_Factory.bat"];   // three gold Brea levers first; the chained one stays Start_Factory

var ROOMS=[
 {k:"entrance",n:"Entrance",img:"entrance",ico:'<path d="M6 21V4h12v17M3 21h18M14 12.5h.5"/>'},
 {k:"floor",n:"Main floor",img:"floor",ico:'<path d="M3 20h18M5 20V9l7-5 7 5v11M9 20v-5h6v5"/>',load:function(){return GET("/api/activity?limit=30")}},
 {k:"dock",n:"Loading dock",img:"dock",sw:"INTAKE",ico:'<path d="M4 9h16v10H4zM4 9l3-4h10l3 4M12 9v10"/>',load:function(){return GET("/api/leads")}},
 {k:"bay",n:"Service bay",img:"bay",sw:"SUPPORT",ico:'<path d="M14.5 5.5a4 4 0 0 0 4.9 4.9L11 18.8 8.2 16l8.3-8.4M5 19l3-3"/>',load:loadBay},
 {k:"desk",n:"Approval desk",tab:"Approvals",img:"approval",ico:'<path d="M4 12.5l4.5 4.5L20 6"/>',load:function(){return GET("/api/approvals")}},
 {k:"bench",n:"Workshop",img:"workshop",sw:"BENCHES",ico:'<path d="M3 5h18v12H3zM7 9l3 3-3 3M12 15h5M8 21h8"/>',load:function(){return GET("/api/benches")}},
 {k:"review",n:"Review room",tab:"Review",img:"review",sw:"REVIEW",ico:'<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',load:function(){return on("BENCHES")?GET("/api/benches"):Promise.resolve({review:[]})}},
 {k:"launcher",n:"Launcher room",tab:"Launcher",img:"launcher",sw:"LAUNCHERS",ico:'<path d="M7 21h10M9 21v-4h6v4M12 17l5-11"/><circle cx="17.6" cy="4.6" r="1.6"/>',load:function(){return GET("/api/launchers")}},
 {k:"office",n:"Dee's office",img:"office",ico:'<path d="M3 4h18v12H3zM8 20h8M12 16v4"/>'},
 {k:"storage",n:"File room",tab:"File room",img:"storage",sw:"FILE_ROOM",ico:'<path d="M4 3v18M20 3v18M4 9h16M4 15h16M7 6h3M13 12h3M8 18h3"/>'},
 {k:"vault",n:"The Vault",tab:"Vault",img:"vault",sw:"VAULT",ico:'<path d="M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4M12 15v2"/>'},
 {k:"night",n:"Night shift",img:"night",ico:'<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>',load:function(){return GET("/api/night")}},
 {k:"projects",n:"Projects",img:"projects",ico:'<path d="M3 20h18M6 20v-7M11 20V6M16 20v-10"/>',load:function(){return GET("/api/projects")}},
 {k:"architect",n:"Architect desk",tab:"Architect",img:"architect",sw:"ARCHITECT",ico:'<path d="M12 3l-8 18M12 3l8 18M7 14h10M12 3v3"/>',load:function(){return GET("/api/architect")}},
 {k:"marketing",n:"Marketing wing",tab:"Marketing",img:"marketing",sw:"MARKETING",ico:'<path d="M3 10v4h4l9 5V5L7 10H3zM19 9a4 4 0 0 1 0 6"/>',load:function(){return GET("/api/marketing")}}
];
var R={};ROOMS.forEach(function(r){R[r.k]=r});
function loadBay(){return GET("/api/support/businesses").then(function(bs){
 if(!S.business||bs.indexOf(S.business)<0)S.business=bs[0]||null;
 return S.business?GET("/api/support/cases?business="+encodeURIComponent(S.business)).then(function(cs){return {businesses:bs,cases:cs}}):{businesses:bs,cases:[]}})}

/* ---------- what each room shows ---------- */
var RENDER={
 entrance:function(){
  return ov(35.6,19.6,28.8,14.4,"plaque",'<div style="width:46%;height:52%;background:url(brand/brea-wordmark.webp) center/contain no-repeat"></div><div class="big gold-text '+fs(1.1)+'">Factory</div>',"mode",null,"Demo or live")+
   ov(38,37.6,24,45,"",'<span class="tag gold">Tap to enter</span>',"go","floor","Enter the factory");
 },
 floor:function(d){
  var a=(S.state&&S.state.aurora&&S.state.aurora.data)||{},online=S.state&&S.state.agent_online;
  var ram=a.ram||{},gpu=(a.vram||[])[0],cdisk=(a.disks||[])[0],av=a.avatar||{},br=(a.benches_running||[]).length;
  var vp=gpu?Math.round(gpu.used_mb/gpu.total_mb*100):null;
  var st=[
   ["Agent link",online?"online":"offline",online?"g":"r"],
   ["RAM",ram.used_pct!=null?ram.used_pct+"% used":"no status",ram.used_pct>90?"r":ram.used_pct>75?"a":ram.used_pct!=null?"g":"o"],
   ["VRAM",vp!=null?vp+"% used":"no status",vp>92?"r":vp>80?"a":vp!=null?"g":"o"],
   ["Disk C",cdisk?cdisk.free_gb+" GB free":"no status",cdisk&&cdisk.free_gb<50?"r":cdisk&&cdisk.free_gb<120?"a":cdisk?"g":"o"],
   ["Benches",on("BENCHES")?br+" of 3 busy":"switch off",on("BENCHES")?(br===3?"a":"g"):"o"],
   ["Avatar",av.running?(av.private_gb!=null?av.private_gb+" GB":"running"):"not running",av.running?(av.private_gb>14?"r":av.private_gb>10?"a":"g"):"o"]];
  var h="";st.forEach(function(s,i){h+=ov(SCR[i][0],50.5,SCR[i][1]-SCR[i][0],6.5,"screen",screen(s[0],esc(s[1]),.8),"station",i,s[0]);
   LAMPS[i].forEach(function(x){h+=ov(x-1,58.6,2,3.6,"lamp "+s[2],"")})});
  return h;   // gold code now flows INSIDE the glass tubes (tubeSvg, tubes.js)
 },
 dock:function(d){
  d=Array.isArray(d)?d:[];var by={};STAGES.forEach(function(s){by[s]=d.filter(function(l){return l.stage===s})});
  var P=[[12.2,52.8,7.6,8.6],[39.3,46,5.6,15.4],[56.8,46,5.6,15.4],[76.1,46,5.6,15.4]],h="";
  STAGES.forEach(function(s,i){var p=P[i];h+=ov(p[0],p[1],p[2],p[3],"plaque",'<div class="big '+fs(.6,8)+'" style="letter-spacing:.06em">'+STAGE_NAME[s]+'</div><div class="sm '+fs(.55,8)+'" style="color:var(--gold-hi)">'+by[s].length+'</div>',"stage",s,STAGE_NAME[s])});
  var SEG={new:[0,14],replied:[26,40],onboarding:[48,62],live:[70,86]},boxes="";
  STAGES.forEach(function(s){var seg=SEG[s];by[s].slice(0,3).forEach(function(l,j){var left=seg[0]+j*((seg[1]-seg[0])/3);
   boxes+='<button class="cbox" style="left:'+left+'%" data-act="lead" data-arg="'+l.id+'" aria-label="'+esc(l.name)+'"><span>'+esc(l.name)+'</span></button>'})});
  return h+'<div class="ov belt" style="left:12%;top:59.6%;width:83%;height:5.4%">'+boxes+'</div>';
 },
 bay:function(d){
  d=d||{cases:[],businesses:[]};var open=d.cases.filter(function(c){return c.status!=="closed"});
  var h=ov(36.4,21,27.2,22,"plaque",'<div class="big gold-text '+fs(1.2)+'">Service bay</div><div class="sm '+fs(.6)+'" style="color:var(--gold-hi)">'+esc(S.business||"no cases yet")+'</div><div class="sm '+fs(.5,7)+'">'+open.length+' open · '+(d.cases.length-open.length)+' closed · tap to choose / open a case</div>',"business",null,"Choose business or open a case");
  var CP=[[25.4,54],[40.2,53.6],[54.3,53.6],[69.6,54]];
  open.slice(0,4).forEach(function(c,i){h+=ov(CP[i][0],CP[i][1],5.6,5,"plaque",'<div class="big '+fs(.48,8)+'" style="letter-spacing:.05em">Case '+c.id+'</div><div class="sm '+fs(.42,7)+'" style="color:var(--gold-hi)">Step '+c.step+'/4'+(c.status==="waiting_approval"?" ⏳":"")+'</div>',"case",c.id,"Case "+c.id)});
  return h;
 },
 desk:function(d){
  var n=d&&d.pending?d.pending.length:0;
  return ov(36.8,57.8,7.6,5.4,"glowbtn"+(n?"":" quiet"),'<span class="tag gold">'+(n?"Approve":"All clear")+'</span>',"approve",null,"Open the next approval")+
   ov(55.2,50.3,9,9.2,"screen",'<div class="nm '+fs(.6)+'">Waiting</div><div class="gold-text '+fs(2)+'" style="font-family:var(--display);line-height:1">'+n+'</div><div class="st '+fs(.4,7)+'">Brea alerts '+(on("ALERTS_TO_BREA")?"on":"off")+'</div>',"approvals",null,"All approvals")+
   ov(40,70,20,5,"",'<div class="gold-text '+fs(.9)+'" style="font-family:var(--title);letter-spacing:.3em;font-weight:600">APPROVALS</div>');
 },
 bench:function(d){
  d=d||{benches:{},queue:[],shelf:[],awaiting_approval:[],review:[]};
  var BIG=[[15.9,52.7,7.8,8.4],[45.8,52.7,7.6,8.4],[74.9,52.7,7.9,8.4]],h="";
  [1,2,3].forEach(function(b,i){var j=d.benches[b],p=BIG[i];
   h+=ov(p[0],p[1],p[2],p[3],"screen term",j?'<div class="ln"><b>Bench '+b+' · '+esc(j.lane_name||j.lane)+'</b></div><div class="ln">'+esc(j.title)+'</div><div class="ln">'+esc(j.status==="pausing"?"pausing after this step":"running")+'</div>':'<div class="ln"><b>Bench '+b+'</b></div><div class="ln">free</div><div class="ln">tap to send a job</div>',"benchScreen",b,"Bench "+b)});
  var SM=[[28.6,53.5,5,5.3,"Queue",d.queue.length,"queue"],[34.1,53.5,3.6,4.7,"Shelf",d.shelf.length,"shelf"],[61.8,53.5,3.5,4.7,"Wait OK",d.awaiting_approval.length,"approvals"],[65.5,53.5,4.7,5.3,"Review",d.review.length,"reviewList"]];
  SM.forEach(function(s){h+=ov(s[0],s[1],s[2],s[3],"screen",screen(s[4],String(s[5]),.42),s[6],null,s[4])});
  [["Bench A",6.8,25.3,1],["Bench B",40.1,19.4,2],["Bench C",67.6,25.4,3]].forEach(function(b){h+=ov(b[1],64.4,b[2],17.6,"",'<span class="tag dark">'+b[0]+' · tap for terminal</span>',"benchScreen",b[3],b[0])});
  return h;
 },
 review:function(d){
  var list=(d&&d.review)||[],j=list[S.reviewIdx%Math.max(1,list.length)];
  if(!j)return ov(36.5,21,27,30.5,"screen",screen("Review room","nothing waiting · finished jobs land here",1.1))+ov(37.4,58.3,6.2,4.8,"glowbtn quiet",'<span class="tag dark">Approve</span>');
  var v=j.status==="verified"?"✓ verified":j.status==="unverified"?"unverified (no proof)":"failed";
  return ov(36.5,21,27,30.5,"screen term",'<div class="ln"><b>Job '+j.id+' · '+esc(j.lane_name||j.lane)+'</b></div><div class="ln">'+esc(j.title)+'</div><div class="ln"><b>'+esc(v)+'</b></div>'+lines((j.report||"").split("\n").slice(0,6),.5)+'<div class="ln">'+(list.length>1?(S.reviewIdx%list.length+1)+" of "+list.length+" · tap for all":"tap for details")+'</div>',"reviewJob",j.id,"Review job "+j.id)+
   ov(21.5,38,10.5,11,"screen term",'<div class="ln"><b>Screenshots</b></div>'+lines((j.screenshots||[]).length?j.screenshots:["none"],.45),"reviewJob",j.id,"Screenshots")+
   ov(68,38,10.5,11,"screen term",'<div class="ln"><b>Previews · files</b></div>'+lines((j.previews||[]).concat(j.changed_files||[]).slice(0,6).concat((j.previews||[]).length+(j.changed_files||[]).length?[]:["none"]),.45),"reviewJob",j.id,"Previews and files")+
   ov(37.4,58.3,6.2,4.8,"glowbtn",'<span class="tag gold">Approve</span>',"reviewApprove",j.id,"Approve job "+j.id)+
   ov(56.5,58.8,5.6,4.3,"glowbtn quiet",'<span class="tag dark">Send back</span>',"reviewBack",j.id,"Send back job "+j.id);
 },
 launcher:function(d){
  var L={};((d&&d.launchers)||[]).forEach(function(x){L[x.file.toLowerCase()]=x});var h="";
  LAUNCH_SLOTS.forEach(function(f,i){var x=f&&L[f.toLowerCase()];var start=f==="Start_Factory.bat";
   var txt=start?'Start_Factory<br><span style="color:#ffb3ab">— banned</span>':x?esc(x.name.replace(/\s*\(.*\)/,""))+(x.banned?'<br><span style="color:#ffb3ab">banned</span>':''):'<span style="opacity:.5">empty</span>';
   var gold=x&&x.kind==="avatar";
   h+=ov(PLQ[i]-.2,37.9,5.6,5.2,"plaque"+(gold?" goldlever":""),'<div class="'+fs(.42,7)+'" style="font-family:var(--display);color:'+(gold?'var(--on-gold)':'var(--gold-hi)')+';line-height:1.05;padding:0 .2em">'+txt+'</div>',f?"launch":null,f,x?x.name:"Empty slot")});
  h+=ov(74.6,75.4,9.6,4,"",'<span class="tag dark" style="border-color:#d24c46;color:#ffb3ab">Banned</span>');
  return h;
 },
 office:function(){
  var a=(S.state&&S.state.aurora&&S.state.aurora.data)||{},c=a.claude||{live:[],saved:[]};
  var lanes=(S.state&&S.state.lanes||[]).slice(0,6);
  return ov(46,42.3,10.2,12.6,"screen desk-screen",'<div class="nm '+fs(.55,8)+'" style="white-space:nowrap;margin-bottom:.3em">Danielle\'s Desktop</div><div class="folders '+fs(.75,9)+'">'+lanes.map(function(l){return '<div>'+FOLDER+esc(l.name)+'</div>'}).join("")+'</div>',"desktop",null,"Danielle's Desktop")+
   ov(36,63,22,5,"",'<span class="tag dark">Claude Code: '+(c.live||[]).length+' open · '+(c.saved||[]).reduce(function(n,f){return n+(f.sessions||0)},0)+' saved</span>',"desktop",null,"Claude Code sessions");
 },
 storage:function(){
  var lanes={};(S.state&&S.state.lanes||[]).forEach(function(l){lanes[l.key]=l});
  var h="";ROOT_KEYS.forEach(function(k,i){var c=CRATES[i],l=lanes[k];var nm=k==="EMPIRE_COMMAND"?"Empire":l?l.name:k;
   h+=ov(c[0]-3.6,c[1]-2.5,7.2,5,"plaque",'<div class="'+fs(.48,7)+'" style="font-family:var(--display);color:var(--gold-hi);line-height:1.1">'+esc(nm)+'</div><div class="sm '+fs(.38,7)+'">'+(l&&!l.unlocked?"read-only":"open")+'</div>',"crate",k,nm)});
  var a=(S.state&&S.state.aurora&&S.state.aurora.data)||{},ds=a.disks||[],gp=(a.vram||[])[0];
  var G=[ds[0]?ds[0].used_pct:0,ds[1]?ds[1].used_pct:0,a.ram?a.ram.used_pct:0,gp?Math.round(gp.used_mb/gp.total_mb*100):0];
  [61.4,64,66.9,69.8].forEach(function(x,i){h+='<div class="ov gauge" style="left:'+(x-1.1)+'%;top:43.4%;width:2.2%;height:3.95%;--p:'+(G[i]||0)+'" aria-hidden="true"></div>'});
  h+=ov(59.5,48.5,13,3,"",'<span class="tag dark">C · D · RAM · VRAM</span>',"station",3,"Disks");
  h+=ov(76,63.2,16.5,4,"",'<span class="tag dark">Backup drive D: '+(ds[1]?ds[1].free_gb+" GB free":"not seen")+'</span>',"night",null,"Backup drive");
  return h;
 },
 vault:function(){
  return ov(37.3,27,25.3,46.4,"doorglow","")+ov(44.8,40.7,10.4,18.6,"wheel","")+
   '<div class="ov plaque" id="vaultEntries" style="left:41.5%;top:34%;width:17%;height:32%;opacity:0;pointer-events:none;justify-content:flex-start;padding:.8em;background:linear-gradient(180deg,#fff,#F6F1E8);color:var(--ink)"></div>'+
   ov(63.6,47.3,2.8,9,"keypad","","pin",null,"Vault PIN pad")+ov(61,57.5,8,3.4,"",'<span class="tag dark">PIN pad</span>',"pin",null,"Vault PIN pad");
 },
 night:function(d){
  d=d||{};var sum=(d.summary||"No morning summary yet. The night shift isn't registered yet (Dee runs register_night_shift.ps1).").split("\n").filter(Boolean);
  var w=d.watch||{},h=ov(41.4,43.5,17.2,17,"screen term",'<div class="'+fs(.6)+'" style="font-family:var(--display);color:var(--gold-hi);letter-spacing:.12em;margin-bottom:.3em">MORNING SUMMARY</div><div style="overflow:hidden;flex:1">'+lines(sum.slice(0,9),.45)+'</div>',"night",null,"Morning summary");
  var br=d.backup_report;var M=[[0,"Backup",!d.backup_on?"switch off":br&&br.ran?String(br.result):"no run yet"],[1,"Cleanup",d.cleanup_on?"report only":"switch off"],[4,"Watch",w.ram_pct!=null?"RAM "+w.ram_pct+"%":"no data"],[5,"Avatar",w.avatar_private_gb!=null?w.avatar_private_gb+" GB":"no data"]];
  M.forEach(function(m){var s=SCR[m[0]];h+=ov(s[0],50.5,s[1]-s[0],6.5,"screen",screen(m[1],esc(m[2]),.8),"night",null,m[1])});
  return h;
 },
 projects:function(d){
  var lanes=Array.isArray(d)?d:[];var pick=["BREA_FACTORY","BREA3","BOSS_REBUILD","BREA_EXECUTIVE_SITE","MODERN_TOUCH_SITE"].map(function(k){return lanes.filter(function(l){return l.key===k})[0]}).filter(Boolean);
  var PP=[[11.2,35.5,12.2,20.5],[25.4,40.8,5.4,15],[41.4,45.2,17,10.4],[68.9,40.8,5.4,15],[76.8,35.5,12.2,20.5]],h="";
  pick.forEach(function(l,i){var p=PP[i],sm=p[2]<7;
   h+=ov(p[0],p[1],p[2],p[3],"plaque",'<div class="'+fs(sm?.4:.7,8)+'" style="font-family:var(--display);color:var(--gold-hi);line-height:1.1;padding:0 .3em">'+esc(l.name)+'</div><div style="width:82%"><div class="bar '+fs(.55)+'" style="--l:'+l.progress_live+';--b:'+l.progress_built+'"><i class="built"></i><i class="live"></i></div></div><div class="sm '+fs(sm?.36:.45,7)+'">'+l.progress_live+'% live · '+l.progress_built+'% built</div>',"projects",null,l.name)});
  return h;
 },
 architect:function(d){
  d=d||{};
  return ov(35.6,19.6,28.8,14.4,"plaque",plaque('<span class="gold-text">Architect</span>',"plans · never builds"),"architect",null,"Architect")+
   ov(47,43.5,11,9,"",'<span class="tag '+(d.on?"gold":"dark")+'" style="transform:rotate(-12deg);font-size:max(10px,calc(var(--u)*.85))">'+(d.on?"Switch ON":"Switch OFF")+'</span>',"architect",null,"Architect")+
   ov(63,62,16,4,"",'<span class="tag dark">Cap $'+Number(d.cap_usd||0).toFixed(2)+' · spent $'+Number(d.spent_usd||0).toFixed(2)+'</span>',"architect",null,"Monthly cap");
 },
 marketing:function(){
  var h=ov(35.6,19.6,28.8,14.4,"plaque",plaque('<span class="gold-text">Marketing</span>',"wing"))+ov(39,50,22,6,"",'<span class="tag gold" style="font-size:max(11px,calc(var(--u)*1));padding:.5em 1.2em">Coming soon</span>');
  [["Post queue",39.5],["Approvals",46.7],["Results",53.9]].forEach(function(r){h+=ov(r[1],60,6.6,14,"reserved",'<div class="'+fs(.42,8)+'" style="font-family:var(--mono);color:var(--gold-hi);padding:.3em">'+r[0]+'<br>reserved</div>')});
  return h;
 }
};

/* ---------- build the world ---------- */
var world=$("#world"),els={},cur=null,trail=[],hinted=false;
/* Gold code INSIDE the glass tubes: one SVG per room in the picture's own 1376x768 space (so it stays locked to the
   tubes at any size), text on each traced centreline (tubes.js), clipped to the tube by a mask, moved by SVG's own
   startOffset animation (no JS loop). Paused when the room isn't showing; still under reduced motion. */
function pathLen(d){var t=d.match(/[MLQ]|-?\d+(?:\.\d+)?/g),i=0,c=null,L=0,p;function seg(a,b){return Math.hypot(b[0]-a[0],b[1]-a[1])}
 while(i<t.length){var k=t[i++];if(k==="M"){c=[+t[i],+t[i+1]];i+=2}else if(k==="L"){p=[+t[i],+t[i+1]];i+=2;L+=seg(c,p);c=p}
  else if(k==="Q"){var q=[+t[i],+t[i+1]];p=[+t[i+2],+t[i+3]];i+=4;var prev=c;for(var n=1;n<=10;n++){var u=n/10,pt=[(1-u)*(1-u)*c[0]+2*(1-u)*u*q[0]+u*u*p[0],(1-u)*(1-u)*c[1]+2*(1-u)*u*q[1]+u*u*p[1]];L+=seg(prev,pt);prev=pt}c=p}}
 return L}
function tubeSvg(k){
 var t=(window.TUBES||{})[k];if(!t)return "";
 var code=window.TUBE_CODE||["01 10 ✓"],id="tb_"+k,font=t.font||12,cw=font*0.6;
 var h='<svg class="tubes" viewBox="0 0 1376 768" preserveAspectRatio="none" aria-hidden="true" focusable="false"><defs>'+
  '<linearGradient id="'+id+'_g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1376" y2="200"><stop offset="0" stop-color="#90682B"/><stop offset=".25" stop-color="#C6A258"/><stop offset=".45" stop-color="#F0DA8D"/><stop offset=".55" stop-color="#FDFCDB"/><stop offset=".7" stop-color="#DFC274"/><stop offset="1" stop-color="#90682B"/></linearGradient>'+
  '<mask id="'+id+'_m" maskUnits="userSpaceOnUse" x="0" y="0" width="1376" height="768">';
 t.lines.forEach(function(l){h+='<path d="'+l.d+'" fill="none" stroke="#fff" stroke-width="'+l.w+'" stroke-linejoin="round"/>'});
 h+='</mask>';
 t.lines.forEach(function(l,i){h+='<path id="'+id+'_p'+i+'" d="'+l.d+'"/>'});
 h+='</defs><g mask="url(#'+id+'_m)" font-family="DM Mono, ui-monospace, monospace" font-weight="500" font-size="'+font+'">';
 t.lines.forEach(function(l,i){
  var len=pathLen(l.d),room=Math.max(4,Math.floor(len*0.55/cw)),txt=code[i%code.length];
  if(txt.length>room){var fit=code.filter(function(c){return c.length<=room});
   txt=fit.length?fit[i%fit.length]:(window.TUBE_BITS||["01"])[i%(window.TUBE_BITS||["01"]).length]}   // whole words only
  var tl=txt.length*cw,from=l.rev?len:-tl,to=l.rev?-tl:len;
  h+='<text dy="0.35em" fill="url(#'+id+'_g)" stroke="rgba(253,252,219,.55)" stroke-width="'+(font/6).toFixed(1)+'" paint-order="stroke">'+
   '<textPath href="#'+id+'_p'+i+'" startOffset="'+(REDUCE?Math.round(len*0.1):from)+'">'+esc(txt)+
   (REDUCE?'':'<animate attributeName="startOffset" from="'+Math.round(from)+'" to="'+Math.round(to)+'" dur="'+(l.dur||8)+'s" begin="-'+(i*1.7).toFixed(1)+'s" repeatCount="indefinite"/>')+
   '</textPath></text>'});
 return h+'</g></svg>';
}
function tubesPlay(k,play){var s=els[k]&&$("svg.tubes",els[k]);if(!s||REDUCE||!s.pauseAnimations)return;if(play)s.unpauseAnimations();else s.pauseAnimations()}
ROOMS.forEach(function(r){
 var el=document.createElement("section");el.className="room";el.id="room-"+r.k;el.setAttribute("aria-label",r.n);
 el.innerHTML='<div class="stage"><img class="bg" alt="'+esc(r.n)+' (painted room)" decoding="async" data-src="rooms/'+r.img+'.webp">'+tubeSvg(r.img)+'<div class="layer"></div></div><span class="chip"></span><span class="swipe-hint">◀ swipe to look around ▶</span>';
 world.appendChild(el);els[r.k]=el;
});
ROOMS.forEach(function(r){tubesPlay(r.k,false)});   // all still until their room shows
function paint(k){
 var r=R[k],el=els[k];if(!el)return;
 var html="";try{html=RENDER[k](S.cache[k])}catch(e){html=""}
 if(r.sw&&S.state&&!on(r.sw)){html+='<div class="off-cover"><div class="off-card"><b class="gold-text">Switch off</b><span>'+esc(r.sw)+' is off, so this room does nothing.</span><button class="btn line" data-act="toggle" data-arg="'+r.sw+'">Turn on…</button></div></div>'}
 if(k==="night"&&S.state&&!on("NIGHT_BACKUP")&&!on("NIGHT_CLEANUP")){html+='<div class="off-cover" style="align-items:flex-end;padding-bottom:6%"><div class="off-card"><b class="gold-text">Switch off</b><span>NIGHT_BACKUP and NIGHT_CLEANUP are off.</span><button class="btn line" data-act="switches">Switches…</button></div></div>'}
 $(".layer",el).innerHTML=html;
 $(".chip",el).textContent=MODE==="demo"?"DEMO · sample data":"LIVE";
 if(k==="vault"&&VAULT.open)el.classList.add("vault-open");
}
function load(k){
 var r=R[k];if(!r)return Promise.resolve();
 var p=(r.load&&(!r.sw||on(r.sw)))?r.load():Promise.resolve(null);
 return p.then(function(d){S.cache[k]=d;paint(k)}).catch(function(e){if(e&&e.status===401&&MODE==="live")return signIn();if(!(e&&e.status===409))toast(e.message||"Couldn't load");paint(k)});
}
function refreshState(){return GET("/api/state").then(function(s){S.state=s;renderTabs()}).catch(function(e){if(e&&e.status===401&&MODE==="live")signIn();else if(MODE==="live")toast("The switchboard isn't answering.")})}

/* ---------- sizing + panning (from switchboard_painted) ---------- */
function size(){
 var W=world.clientWidth,H=world.clientHeight,s=Math.max(W/IMG_W,H/IMG_H),sw=IMG_W*s,sh=IMG_H*s,st=document.documentElement.style;
 st.setProperty("--sw",sw+"px");st.setProperty("--sh",sh+"px");st.setProperty("--u",(sw/100)+"px");
 ROOMS.forEach(function(r){center(els[r.k])});
}
function center(el){el.scrollLeft=(el.scrollWidth-el.clientWidth)/2;el.scrollTop=(el.scrollHeight-el.clientHeight)/2}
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
 renderTabs();paint(k);load(k);
 if(el.scrollWidth>el.clientWidth*1.15&&!hinted){hinted=true;var h=$(".swipe-hint",el);h.classList.add("show");setTimeout(function(){h.classList.remove("show")},3200)}
 try{history.replaceState({sb:1},"","#"+k)}catch(e){}
}
function renderTabs(){
 var waiting=S.state&&S.state.approvals_waiting;
 $("#tabrow").innerHTML=ROOMS.map(function(r){return '<button data-tab="'+r.k+'"'+(r.k===cur?' aria-current="page"':'')+'><svg viewBox="0 0 24 24" aria-hidden="true">'+r.ico+'</svg>'+esc(r.tab||r.n)+(r.k==="desk"&&waiting?'<i class="dot" aria-label="'+waiting+' waiting"></i>':'')+'</button>'}).join("");
 var a=$('#tabrow [aria-current="page"]');if(a&&a.scrollIntoView)a.scrollIntoView({block:"nearest",inline:"center",behavior:REDUCE?"auto":"smooth"});
}
$("#tabrow").addEventListener("click",function(e){var b=e.target.closest("button[data-tab]");if(b)go(b.getAttribute("data-tab"))});

/* ---------- sheet ---------- */
var sheetOn=false,lastFocus=null,onClose=null;
function sheet(html,closeFn){lastFocus=document.activeElement;if(onClose){var f=onClose;onClose=null;f()}$("#shBody").innerHTML=html;$("#sheet").classList.add("on");$("#scrim").classList.add("on");sheetOn=true;onClose=closeFn||null;setTimeout(function(){$("#shX").focus()},50)}
function closeSheet(){if(!sheetOn)return;$("#sheet").classList.remove("on");$("#scrim").classList.remove("on");sheetOn=false;if(onClose){var f=onClose;onClose=null;f()}if(lastFocus&&lastFocus.focus)lastFocus.focus()}
$("#shX").onclick=closeSheet;$("#scrim").onclick=closeSheet;
document.addEventListener("keydown",function(e){if(e.key==="Escape"){if(sheetOn)closeSheet();else if(listOn)closeList()}});
function logList(rows){return '<ul class="log">'+rows.map(function(r){return '<li><time>'+esc(r[0])+'</time><span>'+esc(r[1])+'</span></li>'}).join("")+'</ul>'}

/* ---------- clicks on overlays and in sheets ---------- */
document.addEventListener("click",function(e){var b=e.target.closest("[data-act]");if(!b)return;var act=b.getAttribute("data-act"),arg=b.getAttribute("data-arg");if(ACT[act]){e.preventDefault();ACT[act](arg,b)}});
var ACT={
 go:function(k){go(k)},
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
 approve:function(){showApproval(0)},
 approvals:function(){showApprovals()},
 decide:function(a){var p=a.split(":"),id=p[0],dec=p[1],note=($("#apNote")||{}).value||"";
  POST("/api/approvals/"+id+"/decide",{decision:dec,note:note}).then(function(r){toast(r.status==="approved"?"Approved":r.status==="rejected"?"Rejected":"Saved");closeSheet();refreshState().then(function(){load(cur)})}).catch(fail)},
 business:function(){showBusiness()},
 case:function(id){showCase(+id)},
 benchScreen:function(b){var d=S.cache.bench||{benches:{}};var j=d.benches[b];if(j)showBench(j);else showNewJob(b)},
 queue:function(){showQueue()},shelf:function(){showShelf()},
 reviewList:function(){go("review")},
 reviewJob:function(id){showReviewJob(+id)},
 reviewApprove:function(id){POST("/api/jobs/"+id+"/review",{decision:"approve"}).then(function(){toast("Approved in the Review room");S.reviewIdx=0;return load("review")}).catch(fail)},
 reviewBack:function(id){sheet('<div class="kicker">Review room</div><h2 id="shT">Send job '+esc(id)+' back</h2><label class="f" for="rbNote">What should change?</label><textarea id="rbNote" placeholder="A short note (it becomes the next job on the same session)"></textarea><div class="btns"><button class="btn gold" data-act="reviewBackSend" data-arg="'+id+'">Send back with this note</button></div>')},
 reviewBackSend:function(id){POST("/api/jobs/"+id+"/review",{decision:"send_back",note:$("#rbNote").value}).then(function(r){toast("Sent back. New job "+(r.new_job||"")+" is in the queue.");closeSheet();load("review")}).catch(fail)},
 launch:function(f){showLauncher(f)},
 launchGo:function(f){POST("/api/launchers/run",{file:f}).then(function(r){toast("Asked. Approval "+r.approval_id+" is on the Approval desk.");closeSheet();refreshState()}).catch(fail)},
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
var SW_NOTE={INTAKE:"Lead copies from BOSS HQ and askbrea HQ land on the Loading dock",ALERTS_TO_BREA:"Approvals go to Brea 3; Brea can take voice decisions",NIGHT_BACKUP:"Report on the avatar lane's backup (the one backup to D:)",NIGHT_CLEANUP:"The cleanup REPORT is made (nothing moved)",SUPPORT:"Service bay cases",BENCHES:"Claude Code jobs on up to 3 benches",ARCHITECT:"Planning with the Anthropic API (monthly cap)",FILE_ROOM:"Read-only browsing of allow-listed folders",LAUNCHERS:"Approved launchers can run",VAULT:"Encrypted vault",REVIEW:"Decide finished jobs",MARKETING:"Reserved, empty"};
function showSwitches(){var sw=(S.state&&S.state.switches)||{};
 sheet('<div class="kicker">'+(MODE==="demo"?"DEMO · pretend switches":"LIVE · every switch starts OFF")+'</div><h2 id="shT">Switches</h2>'+Object.keys(SW_NOTE).map(function(k){var o=sw[k]&&sw[k].on;
  return '<div class="row2"><div class="l"><b>'+k+'</b><span>'+esc(SW_NOTE[k])+'</span></div><button class="sw" role="switch" aria-checked="'+!!o+'" aria-label="'+k+'" data-act="toggle" data-arg="'+k+'"></button></div>'}).join(""))}
function askToggle(k){var o=on(k);
 if(MODE==="live"&&!o){sheet('<div class="kicker">LIVE</div><h2 id="shT">Turn '+esc(k)+' on?</h2><p>'+esc(SW_NOTE[k]||"")+'.</p><div class="btns"><button class="btn gold" data-act="flip" data-arg="'+k+':1">Turn on</button><button class="btn line" data-act="switches">Not now</button></div>');return}
 flip(k,!o)}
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
function showApprovals(){GET("/api/approvals").then(function(d){
 sheet('<div class="kicker">Approval desk</div><h2 id="shT">'+d.pending.length+' waiting</h2>'+d.pending.map(function(a,i){return '<div class="row2"><div class="l"><b>'+esc(a.title)+'</b><span>'+esc(a.kind+(a.status==="waiting_tap"?" · Brea heard yes, waiting for your tap":"")+" · "+when(a.created_at))+'</span></div><button class="btn line" data-act="openApproval" data-arg="'+i+'">Open</button></div>'}).join("")+
  (d.recent&&d.recent.length?'<h3>Recent</h3>'+logList(d.recent.slice(0,10).map(function(a){return [a.status,a.title+(a.channel?" · "+a.channel:"")+(a.confirmation_text?" · “"+a.confirmation_text+"”":"")]})):""))}).catch(fail)}
ACT.openApproval=function(i){showApproval(+i)};
function showApproval(i){GET("/api/approvals").then(function(d){var a=d.pending[i||0];
 if(!a){sheet('<div class="kicker">Approval desk</div><h2 id="shT">All clear</h2><div class="voice"><b>Brea:</b> Nothing is waiting for you.</div>');return}
 sheet('<div class="kicker">Approval '+a.id+' · '+esc(a.kind)+(a.changes_code?" · changes code: needs your tap":"")+'</div><h2 id="shT">'+esc(a.title)+'</h2><div class="voice"><b>Brea:</b> '+esc(a.summary)+'</div>'+
  (a.status==="waiting_tap"?'<p class="stamp">Brea heard “'+esc(a.confirmation_text||"yes")+'” · tap to finish</p>':'')+
  '<h3>Read-back</h3><p style="font-family:var(--mono);font-size:13px">'+esc(a.readback)+'</p>'+
  (a.details&&Object.keys(a.details).length?'<h3>Details</h3><div class="out">'+esc(JSON.stringify(a.details,null,2))+'</div>':'')+
  (a.kind==="critical"?'<label class="f" for="apNote">Written note (at least 20 characters)</label><textarea id="apNote" placeholder="Why this is OK to do"></textarea>':'')+
  '<div class="btns"><button class="btn gold big" data-act="decide" data-arg="'+a.id+':approve">Approve</button><button class="btn line" data-act="close">Not now</button><button class="btn red" data-act="decide" data-arg="'+a.id+':reject">Reject</button></div>'+
  (d.pending.length>1?'<div class="btns"><button class="btn line" data-act="openApproval" data-arg="'+((i+1)%d.pending.length)+'">Next waiting ('+(d.pending.length-1)+' more)</button></div>':''))}).catch(fail)}

/* ---------- Service bay ---------- */
function showBusiness(){var d=S.cache.bay||{businesses:[]};
 sheet('<div class="kicker">Service bay · each business kept separate</div><h2 id="shT">Business</h2>'+d.businesses.map(function(b){return '<div class="row2"><div class="l"><b>'+esc(b)+'</b></div><button class="btn '+(b===S.business?"gold":"line")+'" data-act="pickBiz" data-arg="'+esc(b)+'">'+(b===S.business?"Showing":"Show")+'</button></div>'}).join("")+
  '<h3>Open a case</h3><label class="f">Business</label><input id="cBiz" value="'+esc(S.business||"")+'"><label class="f">Platform</label><select id="cPlat"><option>The BOSS</option><option>Brea 3</option><option>askbrea.com</option><option>Factory</option></select><label class="f">Who reported it</label><input id="cRep" placeholder="owner, staff, client…"><label class="f">What\'s wrong</label><textarea id="cTitle"></textarea><div class="btns"><button class="btn gold" data-act="openCase">Open case</button></div>'+
  '<h3>Safe-fix playbook</h3><p style="font-size:13px">DRAFT · needs Dee\'s review · inactive. Step 2 stays off until Dee activates it.</p>')}
ACT.pickBiz=function(b){S.business=b;closeSheet();load("bay")};
ACT.openCase=function(){POST("/api/support/cases",{business:$("#cBiz").value,platform:$("#cPlat").value,reporter:$("#cRep").value,title:$("#cTitle").value}).then(function(c){S.business=c.business;toast("Case "+c.id+" opened");closeSheet();load("bay")}).catch(fail)};
var STEP4=["investigate","test_copy","plan","approval","build","verify"];
function showCase(id){var c=((S.cache.bay||{}).cases||[]).filter(function(x){return x.id===id})[0];if(!c)return;
 var done=c.steps.filter(function(s){return s.step===4}).map(function(s){return s.stage}),next4=STEP4.filter(function(s){return done.indexOf(s)<0})[0];
 sheet('<div class="kicker">Case '+c.id+' · '+esc(c.business)+' · '+esc(c.platform)+' · '+esc(c.status)+'</div><h2 id="shT">'+esc(c.title)+'</h2><p style="font-size:13px">Reported by '+esc(c.reporter)+' · step '+c.step+' of 4</p>'+
  '<h3>Every step tried</h3>'+logList(c.steps.map(function(s){return [when(s.at),"Step "+s.step+(s.stage?" · "+s.stage:"")+" · "+s.action+(s.result?" → "+s.result:"")]}))+
  (c.status==="closed"?'<h3>Proof</h3><div class="out">'+esc(c.proof)+'</div>':
  '<h3>Next step</h3><select id="sStep"><option value="1">1 · look & explain</option><option value="2">2 · safe fix from the playbook</option><option value="3">3 · data change (needs approval)</option><option value="4">4 · code change: '+esc(next4||"done")+'</option></select><label class="f">What was done</label><textarea id="sAct"></textarea><label class="f">What happened</label><input id="sRes"><div class="btns"><button class="btn gold" data-act="addStep" data-arg="'+c.id+'">Log this step</button></div>'+
  '<h3>Close with proof</h3><textarea id="sProof" placeholder="What was checked, and how it shows it\'s fixed"></textarea><div class="btns"><button class="btn line" data-act="closeCase" data-arg="'+c.id+'">Close case</button></div>'))}
ACT.addStep=function(id){var step=+$("#sStep").value,c=((S.cache.bay||{}).cases||[]).filter(function(x){return x.id===+id})[0];
 var done=c.steps.filter(function(s){return s.step===4}).map(function(s){return s.stage}),next4=STEP4.filter(function(s){return done.indexOf(s)<0})[0];
 POST("/api/support/cases/"+id+"/steps",{business:S.business,step:step,stage:step===4?next4:"",action:$("#sAct").value,result:$("#sRes").value}).then(function(r){toast(r.approval_id?"Sent to the Approval desk ("+r.approval_id+")":"Step logged");return load("bay")}).then(function(){showCase(+id);refreshState()}).catch(fail)};
ACT.closeCase=function(id){POST("/api/support/cases/"+id+"/close",{business:S.business,proof:$("#sProof").value}).then(function(){toast("Case closed with proof");closeSheet();load("bay")}).catch(fail)};

/* ---------- Workshop ---------- */
var outTimer=null;
function stopOut(){clearInterval(outTimer);outTimer=null;S.openJob=null}
function showNewJob(b){var lanes=(S.state&&S.state.lanes)||[];
 sheet('<div class="kicker">Workshop · bench '+esc(b)+'</div><h2 id="shT">Send a job</h2><label class="f" for="jLane">Lane</label><select id="jLane">'+lanes.map(function(l){return '<option value="'+l.key+'"'+(l.unlocked?"":" disabled")+'>'+esc(l.name)+(l.unlocked?"":" (locked)")+'</option>'}).join("")+'</select>'+
  '<label class="f" for="jPrompt">Prompt</label><textarea id="jPrompt" placeholder="What should the bench do?"></textarea><div class="btns"><button class="btn line" data-act="paste">Paste</button></div>'+
  '<label class="f" for="jArt">EXPECTED_ARTIFACT (the file it must write)</label><input id="jArt" placeholder="e.g. out/result.md">'+
  '<div class="btns"><button class="btn gold big" data-act="sendJob">Send</button></div><p style="font-size:12px;color:var(--on-night-soft)">Your own prompts go straight to the queue. No artifact = Unverified, never success. Up to 3 benches; the rest wait.</p>')}
ACT.paste=function(){if(!navigator.clipboard||!navigator.clipboard.readText){toast("Paste with your keyboard (Ctrl+V) here.");$("#jPrompt").focus();return}navigator.clipboard.readText().then(function(t){$("#jPrompt").value=t}).catch(function(){toast("Paste with your keyboard (Ctrl+V) here.")})};
ACT.sendJob=function(){POST("/api/jobs",{lane:$("#jLane").value,prompt:$("#jPrompt").value,expected_artifact:$("#jArt").value}).then(function(r){toast("Job "+r.job+" "+(r.status==="queued"?"is in the queue":r.status));closeSheet();load("bench")}).catch(fail)};
function showBench(j){S.openJob=j.id;S.outAfter=0;
 sheet('<div class="kicker">Workshop · bench '+(j.bench||"–")+' · '+esc(j.status)+'</div><div class="plate">'+esc(j.lane_name||j.lane)+'</div><h2 id="shT">'+esc(j.title)+'</h2><p style="font:12px var(--mono);color:var(--on-night-soft)">Must write: '+esc(j.expected_artifact)+'</p><div class="out" id="jOut"></div>'+
  '<div class="btns"><button class="btn gold big" data-act="copyReport" data-arg="'+j.id+'">Copy report</button></div>'+
  '<div class="btns"><button class="btn line" data-act="ctl" data-arg="'+j.id+':pause">Pause</button><button class="btn line" data-act="ctl" data-arg="'+j.id+':park">Park</button><button class="btn red" data-act="ctl" data-arg="'+j.id+':stop">Stop now</button></div>'+
  '<label class="f" for="jChange">Add a change</label><input id="jChange" placeholder="On a bench, a change becomes a new job"><div class="btns"><button class="btn line" data-act="change" data-arg="'+j.id+'">Add change</button></div>',stopOut);
 pullOut();clearInterval(outTimer);outTimer=setInterval(pullOut,1500)}
function pullOut(){if(!S.openJob)return;var id=S.openJob;GET("/api/jobs/"+id+"/output?after="+S.outAfter).then(function(rows){var o=$("#jOut");if(!o||S.openJob!==id)return;
 rows.forEach(function(r){S.outAfter=Math.max(S.outAfter,r.id);o.textContent+=r.line+"\n"});if(rows.length)o.scrollTop=o.scrollHeight;if(!o.textContent)o.textContent="Waiting for the first line…"}).catch(function(){})}
ACT.copyReport=function(id){GET("/api/jobs/"+id).then(function(j){var text="Job "+j.id+" · "+(j.lane_name||j.lane)+" · "+j.status+"\n"+(j.verdict||"")+"\n\n"+(j.report||$("#jOut").textContent||"(no report yet)");copy(text)}).catch(fail)};
function copy(text){if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text).then(function(){toast("Report copied")},function(){fallbackCopy(text)})}else fallbackCopy(text)}
function fallbackCopy(text){var t=document.createElement("textarea");t.value=text;document.body.appendChild(t);t.select();try{document.execCommand("copy");toast("Report copied")}catch(e){toast("Couldn't copy")}t.remove()}
ACT.ctl=function(a){var p=a.split(":");POST("/api/jobs/"+p[0]+"/control",{action:p[1]}).then(function(){toast({pause:"Pausing after this step",park:"Parked on the shelf",stop:"Stopped",resume:"Back in the queue"}[p[1]]);if(p[1]!=="pause")closeSheet();load("bench")}).catch(fail)};
ACT.change=function(id){POST("/api/jobs/"+id+"/changes",{text:$("#jChange").value}).then(function(r){toast(r.attached_to?"Added to job "+r.attached_to:"Locked on a bench, so it's new job "+r.new_job);$("#jChange").value="";load("bench")}).catch(fail)};
function showQueue(){var d=S.cache.bench||{queue:[],awaiting_approval:[]};
 sheet('<div class="kicker">Workshop</div><h2 id="shT">Queue</h2>'+(d.queue.map(function(j){return '<div class="row2"><div class="l"><b>'+j.position+'. '+esc(j.title)+'</b><span>'+esc((j.lane_name||j.lane)+" · "+j.waiting)+'</span></div><button class="btn red" data-act="ctl" data-arg="'+j.id+':stop">Remove</button></div>'}).join("")||"<p>Nothing waiting for a bench.</p>")+
  (d.awaiting_approval.length?'<h3>Waiting for approval first</h3>'+logList(d.awaiting_approval.map(function(j){return ["job "+j.id,j.title+" ("+j.origin+")"]})):""))}
function showShelf(){var d=S.cache.bench||{shelf:[]};
 sheet('<div class="kicker">Workshop · parked sessions</div><h2 id="shT">Shelf</h2>'+(d.shelf.map(function(j){return '<div class="row2"><div class="l"><b>'+esc(j.title)+'</b><span>'+esc((j.lane_name||j.lane)+" · "+j.status+" · session "+(j.session_id||"?"))+'</span></div><button class="btn gold" data-act="ctl" data-arg="'+j.id+':resume">Resume</button></div>'}).join("")||"<p>The shelf is empty.</p>"))}

/* ---------- Review room ---------- */
function showReviewJob(id){var list=((S.cache.review||{}).review)||[];var j=list.filter(function(x){return x.id===id})[0];if(!j)return;
 sheet('<div class="kicker">Review room · '+esc(j.status)+'</div><div class="plate">'+esc(j.lane_name||j.lane)+'</div><h2 id="shT">Job '+j.id+': '+esc(j.title)+'</h2><p style="font:12px var(--mono)">'+esc(j.verdict||"")+'</p>'+
  '<h3>Report</h3><div class="out">'+esc(j.report||"(no report)")+'</div>'+
  '<h3>Changed files</h3>'+logList((j.changed_files||[]).map(function(f){return ["file",f]}))+
  '<h3>Previews</h3>'+((j.previews||[]).map(function(p){return /^https?:\/\//.test(p)?'<p><a style="color:var(--gold-hi)" href="'+esc(p)+'" target="_blank" rel="noopener noreferrer">'+esc(p)+'</a></p>':'<p>'+esc(p)+'</p>'}).join("")||"<p>none</p>")+
  '<h3>Screenshots</h3>'+logList((j.screenshots||[]).map(function(s){return ["shot",s]}))+
  '<div class="btns"><button class="btn gold big" data-act="reviewApprove" data-arg="'+j.id+'">Approve</button><button class="btn line" data-act="reviewBack" data-arg="'+j.id+'">Send back with a note</button></div>'+
  (list.length>1?'<div class="btns"><button class="btn line" data-act="nextReview">Next in the Review room</button></div>':''))}
ACT.nextReview=function(){var list=((S.cache.review||{}).review)||[];S.reviewIdx=(S.reviewIdx+1)%Math.max(1,list.length);paint("review");var j=list[S.reviewIdx];if(j)showReviewJob(j.id)};

/* ---------- Launcher room ---------- */
var LEVER_SCRIPTS={avatar_start:["brea_start.ps1"],avatar_stop:["brea_stop.ps1"],avatar_restart:["brea_stop.ps1","brea_start.ps1"]};
function leverChanged(x,d){var fp=d.fingerprints||{};return (LEVER_SCRIPTS[x.file]||[]).some(function(n){return fp[n]&&fp[n].match===false})}
function leverFacts(x,d){var fp=d.fingerprints||{};
 return '<h3>Fixed command</h3><p style="font:12px var(--mono);word-break:break-all">powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\\BREA_UNREAL\\BreaControl\\'+esc((LEVER_SCRIPTS[x.file]||[]).join(" then "))+'</p>'+
  '<h3>Fingerprints (SHA-256)</h3>'+logList((LEVER_SCRIPTS[x.file]||[]).map(function(n){var f=fp[n]||{};return [f.match===false?"CHANGED":f.match?"match":"not seen",n+" · pinned "+String(f.pinned||"").slice(0,12)+"…"+(f.on_disk&&f.match===false?" · on disk "+String(f.on_disk).slice(0,12)+"…":"")]}))+
  '<p style="font-size:12px;color:var(--on-night-soft)">Results come back in plain words (0 ok, 2 busy, 3 paused, 4 port held, 5–7 failed, 8 blocked by Smart App Control, never retried) with the latest watchdog.log lines.'+(x.file==="avatar_restart"?" Restart: at most once every 15 minutes.":"")+'</p>'}
ACT.approvePins=function(){POST("/api/launchers/pins",{}).then(function(r){toast("Approval "+r.approval_id+" is on the Approval desk (critical: add a note)");closeSheet();refreshState()}).catch(fail)};
function showLauncher(f){var d=S.cache.launcher||{launchers:[],runs:[]};var x=d.launchers.filter(function(l){return l.file.toLowerCase()===String(f).toLowerCase()})[0]||{file:f,name:f,banned:true,note:"Not on the allow-list."};
 sheet('<div class="kicker">Launcher room</div><h2 id="shT">'+esc(x.name)+'</h2><p style="font:13px var(--mono)">'+esc(x.file)+'</p><div class="voice">'+esc(x.note)+'</div>'+
  (x.kind==="avatar"?leverFacts(x,d):'')+
  (x.banned?'<p class="stamp">'+(/start_factory/i.test(x.file)?"Permanently banned":"Banned")+'</p>':(leverChanged(x,d)?'<div class="btns"><button class="btn gold" data-act="approvePins">Approve the new fingerprint (critical, with a note)</button></div>':'<div class="btns"><button class="btn gold" data-act="launchGo" data-arg="'+esc(x.file)+'">Ask to run (needs approval + your tap)</button></div>'))+
  (d.runs.length?'<h3>Recent runs</h3>'+logList(d.runs.slice(0,8).map(function(r){return [r.status,r.launcher+(r.result?" · "+r.result:"")]})):""))}

/* ---------- Dee's office ---------- */
function showDesktop(){var a=(S.state&&S.state.aurora&&S.state.aurora.data)||{},c=a.claude||{live:[],saved:[]},g=a.git||{};
 sheet('<div class="kicker">Dee\'s office · names and status only, never what was said</div><h2 id="shT">Danielle\'s Desktop</h2><h3>Claude Code, open now</h3>'+logList((c.live||[]).map(function(s){return [s.status||"?",(s.name||"(no name)")+(s.lane?" · "+s.lane:"")]}))+
  '<h3>Saved sessions by folder</h3>'+logList((c.saved||[]).map(function(f){return [String(f.sessions),f.folder]}))+
  '<h3>Git, per lane (read-only)</h3>'+logList(Object.keys(g).filter(function(k){return g[k].git}).map(function(k){var x=g[k];return [k,x.branch+" · "+x.ahead+" ahead · "+x.behind+" behind · "+x.modified+" changed · "+x.untracked+" new"]}))+
  '<div class="btns"><button class="btn line" data-act="go" data-arg="storage">Open the File room</button></div>')}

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
function showVault(){armVault();var e=$("#vaultEntries");if(e){e.style.opacity=1;e.innerHTML='<div class="'+fs(.7)+'" style="font-family:var(--title);font-weight:600;letter-spacing:.2em;color:var(--gold-ink)">VAULT · OPEN</div><div class="'+fs(.45,8)+'" style="font-family:var(--mono);color:var(--soft)">'+VAULT.items.length+' items · hides in 30 s</div>'}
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
 add("desk","Approvals",(S.state&&S.state.approvals_waiting||0)+" waiting","approvals");
 var b=S.cache.bench;if(b){[1,2,3].forEach(function(n){var j=b.benches[n];add("bench","Bench "+n,j?j.title+" · "+(j.lane_name||j.lane):"free","benchScreen",n)});add("bench","Queue",b.queue.length+" waiting for a bench","queue");add("bench","Shelf",b.shelf.length+" parked","shelf")}
 (((S.cache.review||{}).review)||[]).forEach(function(j){add("review","Job "+j.id+": "+j.title,j.status,"reviewJob",j.id)});
 LAUNCH_SLOTS.filter(Boolean).forEach(function(f){add("launcher",f,/start_factory/i.test(f)?"permanently banned":"needs approval","launch",f)});
 add("office","Danielle's Desktop","Claude Code sessions + git","desktop");
 ROOT_KEYS.forEach(function(k){add("storage",k,"read-only browsing","crate",k)});
 add("vault","The Vault","PIN + passphrase · ciphertext only","pin");
 add("night","Overnight","summary, cleanup report, watch","night");
 add("projects","Every lane","goals + two-tone bars","projects");
 add("architect","Architect desk","plans jobs, never builds","architect");
 add("marketing","Marketing wing","Coming soon · reserved spots",null);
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
 if(["benchScreen","queue","shelf","case","lead","reviewJob","launch"].indexOf(act)>=0){closeList();go(room);load(room).then(function(){ACT[act](b.getAttribute("data-larg"))});return}
 ACT[act](b.getAttribute("data-larg"))});
$("#switchBtn").onclick=showSwitches;
$("#modeBtn").onclick=function(){ACT.modeSwitch()};
function updateMode(){var m=$("#modeBtn");m.textContent=MODE==="demo"?"DEMO":"LIVE";m.classList.toggle("live",MODE==="live");ROOMS.forEach(function(r){var c=$(".chip",els[r.k]);if(c)c.textContent=MODE==="demo"?"DEMO · sample data":"LIVE"})}

/* ---------- the browser back button never leaves the app ---------- */
try{history.replaceState({sb:0},"",location.href);history.pushState({sb:1},"",location.href)}catch(e){}
addEventListener("popstate",function(){
 if(sheetOn)closeSheet();else if(listOn)closeList();else if(trail.length)go(trail.pop(),true);
 try{history.pushState({sb:1},"",location.href)}catch(e){}
});

/* ---------- start ---------- */
var poll=null;
function start(){updateMode();clearInterval(poll);
 var first=function(){return refreshState().then(function(){ROOMS.forEach(function(r){paint(r.k)});return load(cur)})};
 if(MODE==="live"){GET("/api/me").then(function(m){if(!m.signed_in)return signIn();first()}).catch(function(){toast("The switchboard isn't answering.")})}else first();
 poll=setInterval(function(){if(document.hidden||(MODE==="live"&&signing))return;refreshState().then(function(){if(!sheetOn||cur!=="vault")load(cur)})},MODE==="demo"?2000:5000)}
size();
var startRoom=(location.hash||"").slice(1);
go(R[startRoom]?startRoom:"entrance");
start();
window.__switchboard={go:go,rooms:ROOMS,mode:function(){return MODE}};
})();
