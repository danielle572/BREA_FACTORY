/* The Factory's own support page (Stage 5). Works when the app itself is down. No Factory session: a support sign-in
   (one-time code to the contact on file, or the app's signed Support button) opens ONE business's chat. */
(function(){
"use strict";
var $=function(s){return document.querySelector(s)};
function note(t){$("#note").textContent=t||""}
function call(method,path,body){var o={method:method,credentials:"same-origin",headers:{}};
 if(method!=="GET"){o.headers["Content-Type"]="application/json";o.headers["X-Support"]="1";o.body=JSON.stringify(body||{})}
 return fetch(path,o).then(function(r){return r.json().catch(function(){return {}}).then(function(j){if(!r.ok){var e=new Error(j.message||j.detail||"Something went wrong");e.status=r.status;throw e}return j})})}
function draw(ms){$("#log").innerHTML="";ms.forEach(function(m){var d=document.createElement("div");d.className="m "+m.role;d.textContent=m.text;$("#log").appendChild(d)});window.scrollTo(0,document.body.scrollHeight)}
function load(){call("GET","/support/api/me").then(function(d){$("#signin").hidden=true;$("#chat").hidden=false;$("#who").textContent=d.business;
 draw(d.messages.length?d.messages:[{role:"brea",text:"Hi"+(d.name?" "+d.name:"")+". What can I help with?"}])}).catch(function(e){$("#signin").hidden=false;$("#chat").hidden=true;if(e.status!==401)note(e.message)})}
$("#send").onclick=function(){note("");call("POST","/support/api/code",{contact:$("#contact").value}).then(function(r){note(r.message);if(r.ok)$("#codebox").hidden=false}).catch(function(e){note(e.message)})};
$("#verify").onclick=function(){note("");call("POST","/support/api/verify",{contact:$("#contact").value,code:$("#code").value}).then(load).catch(function(e){note(e.message)})};
var busy=false;
function send(){var t=$("#msg").value.trim();if(!t||busy)return;busy=true;$("#msg").value="";var cur=Array.prototype.map.call($("#log").children,function(x){return {role:x.className.split(" ")[1],text:x.textContent}});
 cur.push({role:"customer",text:t},{role:"brea",text:"…"});draw(cur);
 call("POST","/support/api/chat",{message:t}).then(function(r){busy=false;cur[cur.length-1]={role:"brea",text:r.reply};draw(cur)}).catch(function(e){busy=false;cur.pop();draw(cur);note(e.status===409?"Support chat isn't switched on yet. Please email support.":e.message)})}
$("#go").onclick=send;$("#msg").addEventListener("keydown",function(e){if(e.key==="Enter")send()});
load();
})();
