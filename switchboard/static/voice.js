/* Brea's voice in the Factory (Stage 1, switch BREA_VOICE). Push-to-talk: while Dee holds the mic, 16 kHz linear16
   sound goes to the switchboard (/api/brea/listen), which passes it to Deepgram Flux and sends back what it heard, so
   her words show as she speaks. Brea answers out loud one sentence at a time (/api/brea/speak, Fish), and each
   sentence shows as it's spoken. No keys ever reach this page; nothing is recorded or kept. */
window.BREA_VOICE=(function(){
"use strict";
var ws=null,ctx=null,src=null,proc=null,stream=null,ready=false,pendingFinish=false,queue=[],h=null,player=null,stopSay=false;
function stopMic(){try{if(proc){proc.disconnect();proc.onaudioprocess=null}if(src)src.disconnect();if(stream)stream.getTracks().forEach(function(t){t.stop()});if(ctx&&ctx.close)ctx.close()}catch(e){}proc=src=stream=ctx=null}
function done(){stopMic();var w=ws;ws=null;ready=false;pendingFinish=false;queue=[];if(w)try{w.close()}catch(e){}}
function listen(handlers){h=handlers;var md=navigator.mediaDevices;
 if(!md||!md.getUserMedia){h.error("This browser can't use the microphone here. Typing works.");return}
 md.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,channelCount:1}}).then(function(st){
  stream=st;ws=new WebSocket((location.protocol==="https:"?"wss:":"ws:")+"//"+location.host+"/api/brea/listen");ws.binaryType="arraybuffer";
  ws.onmessage=function(e){var m;try{m=JSON.parse(e.data)}catch(x){return}
   if(m.type==="ready"){ready=true;queue.forEach(function(b){ws.send(b)});queue=[];if(pendingFinish){ws.send(JSON.stringify({type:"finish"}));stopMic()}}
   else if(m.type==="heard")h.heard(m.transcript||"");
   else if(m.type==="final"){var hh=h;done();hh.final(m.transcript||"")}
   else if(m.type==="error"){var he=h;done();he.error(m.message||"Voice didn't work just now. Typing works.")}
   else if(m.type==="cancelled")done()};
  ws.onclose=function(e){if(ws){var hc=h;done();hc.error(e.code===4401?"Please sign in again.":"I lost the connection. Try again, or type it.")}};
  ctx=new (window.AudioContext||window.webkitAudioContext)();src=ctx.createMediaStreamSource(st);proc=ctx.createScriptProcessor(4096,1,1);
  var ratio=ctx.sampleRate/16000;
  proc.onaudioprocess=function(ev){var inp=ev.inputBuffer.getChannelData(0),n=Math.floor(inp.length/ratio),out=new Int16Array(n);
   for(var i=0;i<n;i++){var v=inp[Math.floor(i*ratio)];v=v<-1?-1:v>1?1:v;out[i]=v<0?v*0x8000:v*0x7fff}
   if(!ws||ws.readyState!==1){if(ws&&ws.readyState===0)queue.push(out.buffer);return}
   if(ready)ws.send(out.buffer);else queue.push(out.buffer)};
  src.connect(proc);proc.connect(ctx.destination);
 }).catch(function(){h.error("I couldn't use the microphone (permission). Typing works.")})}
function finish(){if(!ws)return;if(ready&&ws.readyState===1){ws.send(JSON.stringify({type:"finish"}));stopMic()}else pendingFinish=true}
function sentences(text){return (String(text).replace(/\s+/g," ").match(/[^.!?…]+[.!?…]+["')\]]*\s*|[^.!?…]+$/g)||[]).map(function(x){return x.trim()}).filter(Boolean)}
function fetchAudio(t){return fetch("/api/brea/speak",{method:"POST",credentials:"same-origin",headers:{"X-Switchboard":"1","Content-Type":"application/json"},body:JSON.stringify({text:t})})
 .then(function(r){if(!r.ok)return r.json().catch(function(){return {}}).then(function(j){throw new Error(j.message||"My voice didn't come through. The words are on the screen.")});return r.blob()})}
/* Says the reply one sentence at a time. onShow(textSoFar) as each sentence starts; onEnd() at the end; onErr(msg). */
function say(text,onShow,onEnd,onErr){stopSay=false;var parts=sentences(text),shown="",i=0,next=parts.length?fetchAudio(parts[0]):null;
 var step=function(){if(stopSay||i>=parts.length){onEnd();return}
  var cur=next;next=i+1<parts.length?fetchAudio(parts[i+1]):null;if(next)next.catch(function(){});
  cur.then(function(blob){if(stopSay){onEnd();return}var url=URL.createObjectURL(blob);player=new Audio(url);
   shown+=(shown?" ":"")+parts[i];onShow(shown);i++;
   player.onended=function(){URL.revokeObjectURL(url);step()};player.onerror=function(){URL.revokeObjectURL(url);onErr("My voice didn't play. The words are on the screen.")};
   var p=player.play();if(p&&p.catch)p.catch(function(){onErr("Tap the page once so I can talk out loud; the words are on the screen.")})
  }).catch(function(e){onErr(e.message)})};
 if(!parts.length)onEnd();else step()}
function stopAll(){stopSay=true;if(player)try{player.pause()}catch(e){}player=null;if(ws){try{ws.send(JSON.stringify({type:"cancel"}))}catch(e){}done()}}
return {listen:listen,finish:finish,say:say,stopAll:stopAll,sentences:sentences};
})();
