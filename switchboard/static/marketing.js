/* Marketing wing (Dee, 2026-12-05): the preview studio. Every post shown exactly as Instagram shows it, with Approve ·
   Skip · Send changes. Approve all unlocks only after every post has been shown (fully on screen for 2 seconds; a video
   also has to have started playing). Placeholders can never be approved. Nothing leaves the Factory: MARKETING_BUFFER
   is OFF and sending isn't built. Uses app.js's helpers through window.__switchboard. */
(function(){
"use strict";
var SB=function(){return window.__switchboard};
var esc=function(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
var $=function(s,r){return (r||document).querySelector(s)};
var $$=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
var D=null,openNow=false,io=null,timers={},played={},sent={},lastFocus=null;
var SHOWN_MS=2000,CUT=125;
var STATUS={ready:"Waiting for you",changes_asked:"Changes asked",scheduled:"Scheduled",skipped:"Skipped"};

function media(sha){return "/api/marketing/media/"+sha}
function when(iso){try{return new Date(iso).toLocaleString("en-CA",{timeZone:"America/Toronto",weekday:"short",month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}).replace(/\./g,"")+" Toronto"}catch(e){return iso}}
function secs(s){s=Math.round(s||0);return Math.floor(s/60)+":"+("0"+s%60).slice(-2)}
function short(fp){return fp?fp.slice(0,4)+"…"+fp.slice(-4):""}
function live(){return SB().mode()==="live"}

/* ---------- the room (painted overlays; tap the real doors) ---------- */
function room(d,h){
 if(!live())return h.glass(41.6,50.4,16.8,4.2,"Posts show in LIVE","mktInfo",null,"The Marketing wing works in LIVE",.9,"wide");
 D=d;var b=d.batch,lv=d.live||[],t=lv.filter(function(x){return x.ticked}).length;
 var out=h.glass(20.6,45.4,13,4.4,"Live list · "+t+" of "+lv.length+" ticked","liveList",null,"The BOSS live list: tick what's really live",.72)+
  h.glass(66.4,45.4,13,4.4,"Buffer "+(d.buffer_on?"on":"OFF")+" · nothing leaves","mktInfo",null,"Why nothing leaves the Factory",.72);
 if(!b)return out+h.ov(37.6,37.4,24.8,40,"mdoor",'',"mktDraft",null,"Draft next week's posts")+h.glass(41.6,50.4,16.8,4.6,"Draft next week","mktDraft",null,"Draft next week's posts",.95,"wide");
 return out+h.ov(37.6,37.4,24.8,40,"mdoor",'',"studio",null,"Open the posts preview")+
  h.glass(40.6,49.2,18.8,6.8,esc(b.label)+"<br>"+b.decided+" of "+b.posts.length+" decided","studio",null,"Open the posts preview",.8,"wide");
}

/* ---------- the studio ---------- */
function ensure(){
 var s=$("#studio");if(s)return s;
 s=document.createElement("section");s.id="studio";s.setAttribute("role","dialog");s.setAttribute("aria-modal","true");s.setAttribute("aria-labelledby","stT");
 document.body.appendChild(s);
 s.addEventListener("click",click);
 return s;
}
function open(){if(!live()){info();return}
 lastFocus=document.activeElement;
 SB().GET("/api/marketing").then(function(d){D=d;if(!d.batch){SB().toast("Draft next week first.");return}
  openNow=true;var s=ensure();s.classList.add("on");document.body.classList.add("studio-on");render();setTimeout(function(){var x=$("#stBack");if(x)x.focus()},60)}).catch(SB().fail)}
function close(){if(!openNow)return;openNow=false;stopWatching();var s=$("#studio");s.classList.remove("on");document.body.classList.remove("studio-on");s.innerHTML="";
 SB().load("marketing");if(lastFocus&&lastFocus.focus)lastFocus.focus()}
function refresh(keepScroll){return SB().GET("/api/marketing").then(function(d){D=d;var s=$("#studio"),y=s?s.scrollTop:0;render();if(keepScroll&&s)s.scrollTop=y})}

function render(){
 var b=D.batch,s=$("#studio"),posts=b.posts,shown=posts.filter(function(p){return p.shown}).length,ready=posts.filter(function(p){return p.status==="ready"}).length;
 var hu=b.heads_up||{},waitLive=posts.some(function(p){return p.blockers.some(function(x){return /live list/.test(x)})});
 stopWatching();
 s.innerHTML='<div class="st-top"><button class="st-back" id="stBack" data-m="close">← Back to the wing</button><div class="st-ttl"><b id="stT">'+esc(D.brand.name)+'</b><span>'+esc(b.label)+' · 7 PM Toronto</span></div>'+
  '<span class="chips"><span class="chip off">Buffer OFF · nothing leaves the Factory</span><button class="chip btnchip" data-m="live" title="Ticked = live. Unticked = Coming soon.">Live list · '+(D.live||[]).filter(function(x){return x.ticked}).length+' of '+(D.live||[]).length+' ticked</button><span class="chip '+(D.alerts_on?"":"off")+'">Brea alerts '+(D.alerts_on?"on":"OFF")+'</span></span></div>'+
  '<div class="st-wrap">'+
  (hu.text?'<div class="headsup'+(hu.queued?'':' demo')+'"><div class="hk">'+(hu.queued?'Sent to Brea':'DEMO — this is the message Brea would receive')+'</div><p>“'+esc(hu.text)+'”</p>'+(hu.why_not?'<p class="why">'+esc(hu.why_not)+'</p>':'')+'<p class="why">Brea can never approve. She can pass on Skip or Send changes; Approve is your tap here.</p></div>':'')+
  (waitLive?'<div class="nudge">Some posts mention features that are unticked on the live list and don\'t say “Coming soon”, so they can\'t be approved yet. <button class="lnk" data-m="live">Open the live list</button></div>':'')+
  posts.map(post).join("")+
  '<div class="st-end">Every post has been '+(shown===posts.length?'shown.':'shown? Not yet: '+shown+' of '+posts.length+'.')+'</div></div>'+
  '<div class="st-foot"><button class="btn gold" id="stAll" data-m="all"'+(shown<posts.length||!ready?' disabled':'')+'>'+(ready?'Approve all ('+shown+' of '+posts.length+' shown)':'Nothing left to approve')+'</button></div>';
 watch();
}

function post(p){
 var m=p.media,first=m[0]||{},isVid=first.kind==="video",isPh=first.kind==="placeholder";
 var mediaHtml;
 if(p.type==="carousel")mediaHtml='<div class="car" tabindex="0" aria-label="Carousel, swipe">'+m.map(function(x,i){return '<img src="'+media(x.sha256)+'" alt="Slide '+(i+1)+' of '+m.length+'" loading="lazy">'}).join("")+'</div><span class="badge">1/'+m.length+'</span><div class="dots">'+m.map(function(_,i){return '<i'+(i?'':' class="on"')+'></i>'}).join("")+'</div>';
 else if(isVid)mediaHtml='<video muted playsinline loop preload="metadata" src="'+media(first.sha256)+'" data-post="'+p.id+'"></video><span class="badge">Reel · '+secs(first.seconds)+(first.sound?'':' · no sound')+'</span><button class="full" data-m="full" data-a="'+first.sha256+'" data-s="'+(first.sound?1:0)+'">Full screen</button>'+(first.sound?'<button class="snd" data-m="snd" aria-label="Sound on or off">🔇</button>':'');
 else mediaHtml='<img src="'+media(first.sha256)+'" alt="'+esc(isPh?"PLACEHOLDER — real Brea clip coming":p.theme)+'">'+(p.type==="reel"?'<span class="badge">Reel</span>':'');
 var cap=p.caption,cut=cap.length>CUT?cap.slice(0,CUT).replace(/\s+\S*$/,"").replace(/[\s.,;:!?]+$/,""):null;
 var tags='<span class="tags">'+p.hashtags.map(esc).join(" ")+'</span>';
 var decided=p.status!=="ready",canApprove=!decided&&p.shown&&!p.blockers.length;
 var v1=p.versions.length>1?p.versions[p.versions.length-2]:null;
 return '<article class="igpost st-'+p.status+'" data-id="'+p.id+'">'+
  '<div class="meta"><span>'+esc(when(p.planned_at))+'</span><span>v'+p.version+' · print '+short(p.fingerprint)+'</span><span class="chip s-'+p.status+'">'+STATUS[p.status]+'</span></div>'+
  '<div class="ig" data-post="'+p.id+'" data-video="'+(isVid?1:0)+'">'+
   '<div class="row"><span class="av" aria-hidden="true"></span><b>'+esc(D.brand.handle)+'</b><span class="dot3" aria-hidden="true">•••</span></div>'+
   '<div class="mbox'+(isPh?' ph':'')+'">'+mediaHtml+'</div>'+
   '<div class="icons" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 21s-7.5-4.6-9.5-9.3C1.2 8.4 3.4 5 6.8 5c2 0 3.6 1.1 5.2 3 1.6-1.9 3.2-3 5.2-3 3.4 0 5.6 3.4 4.3 6.7C19.5 16.4 12 21 12 21z"/></svg><svg viewBox="0 0 24 24"><path d="M20.5 11.5a8.5 8.5 0 0 1-12.6 7.4L3 20.5l1.6-4.6A8.5 8.5 0 1 1 20.5 11.5z"/></svg><svg viewBox="0 0 24 24"><path d="M21.5 3L10 14M21.5 3l-7 18-4.5-7-7-4.5z"/></svg><svg class="r" viewBox="0 0 24 24"><path d="M5.5 3h13v18l-6.5-5-6.5 5z"/></svg></div>'+
   '<div class="cap"><b>'+esc(D.brand.handle)+'</b> '+(cut?'<span class="c-short">'+esc(cut)+'… <button class="more" data-m="more">more</button></span><span class="c-full" hidden>'+esc(cap).replace(/\n/g,"<br>")+' '+tags+'</span>':esc(cap).replace(/\n/g,"<br>")+' '+tags)+'</div>'+
  '</div>'+
  (p.what_changed?'<div class="changed"><b>What changed (v'+p.version+'):</b> '+esc(p.what_changed)+(v1?' <button class="lnk" data-m="cmp">Compare with v'+v1.number+'</button><div class="cmp" hidden><div><b>v'+v1.number+'</b><p>'+esc(v1.caption)+'</p></div><div><b>v'+p.version+'</b><p>'+esc(p.caption)+'</p></div></div>':'')+'</div>':'')+
  ((p.mood||p.look)?'<div class="changed"><b>Brea wrote this:</b> '+esc([p.mood,p.look==="dark"?"true-black post":p.look?"light post":""].filter(Boolean).join(" · "))+'</div>':'')+
  (p.sending?'<div class="changed"><b>Buffer:</b> '+esc({in_factory:"waiting for its time (7 PM Toronto)",posted:"posted",held:"held",failed:"failed"}[p.sending.state]||p.sending.state)+(p.sending.last_error?' · '+esc(p.sending.last_error):'')+'</div>':'')+
  (p.coming_soon.length?'<div class="soon">Unticked on the live list, so “Coming soon”: '+esc(p.coming_soon.join(", "))+'</div>':'')+
  (p.blockers.length&&!decided?'<ul class="block">'+p.blockers.map(function(x){return '<li>'+esc(x)+'</li>'}).join("")+'</ul>':'')+
  (decided?'<div class="done">'+(p.status==="scheduled"?'Approved · <b>Scheduled</b> for '+esc(when(p.planned_at))+' — in the Factory, not sent (Buffer OFF).':p.status==="skipped"?'Skipped. It will never be posted.':'Changes asked'+(p.last_decision&&p.last_decision.note?': “'+esc(p.last_decision.note)+'”':'')+'. Live redrafting is a later step.')+'</div>':
   '<div class="btns"><button class="btn gold" data-m="approve"'+(canApprove?'':' disabled')+' title="'+(isPh?'A placeholder can\'t be approved':!p.shown?'Look at this post first':p.blockers.length?'See what it\'s waiting for':'Approve this exact version')+'">Approve</button><button class="btn line" data-m="skip">Skip</button><button class="btn line" data-m="changes">Send changes</button></div>'+
   '<div class="chg" hidden><label class="f" for="chg'+p.id+'">What should change?</label><textarea id="chg'+p.id+'" maxlength="2000" placeholder="A short note"></textarea><div class="btns"><button class="btn gold small" data-m="sendchg">Send changes</button></div></div>'+
   (!p.shown?'<div class="hint">Shown once it has been fully on screen for 2 seconds'+(isVid?' and the video has started':'')+'.</div>':''))+
 '</article>';
}

/* ---------- "shown": fully on screen for 2 s (a video must also have started) ---------- */
function watch(){
 var s=$("#studio");
 io=new IntersectionObserver(function(es){es.forEach(function(e){
  var card=e.target,id=+card.getAttribute("data-post"),p=find(id);if(!p)return;
  var need=Math.min(.98,(s.clientHeight/Math.max(1,e.boundingClientRect.height))*.95);
  var vid=$("video",card);
  if(vid){if(e.intersectionRatio>.5){var pr=vid.play();if(pr&&pr.catch)pr.catch(function(){})}else vid.pause()}
  if(p.shown||sent[id+":"+p.version])return;
  if(e.intersectionRatio>=need){if(!timers[id])timers[id]=setTimeout(function(){timers[id]=null;tryShown(id)},SHOWN_MS)}
  else if(timers[id]){clearTimeout(timers[id]);timers[id]=null}
 })},{root:s,threshold:[0,.25,.5,.6,.7,.8,.9,.95,.98,1]});
 $$(".ig",s).forEach(function(c){io.observe(c)});
 $$("video",s).forEach(function(v){v.addEventListener("playing",function(){var id=+v.getAttribute("data-post");played[id]=true;if(timers[id]===null||timers[id]===undefined)tryShownLater(id)})});
}
function tryShownLater(id){/* a video that starts after its 2 s on screen counts once it plays while still on screen */
 var c=$('#studio .ig[data-post="'+id+'"]');if(!c)return;var r=c.getBoundingClientRect(),s=$("#studio").getBoundingClientRect();
 if(r.top>=s.top-2&&r.bottom<=s.bottom+2)setTimeout(function(){tryShown(id)},SHOWN_MS)}
function tryShown(id){var p=find(id);if(!p||p.shown)return;var c=$('#studio .ig[data-post="'+id+'"]');
 if(c&&c.getAttribute("data-video")==="1"&&!played[id])return;
 var k=id+":"+p.version;if(sent[k])return;sent[k]=1;
 SB().POST("/api/marketing/posts/"+id+"/shown",{version:p.version}).then(function(){p.shown=true;updateShown(p)}).catch(function(e){sent[k]=0;SB().fail(e)})}
function updateShown(p){var a=$('#studio article[data-id="'+p.id+'"]');if(a){var h=$(".hint",a);if(h)h.remove();var ap=$('[data-m="approve"]',a);if(ap&&!p.blockers.length&&p.status==="ready"){ap.disabled=false;ap.title="Approve this exact version"}}
 var posts=D.batch.posts,n=posts.filter(function(x){return x.shown}).length,ready=posts.filter(function(x){return x.status==="ready"}).length,all=$("#stAll");
 if(all&&ready){all.disabled=n<posts.length;all.textContent="Approve all ("+n+" of "+posts.length+" shown)"}
 var end=$("#studio .st-end");if(end)end.textContent=n===posts.length?"Every post has been shown.":"Every post has been shown? Not yet: "+n+" of "+posts.length+"."}
function stopWatching(){if(io){io.disconnect();io=null}Object.keys(timers).forEach(function(k){clearTimeout(timers[k])});timers={};played={}}
function find(id){return D&&D.batch?D.batch.posts.filter(function(p){return p.id===id})[0]:null}

/* ---------- taps ---------- */
function click(e){var b=e.target.closest("[data-m]");if(!b)return;var m=b.getAttribute("data-m"),a=b.closest("article"),p=a?find(+a.getAttribute("data-id")):null;
 if(m==="close")return close();
 if(m==="live")return liveList();
 if(m==="more"){var c=b.closest(".cap");$(".c-short",c).hidden=true;$(".c-full",c).hidden=false;return}
 if(m==="cmp"){var x=$(".cmp",b.parentNode);x.hidden=!x.hidden;return}
 if(m==="snd"){var v=$("video",b.closest(".mbox"));v.muted=!v.muted;b.textContent=v.muted?"🔇":"🔊";return}
 if(m==="full")return full(b.getAttribute("data-a"),b.getAttribute("data-s")==="1");
 if(m==="fullx"){var f=$("#reelFull");if(f)f.remove();return}
 if(m==="changes"){var g=$(".chg",a);g.hidden=!g.hidden;if(!g.hidden)$("textarea",g).focus();return}
 if(m==="approve")return decide(p,"approve","");
 if(m==="skip")return decide(p,"skip","");
 if(m==="sendchg"){var t=$("textarea",a).value.trim();if(!t){SB().toast("Write what should change.");return}return decide(p,"changes",t)}
 if(m==="all")return approveAll();
}
function decide(p,dec,note){if(!p)return;
 SB().POST("/api/marketing/posts/"+p.id+"/decide",{version:p.version,fingerprint:p.fingerprint,decision:dec,note:note}).then(function(r){
  SB().toast(dec==="approve"?"Approved. Scheduled in the Factory (nothing sent).":dec==="skip"?"Skipped. It will never be posted.":r.new_version?"Changes sent. Version "+r.new_version+" is ready to look at.":"Changes asked.");
  return refresh(true)}).catch(function(e){SB().fail(e);refresh(true)})}
function approveAll(){var items=D.batch.posts.filter(function(p){return p.status==="ready"}).map(function(p){return {post_id:p.id,version:p.version,fingerprint:p.fingerprint}});
 SB().POST("/api/marketing/batches/"+D.batch.id+"/approve-all",{items:items}).then(function(r){
  SB().toast(r.approved.length+" approved and scheduled in the Factory. "+(r.not_approved.length?r.not_approved.length+" couldn't be approved (see each post).":""));
  return refresh(true)}).catch(function(e){SB().fail(e);refresh(true)})}
function full(sha,sound){var s=$("#studio"),d=document.createElement("div");d.id="reelFull";d.setAttribute("role","dialog");d.setAttribute("aria-label","Reel, full screen");
 d.innerHTML='<div class="rf"><video src="'+media(sha)+'" playsinline controls autoplay'+(sound?'':' muted')+'></video><button class="btn line small" data-m="fullx">Close</button></div>';s.appendChild(d);$("button",d).focus()}

/* ---------- the live list (Dee ticks what's really live; until then nothing counts as live) ---------- */
function liveList(){if(!live()){info();return}
 SB().GET("/api/marketing").then(function(d){D=d;var lv=d.live||[],last="";
  SB().sheet('<div class="kicker">Marketing wing · The BOSS</div><h2 id="shT">Live list</h2><p>This list alone decides what\'s live. Ticked = live. Unticked = “Coming soon”: a post that mentions it must say “Coming soon”, or it can\'t be approved. Launch features start ticked; untick one if it slips.</p>'+
   lv.map(function(x){var g=x.section!==last?'<h3>'+esc(x.section)+'</h3>':'';last=x.section;
    return g+'<div class="row2"><div class="l"><b>'+esc(x.label)+'</b><span>'+esc(x.source)+'</span></div><button class="sw" role="switch" aria-checked="'+!!x.ticked+'" aria-label="'+esc(x.label)+' is live" data-mkt="tick" data-k="'+esc(x.key)+'"></button></div>'}).join(""))}).catch(SB().fail)}
document.addEventListener("click",function(e){var b=e.target.closest('[data-mkt="tick"]');if(!b)return;var on=b.getAttribute("aria-checked")!=="true";
 SB().POST("/api/marketing/live/"+encodeURIComponent(b.getAttribute("data-k")),{ticked:on}).then(function(){b.setAttribute("aria-checked",String(on));SB().load("marketing");if(openNow)refresh(true)}).catch(SB().fail)});

function draft(){if(!live()){info();return}
 SB().POST("/api/marketing/week",{}).then(function(r){SB().toast(r.label+" drafted. Brea's heads-up is ready.");return SB().load("marketing")}).then(open).catch(SB().fail)}
function info(){SB().sheet('<div class="kicker">Marketing wing</div><h2 id="shT">Nothing leaves the Factory</h2><p>Approved posts are <b>Scheduled</b> inside the Factory only. MARKETING_BUFFER is OFF, and sending to Buffer isn\'t built yet, so no real post can go out.</p><p>Every post needs your tap on its exact version (its fingerprint). Brea can never approve. Videos are finished Brea videos used whole; placeholders say “PLACEHOLDER — real Brea clip coming” and can\'t be approved.</p>'+(live()?'':'<p><b>DEMO</b> has no posts: switch to LIVE to see the week.</p>'))}

document.addEventListener("keydown",function(e){if(e.key!=="Escape"||!openNow)return;var f=$("#reelFull");if(f){f.remove();e.stopImmediatePropagation();return}
 if(document.querySelector(".sheet.on"))return;e.stopImmediatePropagation();close()},true);

window.MKT={room:room,studio:open,liveList:liveList,mktDraft:draft,mktInfo:info,isOpen:function(){return openNow},close:close};
})();
