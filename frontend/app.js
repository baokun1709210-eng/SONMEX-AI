const $ = id => document.getElementById(id);
const state = {user:null, conversations:[], current:null, image:null, authMode:"login", busy:false};

async function api(path, options={}) {
  const response = await fetch("/api"+path, {
    credentials:"same-origin",
    headers:{"Content-Type":"application/json", ...(options.headers||{})},
    ...options
  });
  const data = await response.json().catch(()=>({detail:"Unexpected server response"}));
  if (!response.ok) throw new Error(data.detail || "Request failed");
  return data;
}
function escapeHTML(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function markdown(s){
  let x=escapeHTML(s);
  x=x.replace(/```([\w-]*)\n?([\s\S]*?)```/g,(_,l,c)=>`<pre><code>${c.trim()}</code></pre>`);
  x=x.replace(/`([^`\n]+)`/g,"<code>$1</code>");
  x=x.replace(/\*\*(.*?)\*\*/g,"<b>$1</b>");
  x=x.replace(/^### (.*)$/gm,"<h4>$1</h4>").replace(/^## (.*)$/gm,"<h3>$1</h3>");
  x=x.replace(/^\s*[-*] (.*)$/gm,"<li>$1</li>");
  x=x.replace(/(<li>[\s\S]*?<\/li>)/g,"<ul>$1</ul>");
  return x.split(/\n{2,}/).map(p=>/^<(pre|h[34]|ul)/.test(p)?p:`<p>${p.replace(/\n/g,"<br>")}</p>`).join("");
}
function showAuth(){ $("authScreen").classList.remove("hidden"); $("app").classList.add("hidden"); }
function showApp(){
  $("authScreen").classList.add("hidden"); $("app").classList.remove("hidden");
  $("profileName").textContent=state.user.name; $("profileEmail").textContent=state.user.email;
  $("avatar").textContent=(state.user.name||"U")[0].toUpperCase();
  $("adminNav").classList.toggle("hidden",!state.user.is_admin);
}
async function init(){
  try{state.user=await api("/auth/me");showApp();await loadConversations();}
  catch{showAuth();initGoogle();}
}
function initGoogle(){
  const id=window.SONMEX_GOOGLE_CLIENT_ID;
  if(!id)return;
  const script=document.createElement("script");script.src="https://accounts.google.com/gsi/client";script.async=true;
  script.onload=()=>{google.accounts.id.initialize({client_id:id,callback:async r=>{try{state.user=await api("/auth/google",{method:"POST",body:JSON.stringify({credential:r.credential})});showApp();await loadConversations();}catch(e){$("authError").textContent=e.message;}}});google.accounts.id.renderButton($("googleButton"),{theme:"filled_black",size:"large",width:340,text:"continue_with"});};
  document.head.appendChild(script);
}
document.querySelectorAll(".auth-tabs button").forEach(b=>b.onclick=()=>setAuthMode(b.dataset.tab));
function setAuthMode(mode){
  state.authMode=mode;document.querySelectorAll(".auth-tabs button").forEach(b=>b.classList.toggle("active",b.dataset.tab===mode));
  $("nameLabel").classList.toggle("hidden",mode!=="register");$("authName").classList.toggle("hidden",mode!=="register");
  $("authName").required=mode==="register";$("authPassword").autocomplete=mode==="register"?"new-password":"current-password";
  $("authSubmit").textContent=mode==="register"?"Create account":"Sign in";$("authError").textContent="";
}
$("authForm").onsubmit=async e=>{
  e.preventDefault();$("authError").textContent="";
  const body=state.authMode==="register"?{name:$("authName").value,email:$("authEmail").value,password:$("authPassword").value}:{email:$("authEmail").value,password:$("authPassword").value};
  try{state.user=await api("/auth/"+state.authMode,{method:"POST",body:JSON.stringify(body)});showApp();await loadConversations();}
  catch(err){$("authError").textContent=err.message;}
};
async function loadConversations(){
  state.conversations=await api("/conversations");renderHistory();
  if(state.conversations.length)await openConversation(state.conversations[0].id);else await newChat();
}
function renderHistory(){
  $("history").innerHTML="";
  state.conversations.forEach(c=>{
    const row=document.createElement("div");row.className="history-item"+(c.id===state.current?" selected":"");
    const title=document.createElement("span");title.textContent=c.title;
    const del=document.createElement("button");del.textContent="×";del.onclick=async e=>{e.stopPropagation();if(confirm("Delete this conversation?")){await api(`/conversations/${c.id}`,{method:"DELETE"});state.conversations=state.conversations.filter(x=>x.id!==c.id);if(state.current===c.id){state.current=null;await loadConversations();}else renderHistory();}};
    row.append(title,del);row.onclick=()=>openConversation(c.id);$("history").append(row);
  });
}
async function newChat(){
  const c=await api("/conversations",{method:"POST",body:"{}"});state.current=c.id;
  state.conversations.unshift({...c});renderHistory();renderMessages([]);$("welcome").classList.remove("hidden");
  $("sidebar").classList.remove("open");
}
async function openConversation(id){
  const c=await api(`/conversations/${id}`);state.current=id;renderHistory();renderMessages(c.messages);
  $("welcome").classList.toggle("hidden",c.messages.length>0);$("sidebar").classList.remove("open");
}
function renderMessages(messages){
  $("messages").innerHTML="";
  messages.forEach(m=>appendMessage(m.role,m.content,m.image_data_url,false));
  $("chat").scrollTop=$("chat").scrollHeight;
}
function appendMessage(role,content,image=null,scroll=true){
  $("welcome").classList.add("hidden");
  const row=document.createElement("div");row.className="message "+role;
  const av=document.createElement("div");av.className="msg-avatar";av.textContent=role==="user"?"U":"S";
  const body=document.createElement("div");body.className="msg-body";
  const name=document.createElement("div");name.className="msg-name";name.textContent=role==="user"?"YOU":"SONMEX AI";
  const text=document.createElement("div");text.innerHTML=role==="assistant"?markdown(content):`<p>${escapeHTML(content)}</p>`;
  if(image){const img=document.createElement("img");img.src=image;img.alt="Uploaded image";text.append(img);}
  body.append(name,text);row.append(av,body);$("messages").append(row);
  if(scroll)$("chat").scrollTop=$("chat").scrollHeight;
}
$("newChat").onclick=newChat;
$("logout").onclick=logout;$("adminLogout").onclick=logout;
async function logout(){await api("/auth/logout",{method:"POST"});state.user=null;state.current=null;showAuth();initGoogle();}
$("menu").onclick=()=>$("sidebar").classList.add("open");$("closeSidebar").onclick=()=>$("sidebar").classList.remove("open");
$("attach").onclick=()=>$("imageFile").click();$("visionSuggestion").onclick=()=>$("imageFile").click();
$("imageFile").onchange=e=>{
  const file=e.target.files[0];if(!file)return;
  if(file.size>8*1024*1024){alert("Image limit is 8 MB.");return;}
  const reader=new FileReader();reader.onload=()=>{state.image=reader.result;$("preview").innerHTML=`<div class="preview-item"><img src="${state.image}"><button id="removeImage">×</button></div>`;$("removeImage").onclick=()=>{state.image=null;$("preview").innerHTML="";};};reader.readAsDataURL(file);e.target.value="";
};
async function send(){
  if(state.busy)return;
  const text=$("prompt").value.trim(),image=state.image;if(!text&&!image)return;
  if(!state.current)await newChat();
  $("prompt").value="";$("prompt").style.height="auto";state.image=null;$("preview").innerHTML="";
  appendMessage("user",text||"Please analyze this image.",image);
  state.busy=true;$("send").disabled=true;$("usage").textContent="SONMEX AI is thinking…";
  const wait=document.createElement("div");wait.className="msg-name";wait.id="thinking";wait.textContent="SONMEX AI is thinking…";$("messages").append(wait);
  try{
    const result=await api(`/conversations/${state.current}/messages`,{method:"POST",body:JSON.stringify({message:text,image_data_url:image})});
    $("thinking").remove();appendMessage("assistant",result.reply);
    $("usage").textContent=`${result.used_today}/${result.daily_limit} free messages today`;
    const list=await api("/conversations");state.conversations=list;renderHistory();
  }catch(err){$("thinking")?.remove();appendMessage("assistant","⚠️ "+err.message);}
  finally{state.busy=false;$("send").disabled=false;}
}
$("send").onclick=send;$("prompt").onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();send();}};
$("prompt").oninput=e=>{e.target.style.height="auto";e.target.style.height=Math.min(e.target.scrollHeight,130)+"px";};
document.querySelectorAll("[data-prompt]").forEach(b=>b.onclick=()=>{$("prompt").value=b.dataset.prompt;send();});
$("adminNav").onclick=openAdmin;$("backChat").onclick=()=>$("adminPanel").classList.add("hidden");
async function openAdmin(){
  $("adminPanel").classList.remove("hidden");
  try{
    const [s,users]=await Promise.all([api("/admin/stats"),api("/admin/users")]);
    $("stats").innerHTML=Object.entries({Users:s.users,"Active users":s.active_users,Conversations:s.conversations,Messages:s.messages}).map(([k,v])=>`<div class="stat"><small>${k}</small><strong>${v}</strong></div>`).join("");
    $("users").innerHTML="";
    users.forEach(u=>{
      const tr=document.createElement("tr");
      const td1=document.createElement("td");td1.textContent=`${u.name} · ${u.email}`;
      const td2=document.createElement("td");td2.textContent=u.is_admin?"Admin":"User";
      const td3=document.createElement("td");td3.textContent=u.is_active?"Active":"Disabled";
      const td4=document.createElement("td");const btn=document.createElement("button");btn.textContent=u.is_active?"Disable":"Enable";
      btn.onclick=async()=>{await api(`/admin/users/${u.id}`,{method:"PATCH",body:JSON.stringify({is_active:!u.is_active})});openAdmin();};
      td4.append(btn);tr.append(td1,td2,td3,td4);$("users").append(tr);
    });
  }catch(e){alert(e.message);}
}
init();
