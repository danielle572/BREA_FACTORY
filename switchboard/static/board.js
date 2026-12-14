/* Stage 2 (Dec 13): the Status board, the Command room and the Timeline + Calendar. All free, no AI, behind
   STATUS_BOARD. One full-screen page with three tabs, opened from the top bar's "Board" button, Dee's desk ("Calendar"),
   or a link: #status, #command, #calendar. Cards and bars only from each lane's own checklist. */
(function(){
"use strict";
var SB=window.__switchboard;if(!SB)return;
var $=function(s,r){return (r||document).querySelector(s)};
var esc=function(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
var COLORS=["#C6A258","#8fb3e0","#e0a38f","#9fd4a8","#c9a0e0","#e0d28f","#8fd4d4","#e08fb5","#b8b8b8","#d4b08f"];
var P={tab:"status",view:"month",month:null,data:{},open:false};
function laneColor(name){var k=String(name||"");var h=0;for(var i=0;i<k.length;i++)h=(h*31+k.charCodeAt(i))>>>0;return COLORS[h%COLORS.length]}
function fmt(iso){if(!iso)return "never";var d=new Date(iso);return isNaN(d)?String(iso):d.toLocaleString([], {month:"short",day:"numeric",hour:"numeric",minute:"2-digit"})}
function dlabel(iso){var p=iso.split("-");var d=new Date(+p[0],+p[1]-1,+p[2]);return d.toLocaleDateString([], {weekday:"short",month:"short",day:"numeric"})}
function addDays(iso,n){var p=iso.split("-");var d=new Date(+p[0],+p[1]-1,+p[2]+n);return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")}

var page=document.createElement("section");page.id="bpage";page.setAttribute("aria-label","Status board, Command room and Calendar");
page.innerHTML='<div class="lhead"><button class="back" data-bact="close">← Back to factory</button><span class="ttl">Board</span><button class="pill" data-bact="refresh">Refresh</button></div>'+
 '<div class="btabs" role="tablist"><button data-bact="tab" data-arg="status" role="tab">Status board</button><button data-bact="tab" data-arg="command" role="tab">Command room</button><button data-bact="tab" data-arg="calendar" role="tab">Calendar</button></div><div class="wrap" id="bBody"></div>';
document.body.appendChild(page);
var btn=document.createElement("button");btn.className="iconbtn";btn.id="boardBtn";btn.setAttribute("aria-label","Status board, Command room and Calendar");
btn.innerHTML='<svg viewBox="0 0 24 24"><path d="M4 20V10M10 20V4M16 20v-7M21 20H3"/></svg><span class="hide-sm">Board</span>';
var lb=$("#listBtn");if(lb&&lb.parentNode)lb.parentNode.insertBefore(btn,lb);
btn.onclick=function(){openPage("status")};

function on(k){var s=SB.state&&SB.state();return !!(s&&s.switches&&s.switches[k]&&s.switches[k].on)}
function openPage(tab){P.open=true;page.classList.add("on");show(tab||P.tab)}
function closePage(){P.open=false;page.classList.remove("on")}
function show(tab){P.tab=tab;[].forEach.call(page.querySelectorAll(".btabs button"),function(b){b.setAttribute("aria-selected",String(b.getAttribute("data-arg")===tab))});
 try{history.replaceState({sb:1},"","#"+tab)}catch(e){}
 var body=$("#bBody");
 if(SB.mode()==="live"&&!on("STATUS_BOARD")){body.innerHTML='<div class="bcard"><b>Switch off</b><p>The status board, the Command room, the calendar and your idea pad are behind <b>STATUS_BOARD</b> (free, no AI). Turn it on under Switches.</p></div>';return}
 body.innerHTML='<p class="muted">Loading…</p>';
 var url={status:"/api/board",command:"/api/command",calendar:"/api/calendar"}[tab];
 SB.GET(url).then(function(d){P.data[tab]=d;({status:drawStatus,command:drawCommand,calendar:drawCalendar})[tab](d)}).catch(function(e){if(e&&e.switchOff){body.innerHTML='<div class="bcard"><b>Switch off</b><p>Turn on STATUS_BOARD under Switches.</p></div>';return}SB.fail(e)})}

function bar(b){var t=Math.max(1,b.total||0),p=Math.round((b.proven||0)/t*100),l=Math.round(((b.proven||0)+(b.live_waiting||0))/t*100);
 return '<div class="bbar" role="img" aria-label="'+(b.proven||0)+' of '+b.total+' proven, '+(b.live_waiting||0)+' live, not checked"><i class="lv" style="width:'+l+'%"></i><i class="pv" style="width:'+p+'%"></i></div>'+
  '<div class="bsm">'+(b.proven||0)+' of '+b.total+' proven'+(b.live_waiting?' · '+b.live_waiting+' live, not checked':'')+' · '+esc(b.file||"")+(b.stale?' · <span class="warn">last updated '+esc(b.updated)+'</span>':'')+'</div>'}
function drawStatus(d){var body=$("#bBody");
 var head='<div class="bmeta'+(d.stale?' stale':'')+'">'+(d.at?'Checked '+fmt(d.at)+(d.stale?' · the Aurora hasn\'t reported since then':''):'No reading yet. Tap Refresh (the Aurora agent must be online).')+(d.review_waiting?' · <a href="#" data-bact="review">'+d.review_waiting+' in the Review room</a>':'')+'</div>';
 body.innerHTML=head+(d.lanes||[]).map(function(c){var g=c.git||{};
  var chats=(c.chats||[]).map(function(x){return '<div class="bq"><b>'+esc(x.name)+'</b>'+(x.last||[]).map(function(l){return '<div>'+esc(l)+'</div>'}).join("")+'</div>'}).join("");
  return '<article class="bcard'+(d.stale?' stale':'')+'" style="--lane:'+laneColor(c.name)+'"><h3>'+esc(c.name)+'</h3>'+
   ((c.bars||[]).length?(c.bars||[]).map(bar).join(""):'<div class="bsm">no checklist yet</div>')+
   (c.flipped_since_last?'<div class="bsm good">'+c.flipped_since_last+' newly proven since the last reading</div>':'')+
   '<dl><dt>Working on</dt><dd>'+(c.newest?esc(c.newest.title)+' <span class="muted">('+esc(c.newest.file)+')</span>':'<span class="muted">no handoff note found</span>')+chats+'</dd>'+
   '<dt>Done (24 h)</dt><dd>'+((c.commits||[]).length?(c.commits.length+' commit'+(c.commits.length>1?'s':'')+': '+c.commits.slice(0,3).map(function(x){return esc(x.subject)}).join(" · ")):'<span class="muted">no commits</span>')+'</dd>'+
   '<dt>Waiting on you</dt><dd>'+((c.waiting_on_dee||[]).length?c.waiting_on_dee.slice(0,5).map(function(w){return '<div>“'+esc(w.line)+'” <span class="muted">'+esc(w.file)+'</span></div>'}).join("")+(c.waiting_on_dee.length>5?'<div class="muted">and '+(c.waiting_on_dee.length-5)+' more</div>':''):'<span class="muted">nothing written down</span>')+'</dd>'+
   ((c.unconfirmed||[]).length?'<dt>Handoff notes</dt><dd>'+c.unconfirmed.map(function(n){return '<div>waiting for '+esc(c.name)+': '+esc(n.title)+' <span class="muted">'+esc(n.date)+'</span></div>'}).join("")+'</dd>':'')+
   (c.git?'<dt>Git</dt><dd>'+esc(g.branch||"")+(g.ahead?' · '+g.ahead+' not pushed':'')+(g.behind?' · '+g.behind+' behind':'')+(g.modified?' · '+g.modified+' not committed':'')+(g.untracked?' · '+g.untracked+' new files':'')+'</dd>':'')+'</dl></article>'}).join("")+
  (d.chats_not_tied?'<p class="muted">'+d.chats_not_tied+' open Claude Code chat(s) aren\'t tied to a lane by name.</p>':'')+
  (d.summary&&d.summary.briefing_lines?'<h4>What Brea 3 will hear (when ALERTS_TO_BREA is on)</h4>'+d.summary.briefing_lines.map(function(l){return '<div class="bsm">'+esc(l)+'</div>'}).join(""):"")}

function chip(it){return '<button class="chip '+it.state+'" style="--lane:'+laneColor(it.lane)+'" data-bact="item" data-arg="'+it.id+'"><span>'+esc(it.what)+'</span></button>'}
function drawCommand(d){var body=$("#bBody");
 body.innerHTML='<div class="bmeta">Today '+dlabel(d.today)+(d.review_waiting?' · <a href="#" data-bact="review">'+d.review_waiting+' in the Review room</a>':'')+'</div><div class="wall">'+
  d.columns.map(function(c){var sec=function(t,arr,cls){return '<h5 class="'+(cls||"")+'">'+t+' <small>'+arr.length+'</small></h5>'+(arr.length?arr.map(function(x){return typeof x==="string"?'<div class="wline">'+esc(x)+'</div>':chip(x)+'<div class="when">'+dlabel(x.date)+(x.owner?' · '+esc(x.owner):'')+'</div>'}).join(""):'<div class="muted">—</div>')};
   return '<section class="wcol" style="--lane:'+laneColor(c.lane)+'"><h3>'+esc(c.lane)+'</h3>'+sec("Due today",c.due_today)+sec("Late",c.late,"late")+sec("Coming up (14 days)",c.coming_up)+sec("Waiting on you",c.waiting_on_dee)+'</section>'}).join("")+'</div>'+
  ((d.nudges||[]).length?'<h4>Nudges</h4>'+d.nudges.slice(0,10).map(function(n){return '<div class="bsm">'+esc({two_days:"In 2 days",morning:"Today",late:"Late"}[n.kind])+': '+esc(n.what)+' <span class="muted">'+esc(n.lane)+'</span></div>'}).join(""):"")}

function drawCalendar(d){var body=$("#bBody"),items=d.items||[],today=d.today;if(!P.month)P.month=today.slice(0,7);
 var by={};items.forEach(function(i){(by[i.date]=by[i.date]||[]).push(i)});
 var lanes={};items.forEach(function(i){lanes[i.lane]=1});
 var top='<div class="calbar"><button class="pill" data-bact="view" data-arg="month"'+(P.view==="month"?' aria-pressed="true"':'')+'>Month</button><button class="pill" data-bact="view" data-arg="week"'+(P.view==="week"?' aria-pressed="true"':'')+'>Week</button>'+
  '<button class="pill" data-bact="shift" data-arg="-1">‹</button><b>'+(P.view==="month"?new Date(+P.month.slice(0,4),+P.month.slice(5)-1,1).toLocaleDateString([], {month:"long",year:"numeric"}):"Week of "+dlabel(weekStart(P.week||today)))+'</b><button class="pill" data-bact="shift" data-arg="1">›</button><button class="pill" data-bact="shift" data-arg="0">Today</button></div>'+
  '<div class="legend">'+Object.keys(lanes).map(function(l){return '<span style="--lane:'+laneColor(l)+'"><i></i>'+esc(l)+'</span>'}).join("")+'<span class="st on_track">on track</span><span class="st done">done</span><span class="st behind">behind</span></div>';
 var grid="";
 if(P.view==="month"){var y=+P.month.slice(0,4),m=+P.month.slice(5)-1,first=new Date(y,m,1),start=(first.getDay()+6)%7,days=new Date(y,m+1,0).getDate();
  grid='<div class="cal">'+["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].map(function(w){return '<div class="dow">'+w+'</div>'}).join("");
  for(var i=0;i<start;i++)grid+='<div class="day empty"></div>';
  for(var dd=1;dd<=days;dd++){var iso=y+"-"+String(m+1).padStart(2,"0")+"-"+String(dd).padStart(2,"0"),its=by[iso]||[];
   grid+='<div class="day'+(iso===today?' today':'')+'"><div class="dn">'+dd+'</div>'+its.slice(0,3).map(chip).join("")+(its.length>3?'<button class="more" data-bact="day" data-arg="'+iso+'">+'+(its.length-3)+' more</button>':'')+'</div>'}
  grid+='</div>'}
 else{var ws=weekStart(P.week||today);grid='<div class="week">';for(var k=0;k<7;k++){var di=addDays(ws,k),it2=by[di]||[];grid+='<div class="wday'+(di===today?' today':'')+'"><h5>'+dlabel(di)+'</h5>'+(it2.length?it2.map(chip).join(""):'<div class="muted">—</div>')+'</div>'}grid+='</div>'}
 body.innerHTML=top+grid}
function weekStart(iso){var p=iso.split("-"),d=new Date(+p[0],+p[1]-1,+p[2]);return addDays(iso,-((d.getDay()+6)%7))}

function findItem(id){var cal=(P.data.calendar||{}).items||[];var hit=cal.filter(function(i){return i.id===id})[0];if(hit)return hit;
 var out=null;((P.data.command||{}).columns||[]).forEach(function(c){["due_today","late","coming_up"].forEach(function(k){(c[k]||[]).forEach(function(i){if(i.id===id)out=i})})});return out}
function showItem(id){var it=findItem(id);if(!it)return;var t=(P.data.calendar||P.data.command||{}).today||it.date;
 SB.sheet('<div class="kicker">'+esc(it.lane)+' · '+esc(it.source||"")+'</div><h2 id="shT">'+esc(it.what)+'</h2><p>'+dlabel(it.date)+(it.was?' (was '+dlabel(it.was)+')':'')+(it.owner?' · '+esc(it.owner):'')+' · <b>'+esc(it.state.replace("_"," "))+'</b></p>'+
  (it.state!=="done"?'<h3>'+(it.state==="behind"?"Behind: pick a new date":"Move it")+'</h3><div class="btns"><button class="btn line" data-bact="move" data-arg="'+it.id+'|'+addDays(t,1)+'">Tomorrow</button><button class="btn line" data-bact="move" data-arg="'+it.id+'|'+addDays(t,3)+'">In 3 days</button><button class="btn line" data-bact="move" data-arg="'+it.id+'|'+addDays(t,7)+'">Next week</button></div>'+
   '<label class="f" for="bDate">Or pick a date</label><div class="say"><input id="bDate" type="date" value="'+esc(it.date)+'"><button class="btn line" data-bact="pick" data-arg="'+it.id+'">Use this date</button></div><div class="btns"><button class="btn gold" data-bact="done" data-arg="'+it.id+'">Mark done</button></div>':'')+
  '<p class="fine">Every change is logged. The lane\'s own file isn\'t changed: tell the lane if the date should move there too.</p>')}
function change(id,body){SB.POST("/api/calendar/"+id,body).then(function(){SB.toast(body.done?"Marked done":"Moved to "+dlabel(body.date));SB.closeSheet();show(P.tab)}).catch(SB.fail)}

document.addEventListener("click",function(e){var b=e.target.closest("[data-bact]");if(!b)return;e.preventDefault();var a=b.getAttribute("data-bact"),arg=b.getAttribute("data-arg");
 if(a==="close")closePage();
 else if(a==="tab")show(arg);
 else if(a==="refresh")(SB.mode()==="live"?SB.POST("/api/board/refresh",{}):Promise.resolve({message:"Demo: nothing to read."})).then(function(r){SB.toast(r.message||"Asked");setTimeout(function(){if(P.open)show(P.tab)},6000)}).catch(SB.fail);
 else if(a==="review"){closePage();SB.go("review")}
 else if(a==="item")showItem(arg);
 else if(a==="day"){var its=((P.data.calendar||{}).items||[]).filter(function(i){return i.date===arg});SB.sheet('<div class="kicker">Calendar</div><h2 id="shT">'+dlabel(arg)+'</h2>'+its.map(chip).join(""))}
 else if(a==="view"){P.view=arg;drawCalendar(P.data.calendar)}
 else if(a==="shift"){var t=(P.data.calendar||{}).today;if(P.view==="month"){if(arg==="0")P.month=t.slice(0,7);else{var y=+P.month.slice(0,4),m=+P.month.slice(5)-1+(+arg);var d=new Date(y,m,1);P.month=d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")}}
  else P.week=arg==="0"?t:addDays(weekStart(P.week||t),7*(+arg));drawCalendar(P.data.calendar)}
 else if(a==="move"){var p=arg.split("|");change(p[0],{date:p[1]})}
 else if(a==="pick"){var v=$("#bDate").value;if(v)change(arg,{date:v})}
 else if(a==="done")change(arg,{done:true})});
addEventListener("keydown",function(e){if(e.key==="Escape"&&P.open&&!document.querySelector(".sheet.on"))closePage()});
window.BOARD={open:openPage,close:closePage,isOpen:function(){return P.open}};
var h=(location.hash||"").slice(1);if(h==="status"||h==="command"||h==="calendar")setTimeout(function(){openPage(h)},300);
})();
