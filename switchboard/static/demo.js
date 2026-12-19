/* DEMO mode: sample data only, made up. Same shapes as the live switchboard API, so the rooms work the same.
   Nothing here reads real files or calls any server. In DEMO most switches are pretend-ON so every room shows. */
(function(){
"use strict";
var T=function(m){return new Date(Date.now()-m*60000).toISOString()};
var LANES=[
 {key:"FACTORY_SCRAP",name:"Factory scrap",folder:"FACTORY_SCRAP",unlocked:true,goal:"Safe place to try jobs",progress_live:60,progress_built:90},
 {key:"BREA_FACTORY",name:"Factory",folder:"BREA_FACTORY",unlocked:false,goal:"Switchboard live by Move Day",progress_live:10,progress_built:70},
 {key:"BREA3",name:"Brea 3",folder:"BREA3",unlocked:false,goal:"Brea runs Dee's day",progress_live:72,progress_built:88},
 {key:"BOSS_REBUILD",name:"The BOSS",folder:"BOSS_REBUILD",unlocked:false,goal:"Every salon on the new app",progress_live:55,progress_built:80},
 {key:"BREA_EXECUTIVE_SITE",name:"askbrea.com",folder:"BREA_EXECUTIVE_SITE",unlocked:false,goal:"Sign-ups to onboarding",progress_live:80,progress_built:90},
 {key:"BEOS_PLATFORM",name:"BEOS platform",folder:"BEOS_PLATFORM",unlocked:false,goal:"Retire old services",progress_live:30,progress_built:40},
 {key:"BREA_PHONE",name:"Brea phone",folder:"BREA_PHONE",unlocked:false,goal:"Phone line answered by Brea",progress_live:5,progress_built:25},
 {key:"EMPIRE_COMMAND",name:"Empire command",folder:"EMPIRE_COMMAND",unlocked:false,goal:"One source of truth",progress_live:90,progress_built:95}];
LANES.forEach(function(l){l.kind="lane";l.state="open"});
LANES.splice(1,0,{key:"P_HOLIDAY_CARDS",name:"Holiday cards",folder:"FACTORY_PROJECTS/holiday-cards",unlocked:true,kind:"project",state:"open",goal:"Sample project",progress_live:0,progress_built:20});
LANES.push({key:"BOSS_CUSTOMER_LANE",name:"BOSS Customer Lane",folder:"BOSS_CUSTOMER_LANE",unlocked:false,kind:"lane",state:"open",goal:"",progress_live:0,progress_built:0});
var SW={};["INTAKE","ALERTS_TO_BREA","NIGHT_BACKUP","NIGHT_CLEANUP","SUPPORT","BENCHES","ARCHITECT","FILE_ROOM","LAUNCHERS","VAULT","REVIEW","MARKETING","MARKETING_BUFFER","BREA_VOICE","STATUS_BOARD","DOOR_BREA3","DOOR_BOSS_REBUILD","DOOR_BREA_EXECUTIVE","DESIGN_ROOM","SUPPORT_CHAT","SUPPORT_EMAIL","WATCHDOG","FALLBACK_ALERTS","BREA_SEES_ALL","KEYS_ROOM"].forEach(function(k){SW[k]={on:["ARCHITECT","MARKETING","MARKETING_BUFFER","BREA_VOICE","DOOR_BREA3","DOOR_BOSS_REBUILD","DOOR_BREA_EXECUTIVE"].indexOf(k)<0}});
var D={
 switches:SW, lanes:LANES, agent_online:true, agent:{agent:"aurora",version:"1.0 (demo)"},
 aurora:{at:T(0),data:{ram:{total_gb:64,used_gb:41.2,used_pct:64},vram:[{name:"Sample GPU",used_mb:18400,total_mb:24576,util_pct:71}],
  disks:[{drive:"C:\\",total_gb:927.5,free_gb:338.3,used_pct:63.5},{drive:"D:\\",total_gb:1863,free_gb:1862.8,used_pct:0.1}],
  avatar:{running:true,private_gb:6.4,working_set_gb:3.1},benches_running:[],
  processes:[{pid:1111,name:"sample_game.exe",rss_mb:3100},{pid:2222,name:"chrome.exe",rss_mb:1400},{pid:3333,name:"python.exe",rss_mb:220}],
  ports:[{ip:"127.0.0.1",port:8080,pid:4444,name:"sample_stream.exe"},{ip:"127.0.0.1",port:8765,pid:5555,name:"python.exe"}],
  git:{FACTORY_SCRAP:{git:false},BREA3:{git:true,branch:"main",ahead:0,behind:0,modified:1,untracked:2},BOSS_REBUILD:{git:true,branch:"main",ahead:0,behind:0,modified:1,untracked:1},BREA_FACTORY:{git:true,branch:"master",ahead:3,behind:0,modified:0,untracked:0}},
  file_roots:["FACTORY_SCRAP","BREA_FACTORY","BREA3","BOSS_REBUILD","BREA_EXECUTIVE_SITE","BEOS_PLATFORM","BREA_PHONE","EMPIRE_COMMAND"],
  claude:{live:[{name:"Factory build",lane:"BREA_FACTORY",status:"busy",kind:"interactive"},{name:"BOSS rebuild",lane:"BOSS_REBUILD",status:"idle",kind:"interactive"}],saved:[{folder:"C--Users-Sample-Desktop-BREA3",sessions:12},{folder:"C--Users-Sample-Desktop-BOSS-REBUILD",sessions:9}]},
  night:{summary:"# Morning summary (sample)\n- Backup (avatar lane): OK at 03:41, 3 new, 1 changed; D: 1862.6 GB free\n- Cleanup report: 3 old logs, 1 leftover test database, 2 archive candidates (nothing moved)\n- Watch: RAM peak 71%, VRAM peak 80%, avatar memory steady at 6.4 GB\n- Nothing needs you before 9.",
   cleanup:"# Cleanup report (sample, REPORT ONLY)\n- Old log: BREA_FACTORY\\factory_orchestrator.log (18 MB, 90 days)\n- Leftover test database folder: brea3_test_pg_abc (owner gone)\n- Archive candidate: switchboard_mockup_3d (not opened in 30 days)\nNothing is moved or deleted without an approval.",
   watch:{ram_pct:64,vram_pct:75,c_free_gb:338,avatar_private_gb:6.4}}}},
 activity:[{at:T(1),actor:"agent",kind:"agent.connected",subject:"agent"},{at:T(3),actor:"boss_hq",kind:"lead.arrived",subject:"lead:3"},{at:T(9),actor:"dee",kind:"approval.approved",subject:"approval:2"},{at:T(20),actor:"agent",kind:"job.verified",subject:"job:5"}],
 leads:[
  {id:1,source:"boss_hq",business:"The BOSS",kind:"contact",name:"Sample Salon A",email:"a***@example.test",stage:"new",history:[{at:T(30),stage:"new",actor:"boss_hq",note:"arrived"}]},
  {id:2,source:"brea_hq",business:"askbrea.com",kind:"reserve",name:"Sample Person B",email:"b***@example.test",stage:"replied",history:[{at:T(600),stage:"new",actor:"brea_hq",note:"arrived"},{at:T(400),stage:"replied",actor:"dee",note:""}]},
  {id:3,source:"boss_hq",business:"The BOSS",kind:"contact",name:"Sample Spa C",email:"c***@example.test",stage:"onboarding",history:[{at:T(3000),stage:"new",actor:"boss_hq",note:"arrived"},{at:T(2000),stage:"replied",actor:"dee",note:""},{at:T(100),stage:"onboarding",actor:"dee",note:"call booked"}]},
  {id:4,source:"brea_hq",business:"askbrea.com",kind:"waitlist",name:"Sample Studio D",email:"d***@example.test",stage:"live",history:[{at:T(9000),stage:"new",actor:"brea_hq",note:""},{at:T(50),stage:"live",actor:"dee",note:"first week done"}]}],
 ideas:[{id:9001,text:"Sample idea: a holiday card sale for the salon (demo)",source:"typed",created_at:new Date(Date.now()-86400000).toISOString(),handed_at:null}],
 approvals:[
  {id:7,kind:"approve",status:"pending",subject_type:"job",title:"Run job 6 on Factory scrap: tidy the sample notes",summary:"The architect wants to run a Claude Code job in the Factory scrap lane: tidy the sample notes. It must produce notes/tidy.md.",details:{lane:"FACTORY_SCRAP",expected_artifact:"notes/tidy.md"},readback:"Approval 7: Run job 6 on Factory scrap: tidy the sample notes.",changes_code:true,created_by:"architect",created_at:T(12)},
  {id:8,kind:"critical",status:"pending",subject_type:"case_code",title:"Code change for case 2",summary:"Support case 2 (Sample Salon) needs a code change. Plan: fix the booking hours query.",details:{business:"Sample Salon"},readback:"Approval 8: Code change for case 2.",changes_code:true,created_by:"factory",created_at:T(5)}],
 recent:[],
 businesses:["Sample Salon","Sample Spa"],
 cases:{"Sample Salon":[
  {id:1,business:"Sample Salon",platform:"The BOSS",reporter:"owner",title:"Booking page shows wrong hours",step:1,status:"open",plan:"",proof:"",steps:[{at:T(90),step:1,stage:"opened",action:"Case opened",result:"Booking page shows wrong hours",actor:"dee"}]},
  {id:2,business:"Sample Salon",platform:"The BOSS",reporter:"staff",title:"Receipt total off by tax",step:4,status:"waiting_approval",plan:"fix the booking hours query",proof:"",steps:[{at:T(300),step:1,stage:"opened",action:"Case opened",result:"",actor:"dee"},{at:T(200),step:4,stage:"investigate",action:"read the sale lines",result:"tax added twice",actor:"dee"},{at:T(100),step:4,stage:"test_copy",action:"reproduced on a copy",result:"same",actor:"dee"},{at:T(60),step:4,stage:"plan",action:"fix the booking hours query",result:"",actor:"dee"},{at:T(5),step:4,stage:"approval",action:"ask Dee",result:"waiting for approval 8",actor:"dee"}]}],
  "Sample Spa":[{id:3,business:"Sample Spa",platform:"Brea 3",reporter:"owner",title:"Phone notifications stopped",step:1,status:"open",plan:"",proof:"",steps:[{at:T(40),step:1,stage:"opened",action:"Case opened",result:"",actor:"dee"}]}]},
 playbook:{status:"DRAFT - needs Dee's review",active:false,fixes:[{id:"SF1",platform:"The BOSS",problem:"Wrong opening hours",safe_fix:"Read the hours back to the owner; nothing changed by the Factory."}]},
 jobs:[
  {id:5,lane:"FACTORY_SCRAP",lane_name:"Factory scrap",title:"Write the sample welcome page",prompt:"Write welcome.html",expected_artifact:"site/welcome.html",origin:"dee",status:"verified",verdict:"Artifact verified: site/welcome.html",report:"Made site/welcome.html with the gold header and a short welcome.\nPREVIEW: http://127.0.0.1:8770/sample",changed_files:["site/welcome.html"],previews:["http://127.0.0.1:8770/sample"],screenshots:["shots/welcome.png"],session_id:"sess-demo05",bench:null},
  {id:6,lane:"FACTORY_SCRAP",lane_name:"Factory scrap",title:"Tidy the sample notes",prompt:"Tidy notes",expected_artifact:"notes/tidy.md",origin:"architect",status:"awaiting_approval",report:"",changed_files:[],previews:[],screenshots:[],bench:null},
  {id:4,lane:"FACTORY_SCRAP",lane_name:"Factory scrap",title:"Draft the price list",prompt:"Draft prices",expected_artifact:"prices.md",origin:"dee",status:"parked",report:"Half way: three of six prices drafted.",session_id:"sess-demo04",changed_files:[],previews:[],screenshots:[],bench:null}],
 output:{},
 launchers:[{file:"avatar_start",kind:"avatar",name:"Start Brea",banned:false,note:"Starts her signalling server, then her, then the watchdog. Starting her clears the watchdog's restart limits and GAVE_UP."},
  {file:"avatar_stop",kind:"avatar",name:"Stop Brea",banned:false,note:"Sets PAUSE (so the watchdog leaves her alone), then stops her and her signalling server, by PID."},
  {file:"avatar_restart",kind:"avatar",name:"Restart Brea",banned:false,note:"Stop, confirm she's gone, then start. At most once every 15 minutes. Starting her clears the watchdog's restart limits and GAVE_UP."},
  {file:"Start_Factory.bat",name:"Start_Factory",banned:true,note:"Permanently banned."}],
 runs:[],
 files:{"":[{name:"notes",dir:true},{name:"site",dir:true},{name:"readme.md",dir:false,size:120}],"notes":[{name:"ideas.md",dir:false,size:300}],"site":[{name:"welcome.html",dir:false,size:900}]},
 filetext:{"readme.md":"# Factory scrap (sample)\nA safe lane for trying jobs.","notes/ideas.md":"- sample idea one\n- sample idea two","site/welcome.html":"<h1>Welcome (sample)</h1>"},
 vault:[], architect:{on:false,cap_usd:0,spent_usd:0,model:"claude-opus-5-5"}
};
var nextId=100;
function busyIn(k){return D.jobs.filter(function(j){return j.lane===k&&["queued","running","pausing"].indexOf(j.status)>=0}).length}
function areaList(){return D.lanes.filter(function(l){return l.state!=="archived"}).map(function(l){var o={};for(var k in l)o[k]=l[k];o.busy=busyIn(l.key);o.note=l.unlocked?"":"locked - needs Dee's OK to unlock";return o}).sort(function(a,b){return (b.unlocked-a.unlocked)||(a.name<b.name?-1:1)})}
/* the same rules as app/titles.py */
var LEAD=/^(?:(?:hey|hi|hello|ok|okay|so|brea|claude|please|kindly|now|just|also|then|can you|could you|would you|will you|can we|could we|i want you to|i need you to|i'd like you to|i would like you to|i want to|i need to|i want|i need|i'd like|we need to|we should|let's|lets|you should|go ahead and|make sure to|try to|help me to|help me)\b[\s,:;.!-]*)+/i;
var TAIL="a an the and or to of for in on at with by from that this so it is as but into my your our".split(" ");
function autoTitle(p){var t=String(p||"").replace(/```[\s\S]*?```/g," ").replace(/^\s*EXPECTED_ARTIFACT:.*$/gim," "),l=t.split("\n").map(function(x){return x.replace(/^[\s#>*\-•=_]+|[\s#>*\-•=_]+$/g,"")}).filter(function(x){return /[A-Za-z0-9]{2}/.test(x)})[0]||"";
 l=l.replace(/https?:\/\/\S+/g,"").replace(/[`*_"“”]+/g,"").replace(LEAD,"").trim().split(/(?<=[a-z0-9)])[.!?;:](?:\s|$)/)[0];
 var w=l.split(/\s+/).filter(Boolean).slice(0,6);while(w.length>2&&TAIL.indexOf(w[w.length-1].toLowerCase().replace(/,/g,""))>=0)w.pop();
 var s=w.join(" ").replace(/^[ ,.;:!?-]+|[ ,.;:!?-]+$/g,"").slice(0,60);return s?s.charAt(0).toUpperCase()+s.slice(1):"Untitled job"}
function err(status,message){var e=new Error(message);e.status=status;throw e}
function on(k){return D.switches[k]&&D.switches[k].on}
function need(k){if(!on(k))err(409,"Switch off")}
function job(id){return D.jobs.filter(function(j){return j.id===id})[0]}
function board(){var b={1:null,2:null,3:null};D.jobs.forEach(function(j){if((j.status==="running"||j.status==="pausing")&&j.bench)b[j.bench]=j});
 var q=D.jobs.filter(function(j){return j.status==="queued"});q.forEach(function(j,i){j.position=i+1;j.waiting="waiting for a bench"});
 return {cap:3,benches:b,queue:q,shelf:D.jobs.filter(function(j){return j.status==="parked"||j.status==="paused"}),
  awaiting_approval:D.jobs.filter(function(j){return j.status==="awaiting_approval"}),
  review:D.jobs.filter(function(j){return ["verified","unverified","failed"].indexOf(j.status)>=0}),
  done:D.jobs.filter(function(j){return ["approved_review","sent_back","stopped","rejected"].indexOf(j.status)>=0})}}
var SAMPLE_LINES=["Reading the lane","[tool] Read notes/ideas.md","Planning the change","[tool] Write out/result.md","Checking the file","[result] Done. Wrote the expected file."];
function dispatch(){var busy={};D.jobs.forEach(function(j){if(j.status==="running"||j.status==="pausing")busy[j.bench]=1});
 for(var b=1;b<=3;b++){if(busy[b])continue;var q=D.jobs.filter(function(j){return j.status==="queued"})[0];if(!q)break;q.status="running";q.bench=b;q.started=Date.now();D.output[q.id]=[];busy[b]=1}}
setInterval(function(){D.jobs.forEach(function(j){if(j.status!=="running"&&j.status!=="pausing")return;var o=D.output[j.id]=D.output[j.id]||[];
 if(j.status==="pausing"&&o.length%2===0){j.status="paused";j.bench=null;j.session_id=j.session_id||"sess-demo"+j.id;return}
 if(o.length<SAMPLE_LINES.length){o.push({id:o.length+1,at:new Date().toISOString(),line:SAMPLE_LINES[o.length]})}
 else{j.status="verified";j.verdict="Artifact verified: "+j.expected_artifact+" (demo)";j.report="Done (demo). Wrote "+j.expected_artifact+".";j.changed_files=[j.expected_artifact];j.session_id=j.session_id||"sess-demo"+j.id;j.bench=null;dispatch()}})},1500);
function approval(id){return D.approvals.filter(function(a){return a.id===id})[0]}
function decide(a,status){a.status=status;D.approvals=D.approvals.filter(function(x){return x!==a});D.recent.unshift(a);
 if(a.subject_type==="job"){var j=D.jobs.filter(function(x){return x.approval_id===a.id||("Run job "+x.id+" ").length&&a.title.indexOf("Run job "+x.id+" ")===0})[0];if(j){j.status=status==="approved"?"queued":"rejected";dispatch()}}
 if(a.subject_type==="project_archive"){var al=D.lanes.filter(function(l){return l.key===a.details.area})[0];if(al)al.state=status==="approved"?"archived":"open"}
 if(a.subject_type==="launcher"){var r=D.runs.filter(function(x){return x.approval_id===a.id})[0];if(r)r.status=status==="approved"?"done":"rejected";if(r&&status==="approved")r.result="Started (demo, nothing really ran)."}
 if(a.subject_type==="case_code"){Object.keys(D.cases).forEach(function(b){D.cases[b].forEach(function(c){if(c.status==="waiting_approval"&&a.title.indexOf("case "+c.id)>0){c.status="open";c.steps.push({at:new Date().toISOString(),step:4,stage:"approval",action:"Approval "+a.id+" "+status,result:status,actor:"dee"})}})})}}
function dayIso(n){var d=new Date();d.setDate(d.getDate()+n);return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")}
function demoDates(){return [["d1",-2,"Sample: health check per business","BOSS rebuild (core)","Lane","behind"],["d2",0,"Sample: Factory Step 1, watching","Factory","Factory","on_track"],
 ["d3",2,"Sample: BOSS go/no-go","Empire","","on_track"],["d4",5,"Sample: demo click-throughs","BOSS rebuild (core)","Dee","on_track"],["d5",-5,"Sample: Amazon account made","BOSS rebuild (core)","Dee","done"],
 ["d6",9,"Sample: Brea 3 checklist brought up to date","Brea 3","Lane","on_track"]].map(function(x){return {id:x[0],date:dayIso(x[1]),what:x[2],lane:x[3],owner:x[4],state:x[5],source:"sample",kind:"sample",dee:x[4]==="Dee"}})}
function demoBoard(){return {at:new Date().toISOString(),stale:false,review_waiting:on("REVIEW")?inboxItems().length:0,chats_not_tied:2,lanes:[
 {key:"BOSS_REBUILD",name:"BOSS rebuild (core)",bars:[{proven:3,live_waiting:7,total:12,file:"GAP_BUILD_PROGRESS.md (sample)",stale:false}],flipped_since_last:1,
  newest:{title:"Sample: calendar round handoff",file:"sample.md"},commits:[{sha:"abc1234",subject:"Sample: fix the calendar"}],waiting_on_dee:[{line:"Sample: areas 0-9 click-through pending (Dee)",file:"GAP_BUILD_PROGRESS.md"}],
  unconfirmed:[{title:"Sample: remove Coming soon",date:"2026-12-13"}],git:{branch:"main",ahead:1,behind:0,modified:2,untracked:0},chats:[{name:"BOSS rebuild (sample)",last:["Sample line one.","Sample line two."]}]},
 {key:"BREA3",name:"Brea 3",bars:[{proven:65,live_waiting:0,total:189,file:"BREA3_REBUILD_CHECKLIST.md (sample)",stale:true,updated:"2026-11-23"}],newest:null,commits:[],waiting_on_dee:[],unconfirmed:[],chats:[]},
 {key:"WEBSITE_DESIGN",name:"Website design",bars:[],commits:[],waiting_on_dee:[],unconfirmed:[],chats:[]}],
 summary:{briefing_lines:["Sample: BOSS rebuild (core): 3 of 12 proven, 7 live waiting on your click-through.","Sample: Brea 3: 65 of 189 proven (checklist last updated 2026-11-23)."]}}}
function demoCommand(){var ds=demoDates(),t=dayIso(0),cols={};ds.forEach(function(i){var c=cols[i.lane]=cols[i.lane]||{lane:i.lane,due_today:[],coming_up:[],late:[],waiting_on_dee:[]};if(i.state==="done")return;
 if(i.date===t)c.due_today.push(i);else if(i.date<t)c.late.push(i);else c.coming_up.push(i)});
 if(cols["BOSS rebuild (core)"])cols["BOSS rebuild (core)"].waiting_on_dee.push("Sample: areas 0-9 click-through pending (Dee)");
 return {today:t,columns:Object.keys(cols).map(function(k){return cols[k]}),review_waiting:0,nudges:[{kind:"late",what:"Sample: health check per business",lane:"BOSS rebuild (core)"}]}}
function inboxItems(){var out=D.approvals.map(function(a){return {kind:"approval",id:a.id,title:a.title,summary:a.summary,from:a.created_by,changes_code:a.changes_code,status:a.status,at:a.created_at,link:"/r/a"+a.id,approval:a}});
 if(on("BENCHES"))board().review.forEach(function(j){out.push({kind:"job",id:j.id,title:j.title,summary:(j.report||"").slice(0,300),from:j.lane_name||j.lane,changes_code:true,status:j.status,at:j.created_at,link:"/r/j"+j.id,job:j})});return out}
function mkApproval(kind,type,title,summary,changes){var id=nextId++;var a={id:id,kind:kind,status:"pending",subject_type:type,title:title,summary:summary,details:{},readback:"Approval "+id+": "+title+".",changes_code:!!changes,created_by:"factory",created_at:new Date().toISOString()};D.approvals.push(a);return a}

window.DEMO_API=function(method,path,body){
 var u=new URL(path,"http://demo"),p=u.pathname,q=u.searchParams,m;
 body=body||{};
 if(method==="GET"){
  if(p==="/api/me")return {signed_in:true};
  if(p==="/api/state")return {switches:D.switches,agent_online:D.agent_online,agent:D.agent,aurora:D.aurora,approvals_waiting:D.approvals.length,review_waiting:on("REVIEW")?inboxItems().length:0,lanes:areaList()};
  if(p==="/api/activity")return D.activity;
  if(p==="/api/leads"){need("INTAKE");return D.leads}
  if(p==="/api/approvals")return {pending:D.approvals,recent:D.recent};
  if(p==="/api/problems")return [{id:1,app:"boss",error_type:"TypeError (sample)",route:"/clients/:id",status:"open",businesses:3,reports:7,last_seen:new Date().toISOString()}];
  if(p==="/api/support/contacts")return [{business:"Sample Studio",app:"boss",owner_name:"Sample Owner",email:"owner@sample.example",phone:""}];
  if(p==="/api/design"){need("DESIGN_ROOM");return {note:"",specs:[{lane:"FACTORY_SCRAP",lane_name:"Factory scrap",path:"specs/sample_spec.md (demo)"}],designs:[{lane:"P_HOLIDAY_CARDS",lane_name:"Holiday cards",path:"home_mockup.html (demo)"}]}}
  if(p==="/api/board"){need("STATUS_BOARD");return demoBoard()}
  if(p==="/api/command"){need("STATUS_BOARD");return demoCommand()}
  if(p==="/api/calendar"){need("STATUS_BOARD");return {today:dayIso(0),items:demoDates()}}
  if(p==="/api/review"){need("REVIEW");return {items:inboxItems(),recent:D.recent}}
  if(p==="/api/ideas"){need("STATUS_BOARD");var iq=(q.get("q")||"").toLowerCase();return D.ideas.filter(function(i){return !iq||i.text.toLowerCase().indexOf(iq)>=0}).slice().reverse()}
  if(p==="/api/brea/spend")return {brain_on:on("ARCHITECT"),voice_on:false,cap_usd:40,support_reserve_usd:10,talk_limit_usd:30,spent_usd:0,by_kind:{},everyday_model:"claude-sonnet-5-5",deep_model:"claude-opus-5-5"};
  if(p==="/api/brea/gaps")return {on:on("BREA_SEES_ALL"),gaps:[]};
  if(p==="/api/brea/knows")return {on:on("BREA_SEES_ALL"),knows:null};
  if(p==="/api/keys")return {on:on("KEYS_ROOM"),ready:false,pin_set:false,slots:[],locked:false};
  if(p.indexOf("/api/switches/")===0&&p.slice(-8)==="/explain")return {on:on("BREA_SEES_ALL"),text:""};
  if(p==="/api/support/businesses"){need("SUPPORT");return D.businesses}
  if(p==="/api/support/cases"){need("SUPPORT");return D.cases[q.get("business")]||[]}
  if(p==="/api/support/playbook")return D.playbook;
  if(p==="/api/benches"){need("BENCHES");return board()}
  if((m=p.match(/^\/api\/jobs\/(\d+)\/output$/))){var o=D.output[+m[1]]||[],after=+(q.get("after")||0);return o.filter(function(x){return x.id>after})}
  if((m=p.match(/^\/api\/jobs\/(\d+)$/)))return job(+m[1]);
  if(p==="/api/launchers")return {on:on("LAUNCHERS"),launchers:D.launchers,runs:D.runs,
   fingerprints:{"brea_start.ps1":{pinned:"ab9106520ce1fd12",on_disk:"ab9106520ce1fd12",match:true},"brea_stop.ps1":{pinned:"e59bc6622d0c9d52",on_disk:"e59bc6622d0c9d52",match:true}}};
  if(p==="/api/briefing")return {on:on("ALERTS_TO_BREA"),utc_hour:11,summary:{lines:["Backup: OK at 03:41 (3 new, 1 changed, 0 removed at the source; 0.2 GB; 4 min); D: 1862.6 GB free (sample)",
   "Cleanup report ready (nothing moved).","Cleanups waiting for your approval: 0.","Brea's avatar: running, memory 6.4 GB, watchdog restarts in 24 h: 0.",
   "Builds finished: 1 verified.","New sign-ups: 1 from boss_hq.","Support: 1 new, 0 closed, 3 open.","Waiting for you: "+D.approvals.length+" approval(s)."]}};
  if(p==="/api/files"){need("FILE_ROOM");return {root:q.get("root"),path:q.get("path")||"",entries:q.get("root")==="FACTORY_SCRAP"?(D.files[q.get("path")||""]||[]):[{name:"(sample only shows Factory scrap)",dir:false,size:0}]}}
  if(p==="/api/files/get"){need("FILE_ROOM");var t=D.filetext[q.get("path")];if(t==null)err(404,"Not in the demo");return {name:q.get("path"),data:btoa(unescape(encodeURIComponent(t))),size:t.length}}
  if(p==="/api/vault"){need("VAULT");return D.vault}
  if(p==="/api/aurora")return {online:true,status:D.aurora};
  if(p==="/api/night")return {backup_on:on("NIGHT_BACKUP"),cleanup_on:on("NIGHT_CLEANUP"),
   backup_report:on("NIGHT_BACKUP")?{ran:true,last_run:"2026-12-01T03:41:00",result:"OK",summary:"3 new, 1 changed, 0 removed at the source; 0.2 GB; 4 min (sample)",errors:[],d_free_gb:1862.6}:null,summary:D.aurora.data.night.summary,cleanup_report:on("NIGHT_CLEANUP")?D.aurora.data.night.cleanup:null,watch:D.aurora.data.night.watch};
  if(p==="/api/projects")return areaList().sort(function(a,b){return b.progress_built-a.progress_built});
  if(p==="/api/areas"){need("BENCHES");return areaList()}
  if(p==="/api/architect"){D.architect.on=on("ARCHITECT");return D.architect}
  if(p==="/api/marketing")return {on:on("MARKETING"),buffer_on:false,alerts_on:false,brand:null,batch:null,live:[],demo:true};   // the posts only show in LIVE
 } else {
  if((m=p.match(/^\/api\/switches\/(\w+)$/))){D.switches[m[1]].on=!!body.on;return {ok:true}}
  if((m=p.match(/^\/api\/leads\/(\d+)\/stage$/))){need("INTAKE");var l=D.leads.filter(function(x){return x.id===+m[1]})[0];l.stage=body.stage;l.history.push({at:new Date().toISOString(),stage:body.stage,actor:"dee",note:""});return {ok:true}}
  if((m=p.match(/^\/api\/approvals\/(\d+)\/decide$/))){var a=approval(+m[1]);if(!a)err(404,"No such approval");
   if(body.decision==="approve"&&a.kind==="critical"&&String(body.note||"").trim().length<20)err(400,"A critical approval needs a written note of at least 20 characters.");
   decide(a,body.decision==="approve"?"approved":"rejected");return {ok:true,status:a.status}}
  if(p==="/api/support/cases"){need("SUPPORT");var b=String(body.business||"").trim();if(!b||!body.title)err(400,"Business, platform, reporter and what's wrong are all needed.");
   var c={id:nextId++,business:b,platform:body.platform,reporter:body.reporter,title:body.title,step:1,status:"open",plan:"",proof:"",steps:[{at:new Date().toISOString(),step:1,stage:"opened",action:"Case opened",result:body.title,actor:"dee"}]};
   (D.cases[b]=D.cases[b]||[]).unshift(c);if(D.businesses.indexOf(b)<0)D.businesses.push(b);return c}
  if((m=p.match(/^\/api\/support\/cases\/(\d+)\/steps$/))){need("SUPPORT");var cs=(D.cases[body.business]||[]).filter(function(x){return x.id===+m[1]})[0];if(!cs)err(404,"No such case for this business.");
   if(+body.step===2)err(409,"The safe-fix playbook is a DRAFT that needs Dee's review. Step 2 is off until then.");
   if(+body.step===3){var ap=mkApproval("approve","case_step","Data change for case "+cs.id,"Support case "+cs.id+" needs a data change: "+body.action,false);cs.status="waiting_approval";cs.steps.push({at:new Date().toISOString(),step:3,stage:"approval",action:body.action,result:"waiting for approval "+ap.id,actor:"dee"});return {approval_id:ap.id}}
   cs.step=Math.max(cs.step,+body.step);cs.steps.push({at:new Date().toISOString(),step:+body.step,stage:body.stage||"",action:body.action,result:body.result||"",actor:"dee"});return {ok:true}}
  if((m=p.match(/^\/api\/support\/cases\/(\d+)\/close$/))){need("SUPPORT");var cc=(D.cases[body.business]||[]).filter(function(x){return x.id===+m[1]})[0];
   if(String(body.proof||"").trim().length<10)err(400,"A case closes only with proof (what was checked, and how it shows it's fixed).");cc.status="closed";cc.proof=body.proof;cc.steps.push({at:new Date().toISOString(),step:cc.step,stage:"closed",action:"Case closed",result:body.proof,actor:"dee"});return {ok:true}}
  if(p==="/api/jobs"){need("BENCHES");var ln=D.lanes.filter(function(x){return x.key===body.lane})[0];if(!ln)err(404,"That lane isn't on the allow-list.");if(!ln.unlocked)err(409,"The "+ln.name+" lane is locked. Only unlocked lanes take jobs.");
   if(!String(body.prompt||"").trim())err(400,"The prompt is empty.");var ea=String(body.expected_artifact||"").trim();if(!ea||ea.indexOf("..")>=0||ea.indexOf(":")>=0)err(400,"Every job needs an EXPECTED_ARTIFACT: a file path inside the lane.");
   var nj={id:nextId++,lane:ln.key,lane_name:ln.name,title:String(body.title||"").trim().slice(0,80)||autoTitle(body.prompt),prompt:body.prompt,expected_artifact:ea,origin:"dee",status:"queued",report:"",changed_files:[],previews:[],screenshots:[],bench:null};var wn=busyIn(ln.key)?"Another job is building in this area right now.":"";D.jobs.unshift(nj);dispatch();return {ok:true,job:nj.id,status:"queued",title:nj.title,warning:wn}}
  if((m=p.match(/^\/api\/jobs\/(\d+)\/control$/))){need("BENCHES");var j=job(+m[1]);
   if(body.action==="pause"){j.status="pausing"} else if(body.action==="park"){j.status="parked";j.bench=null;j.session_id=j.session_id||"sess-demo"+j.id;dispatch()} else if(body.action==="stop"){j.status="stopped";j.bench=null;dispatch()}
   else if(body.action==="resume"){j.status="queued";j.resume_session=j.session_id;dispatch()}return {ok:true}}
  if((m=p.match(/^\/api\/jobs\/(\d+)\/changes$/))){need("BENCHES");var jj=job(+m[1]);if(jj.status==="queued"||jj.status==="awaiting_approval")return {attached_to:jj.id};
   var ch={id:nextId++,lane:jj.lane,lane_name:jj.lane_name,title:("Change: "+autoTitle(body.text)).slice(0,80),prompt:body.text,expected_artifact:jj.expected_artifact,origin:"dee",status:"queued",report:"",changed_files:[],previews:[],screenshots:[],bench:null};D.jobs.unshift(ch);dispatch();return {new_job:ch.id}}
  if((m=p.match(/^\/api\/jobs\/(\d+)\/review$/))){need("REVIEW");var rj=job(+m[1]);if(body.decision==="approve"){rj.status="approved_review";return {ok:true}}
   if(String(body.note||"").trim().length<5)err(400,"Say what to change (a short note).");rj.status="sent_back";var sb={id:nextId++,lane:rj.lane,lane_name:rj.lane_name,title:("Again: "+rj.title).slice(0,80),prompt:body.note,expected_artifact:rj.expected_artifact,origin:"dee",status:"queued",resume_session:rj.session_id,report:"",changed_files:[],previews:[],screenshots:[],bench:null};D.jobs.unshift(sb);dispatch();return {ok:true,new_job:sb.id}}
  if(p==="/api/architect/plan"){need("ARCHITECT");err(402,"Monthly cap reached ($0.00 of $0.00). Raise the cap to plan more.")}
  if(p==="/api/areas/new"){need("BENCHES");var nm=String(body.name||"").replace(/\s+/g," ").trim().slice(0,60),sf=nm.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"").slice(0,40);
   if(!sf||/key|secret|token|credential/.test(sf))err(400,"That name can't be used for a project folder. Try plain words, like “Holiday gift cards”.");var ky="P_"+sf.toUpperCase().replace(/-/g,"_");
   if(D.lanes.some(function(l){return l.key===ky}))err(409,"There's already a project called "+sf+".");var np={key:ky,name:nm,folder:"FACTORY_PROJECTS/"+sf,unlocked:true,kind:"project",state:"open",goal:"",progress_live:0,progress_built:0};D.lanes.push(np);return np}
  if((m=p.match(/^\/api\/areas\/(\w+)\/archive$/))){need("BENCHES");var ar=D.lanes.filter(function(l){return l.key===m[1]})[0];if(!ar||ar.kind!=="project")err(404,"Only a project made here can be archived.");
   if(busyIn(ar.key))err(409,"A job is still working, parked or waiting in that project. Archive it when that's finished.");ar.state="archiving";var aa=mkApproval("approve","project_archive","Archive the project "+ar.name,"Move the project folder "+ar.folder+" to FACTORY_PROJECTS/_archive. Nothing is deleted.",true);aa.details={area:ar.key,folder:ar.folder};return {approval_id:aa.id}}
  if(p==="/api/brea/chat"){if(!on("ARCHITECT"))return {off:true,offers:["approvals","summary"],reply:"My planning switch is off right now, Danny, so I can't think things through with you here yet. I can take you to the Review room, or show you today's summary."};
   return {off:false,offers:["approvals","summary"],reply:"This is the demo, Danny, so I'm only a sample here. The real me answers once the switchboard is live and my switch is on."}}
  if(p==="/api/launchers/pins"){need("LAUNCHERS");err(409,"Nothing to approve: the fingerprints on disk match.")}
  if(p==="/api/architect/cap"){D.architect.cap_usd=+body.usd||0;return {ok:true}}
  if(p==="/api/launchers/run"){need("LAUNCHERS");var L=D.launchers.filter(function(x){return x.file.toLowerCase()===String(body.file).toLowerCase()})[0];if(!L||L.banned)err(403,L?L.note:"Not on the launcher allow-list.");
   var la=mkApproval("approve","launcher","Run launcher "+L.name,"Run "+L.file+" on the Aurora. "+L.note,true);var run={id:nextId++,launcher:L.file,approval_id:la.id,status:"awaiting_approval",result:""};D.runs.unshift(run);return {run_id:run.id,approval_id:la.id}}
  if(p==="/api/vault"){need("VAULT");var it={id:nextId++,envelope:body.envelope};D.vault.push(it);return {id:it.id}}
  if((m=p.match(/^\/api\/vault\/(\d+)$/))&&method==="DELETE"){need("VAULT");D.vault=D.vault.filter(function(x){return x.id!==+m[1]});return {ok:true}}
  if((m=p.match(/^\/api\/projects\/(\w+)$/))){var pl=D.lanes.filter(function(x){return x.key===m[1]})[0];pl.goal=body.goal;pl.progress_live=+body.progress_live;pl.progress_built=Math.max(+body.progress_live,+body.progress_built);return {ok:true}}
  if(p==="/api/login"||p==="/api/logout")return {ok:true};
  if(p==="/api/ideas"){need("STATUS_BOARD");var tx=String(body.text||"").trim();if(!tx)err(400,"Type or say the idea first.");var idea={id:nextId++,text:tx,source:body.source||"typed",created_at:new Date().toISOString(),handed_at:null};D.ideas.push(idea);return idea}
  if((m=p.match(/^\/api\/calendar\/(\w+)$/))){need("STATUS_BOARD");return {ok:true}}
  if(p==="/api/board/refresh"){need("STATUS_BOARD");return {ok:true,message:"Demo: nothing to read."}}
  if((m=p.match(/^\/api\/ideas\/(\d+)\/handed$/))){var hi=D.ideas.filter(function(i){return i.id===+m[1]})[0];if(hi)hi.handed_at=new Date().toISOString();return hi||{}}
 }
 err(404,"Not in the demo");
};
})();
