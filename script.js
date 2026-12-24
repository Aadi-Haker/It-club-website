// IT Club website interactions. Official records are submitted to the backend API;
// browser storage is used only for the visual theme preference.
const localApiBase=['localhost','127.0.0.1'].includes(location.hostname)?`${location.protocol}//${location.hostname}:18000`:'';
const configuredApiBase=typeof window.ITCLUB_API_BASE==='string'?window.ITCLUB_API_BASE:localApiBase;
const API_BASE = configuredApiBase.replace(/\/+$/, '');
const mobileToggle=document.getElementById('mobileToggle'),navLinks=document.getElementById('navLinks');
if(navLinks&&!navLinks.querySelector('a[href="results.html"],a[href="/results.html"]')){const item=document.createElement('li'),link=document.createElement('a'),currentPage=location.pathname.split('/').pop()||'index.html';link.href='results.html';link.textContent='Results';if(currentPage==='results.html'){link.classList.add('active');link.setAttribute('aria-current','page');}item.append(link);navLinks.append(item);}
if(mobileToggle&&navLinks) mobileToggle.addEventListener('click',()=>{const open=navLinks.classList.toggle('open');mobileToggle.setAttribute('aria-expanded',String(open));});
const navbarWrapper=document.querySelector('.navbar-wrapper');let lastScrollY=window.scrollY;
if(navbarWrapper) window.addEventListener('scroll',()=>{const y=window.scrollY;if(y<=10||y<lastScrollY)navbarWrapper.classList.remove('nav-hidden');else if(y>lastScrollY)navbarWrapper.classList.add('nav-hidden');lastScrollY=y;},{passive:true});
const themeToggle=document.getElementById('themeToggle');
if(localStorage.getItem('it-club-theme')==='light')document.documentElement.setAttribute('data-theme','light');
if(themeToggle)themeToggle.addEventListener('click',()=>{const light=document.documentElement.getAttribute('data-theme')==='light';if(light){document.documentElement.removeAttribute('data-theme');localStorage.setItem('it-club-theme','dark');showToast('Dark theme enabled');}else{document.documentElement.setAttribute('data-theme','light');localStorage.setItem('it-club-theme','light');showToast('Light theme enabled');}});
const toast=document.getElementById('toast');function showToast(msg){if(!toast)return;toast.textContent=msg;toast.classList.add('show');setTimeout(()=>toast.classList.remove('show'),3500);}
async function apiPost(path,body){const r=await fetch(API_BASE+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),credentials:'include'});const data=await r.json().catch(()=>({detail:'Unexpected server response'}));if(!r.ok)throw new Error(data.detail||'Submission failed');return data;}
function formValues(form){return Object.fromEntries(new FormData(form).entries());}
const eventTabs=document.querySelectorAll('.tab-btn[data-tab]'),eventsGrid=document.getElementById('eventsGrid'),eventsEmpty=document.getElementById('eventsEmpty');
let activeEventTab=document.querySelector('.tab-btn[data-tab].active')?.dataset.tab||'upcoming';
function applyEventTab(){eventsGrid?.querySelectorAll('.event-card').forEach(card=>card.classList.toggle('hidden',card.dataset.category!==activeEventTab));}
eventTabs.forEach(btn=>btn.addEventListener('click',()=>{eventTabs.forEach(tab=>{const active=tab===btn;tab.classList.toggle('active',active);tab.setAttribute('aria-pressed',String(active));});activeEventTab=btn.dataset.tab||'upcoming';applyEventTab();}));
async function getPublicEvents(){const r=await fetch(API_BASE+'/api/public/events?limit=50',{headers:{Accept:'application/json'},credentials:'omit'});if(!r.ok)throw new Error('Events are unavailable.');const events=await r.json();if(!Array.isArray(events))throw new Error('Unexpected events response.');return events.filter(event=>event&&typeof event.title==='string'&&event.title.trim());}
function makeEventCard(event){
 const category=event.status==='completed'?'past':'upcoming',article=document.createElement('article');article.className='event-card';article.dataset.category=category;
 const meta=document.createElement('div');meta.className='event-meta';const tag=document.createElement('span');tag.className='pill-tag'+(category==='past'?' muted':'');tag.textContent=category==='past'?'Completed':'Upcoming';meta.append(tag);
 if(typeof event.date==='string'&&event.date){const date=document.createElement('span');date.className='mono';date.textContent=event.date;meta.append(date);}
 const title=document.createElement('h3');title.textContent=event.title;article.append(meta,title);
 if(typeof event.description==='string'&&event.description){const description=document.createElement('p');description.textContent=event.description;article.append(description);}
 const footer=document.createElement('div');footer.className='event-footer';
 if(typeof event.location==='string'&&event.location){const location=document.createElement('span');location.className='mono';location.textContent=event.location;footer.append(location);}
 if(category==='past'||event.registration_open===false){const status=document.createElement('span');status.className='status-text';status.textContent=category==='past'?'Archived':'Registration closed';footer.append(status);}
 else{const register=document.createElement('button');register.type='button';register.className='btn btn-gradient btn-sm';register.dataset.registerEvent=event.title;register.textContent='Register Now';footer.append(register);}
 article.append(footer);return article;
}
async function loadEventCards(){if(!eventsGrid)return;try{const cards=(await getPublicEvents()).map(makeEventCard);eventsGrid.replaceChildren(...cards);if(eventsEmpty){eventsEmpty.hidden=cards.length>0;eventsEmpty.textContent=cards.length?'':'No published events yet.';}applyEventTab();}catch{eventsGrid.replaceChildren();if(eventsEmpty){eventsEmpty.hidden=false;eventsEmpty.textContent='Published events could not be loaded. Please try again later.';}}}
if(eventsGrid)void loadEventCards();
const featuredEventTitle=document.getElementById('featuredEventTitle'),featuredEventSummary=document.getElementById('featuredEventSummary'),featuredEventDate=document.getElementById('featuredEventDate'),featuredEventRegister=document.getElementById('featuredEventRegister');
async function loadFeaturedEvent(){if(!featuredEventTitle)return;try{const event=(await getPublicEvents()).find(item=>item.status==='published');if(!event){featuredEventTitle.textContent='No published events yet';featuredEventSummary.textContent='Check the event schedule for updates.';featuredEventDate.textContent='';return;}featuredEventTitle.textContent=event.title;featuredEventSummary.textContent=typeof event.description==='string'&&event.description?event.description:'See the event schedule for details.';featuredEventDate.textContent=typeof event.date==='string'?event.date:'';if(featuredEventRegister&&event.registration_open!==false){featuredEventRegister.dataset.registerEvent=event.title;featuredEventRegister.hidden=false;}}catch{featuredEventTitle.textContent='Event schedule is unavailable';featuredEventSummary.textContent='Please check the Events page for updates.';featuredEventDate.textContent='';}}
if(featuredEventTitle)void loadFeaturedEvent();
const teamFilters=document.querySelectorAll('.tab-btn[data-team-filter]'),teamCards=document.querySelectorAll('#fullTeamGrid .team-card');
teamFilters.forEach(btn=>btn.addEventListener('click',()=>{teamFilters.forEach(b=>b.classList.remove('active'));btn.classList.add('active');teamCards.forEach(c=>c.classList.toggle('hidden',btn.dataset.teamFilter!=='all'&&c.dataset.group!==btn.dataset.teamFilter));}));
const modal=document.getElementById('registerModal'),registerForm=document.getElementById('registerForm');
document.addEventListener('click',e=>{if(!(e.target instanceof Element))return;const b=e.target.closest('[data-register-event]');if(!b||!modal)return;const title=b.dataset.registerEvent;if(!title)return;document.getElementById('registerModalTitle').textContent='Register: '+title;document.getElementById('registerEventName').value=title;modal.classList.add('open');modal.setAttribute('aria-hidden','false');});
document.querySelectorAll('[data-close-modal]').forEach(b=>b.addEventListener('click',()=>{modal?.classList.remove('open');modal?.setAttribute('aria-hidden','true');}));
if(modal)modal.addEventListener('click',e=>{if(e.target===modal){modal.classList.remove('open');modal.setAttribute('aria-hidden','true');}});
if(registerForm)registerForm.addEventListener('submit',async e=>{e.preventDefault();const v=formValues(registerForm);try{const result=await apiPost('/api/public/registrations',{name:v.name,email:v.email,data:{event:v.event,class:v.class_name,section:v.section,stream:v.stream}});registerForm.reset();modal.classList.remove('open');modal.setAttribute('aria-hidden','true');showToast(`Registration received. Reference: ${result.id}`);}catch(err){showToast(err.message);}});
const joinForm=document.getElementById('joinPageForm');if(joinForm)joinForm.addEventListener('submit',async e=>{e.preventDefault();const v=formValues(joinForm);try{const result=await apiPost('/api/public/memberships',{name:v.name,email:v.email,data:{phone:v.phone,class:v.class_name,section:v.section,stream:v.stream,interest:v.interest,portfolio:v.portfolio,motivation:v.motivation}});joinForm.reset();showToast(`Application received. Reference: ${result.id}`);}catch(err){showToast(err.message);}});
const selectionForm=document.getElementById('selectionCheckForm'),selectionResult=document.getElementById('selectionResult');
if(selectionForm&&selectionResult)selectionForm.addEventListener('submit',async e=>{
 e.preventDefault();
 const values=formValues(selectionForm),name=(values.name||'').trim(),studentClass=(values.class_name||'').trim(),section=(values.section||'').trim();
 const fields=[selectionForm.elements.namedItem('name'),selectionForm.elements.namedItem('class_name'),selectionForm.elements.namedItem('section')];
 const missing=fields.find(field=>!field.value.trim());
 if(missing){selectionResult.textContent='Please enter your name, class, and section.';selectionResult.dataset.result='error';selectionResult.hidden=false;missing.focus();return;}
 const button=selectionForm.querySelector('button[type="submit"]'),buttonLabel=button.textContent;
 button.disabled=true;button.textContent='Checking…';selectionResult.textContent='Checking your result…';selectionResult.dataset.result='pending';selectionResult.hidden=false;
 try{
  const result=await apiPost('/api/public/selection-check',{name,'class':studentClass,section});
  selectionResult.textContent=result.message;selectionResult.dataset.result=result.result;
 }catch(error){
  selectionResult.textContent=error.message||'Your result could not be checked. Please try again later.';selectionResult.dataset.result='error';
 }finally{button.disabled=false;button.textContent=buttonLabel;}
});
// Team additions remain clearly browser-local in the original public page; admin-managed team records live in the API.
(function(){const grid=document.getElementById('fullTeamGrid'),dropdown=document.getElementById('roleDropdown'),menu=document.getElementById('roleDropdownMenu'),btn=document.getElementById('roleDropdownBtn'),label=document.getElementById('roleDropdownLabel'),addModal=document.getElementById('addMemberModal'),form=document.getElementById('addMemberForm');if(!grid||!dropdown||!menu)return;let filter='all';const human='<div class="team-avatar" aria-hidden="true">◎</div>';
function card(m){const a=document.createElement('article');a.className='team-card custom-member';a.dataset.group=m.group||m.role;a.dataset.role=m.role;const h=document.createElement('h3');h.textContent=m.name;const r=document.createElement('span');r.className='team-role';r.textContent=m.role+' • IT club';const p=document.createElement('p');p.textContent='Official IT club leadership & committee member.';a.append(h,r,p);return a;}
function rebuild(){const cards=[...grid.querySelectorAll('.team-card')],groups=new Map();cards.forEach(c=>{const g=c.dataset.group||'Other';groups.set(g,(groups.get(g)||0)+1);});menu.replaceChildren();const opts=[['all',`All (${cards.length})`],...Array.from(groups,([g,n])=>[g.toLowerCase(),`${g} (${n})`])];opts.forEach(([value,text])=>{const b=document.createElement('button');b.type='button';b.className='role-option'+(filter===value?' active':'');b.textContent=text;b.addEventListener('click',()=>{filter=value;apply();rebuild();dropdown.classList.remove('open');btn?.setAttribute('aria-expanded','false');});menu.append(b);});const current=opts.find(o=>o[0]===filter);if(label)label.textContent=current?current[1]:opts[0][1];}
function apply(){grid.querySelectorAll('.team-card').forEach(c=>c.classList.toggle('hidden',filter!=='all'&&(c.dataset.group||'').toLowerCase()!==filter));}
btn?.addEventListener('click',e=>{e.stopPropagation();const open=dropdown.classList.toggle('open');btn.setAttribute('aria-expanded',String(open));});document.addEventListener('click',()=>dropdown.classList.remove('open'));
document.getElementById('openAddMemberBtn')?.addEventListener('click',()=>addModal?.classList.add('open'));document.querySelectorAll('[data-close-member-modal]').forEach(b=>b.addEventListener('click',()=>addModal?.classList.remove('open')));
form?.addEventListener('submit',e=>{e.preventDefault();const name=document.getElementById('newMemberName').value.trim(),role=document.getElementById('newMemberRole').value.trim(),group=document.getElementById('newMemberGroup').value.trim()||role;if(!name||!role)return;grid.append(card({name,role,group}));filter=group.toLowerCase();apply();rebuild();form.reset();addModal.classList.remove('open');showToast('Member added to this browser view. Use the admin dashboard for central records.');});rebuild();})();
const contactForm=document.getElementById('contactPageForm');if(contactForm)contactForm.addEventListener('submit',async e=>{e.preventDefault();const v=formValues(contactForm);try{const result=await apiPost('/api/public/contacts',{name:v.name,email:v.email,data:{subject:v.subject,message:v.message}});contactForm.reset();showToast(`Message received. Reference: ${result.id}`);}catch(err){showToast(err.message);}});

// Make dashboard feature cards keyboard and pointer accessible.
document.querySelectorAll('.clickable-card[data-href]').forEach(card=>{const go=()=>location.href=card.dataset.href;card.addEventListener('click',go);card.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();go();}});});
// Member profile modal. Social/contact values remain blank until supplied by an authorized editor.
const memberModal=document.getElementById('memberModal'),memberContent=document.getElementById('memberModalContent');
function openMember(card){if(!memberModal||!memberContent)return;const img=card.querySelector('.team-photo'),name=card.querySelector('h3')?.textContent?.trim()||'IT club Member',role=card.querySelector('.team-role')?.textContent?.trim()||'Community Member';const src=img?.getAttribute('src');memberContent.replaceChildren();const wrap=document.createElement('div');wrap.className='member-profile';const photo=document.createElement('img');photo.alt=name;photo.src=src||'assets/logo.png';const info=document.createElement('div');const tag=document.createElement('span');tag.className='eyebrow mono';tag.textContent='MEET THE BUILDER';const h=document.createElement('h2');h.textContent=name;const r=document.createElement('p');r.className='team-role';r.textContent=role;const bio=document.createElement('p');bio.textContent='A member of the IT club community. Connect, collaborate, and build something meaningful.';const links=document.createElement('div');links.className='profile-links';['Instagram','Discord','Facebook','GitHub','Contact number'].forEach(label=>{const item=document.createElement('span');item.textContent=label+' · Not provided';links.append(item);});const hint=document.createElement('p');hint.className='profile-hint';hint.textContent='Social links and contact details can be added by the club team when verified. No personal contact information is published by default.';info.append(tag,h,r,bio,links,hint);wrap.append(photo,info);memberContent.append(wrap);memberModal.classList.add('open');memberModal.setAttribute('aria-hidden','false');}
document.querySelectorAll('.team-card').forEach(card=>{card.setAttribute('tabindex','0');card.setAttribute('role','button');card.addEventListener('click',()=>openMember(card));card.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();openMember(card);}});});
document.querySelector('[data-close-member]')?.addEventListener('click',()=>{memberModal?.classList.remove('open');memberModal?.setAttribute('aria-hidden','true');});
memberModal?.addEventListener('click',e=>{if(e.target===memberModal){memberModal.classList.remove('open');memberModal.setAttribute('aria-hidden','true');}});
// The terminal trigger asks the local FastAPI development service to launch the native Tkinter app.

// Code Lab: browser-local runtimes where possible; external compiler fallback for compiled languages.
(function(){
 const editor=document.getElementById('codeEditor');if(!editor)return;
 const output=document.getElementById('codeOutput'),status=document.getElementById('runStatus'),title=document.getElementById('editorLanguage'),run=document.getElementById('runCode'),copy=document.getElementById('copyCode');let language='Python';
 const piston={Java:['java','15.0.2'],C:['c','10.2.0'],'C++':['c++','10.2.0'],'C#':['csharp','6.12.0'],PHP:['php','8.2.3'],Swift:['swift','5.5.3'],Kotlin:['kotlin','1.8.20'],TypeScript:['typescript','5.0.3'],Go:['go','1.16.2'],Rust:['rust','1.68.2'],Scala:['scala','3.2.2'],Dart:['dart','2.19.6'],R:['r','4.1.1'],Ruby:['ruby','3.0.1']};
 const starters={Python:'print("Hello, World!")',JavaScript:'console.log("Hello, World!");',SQL:"SELECT 'Hello, World!' AS message;",HTML:'<!doctype html>\n<h1>Hello, World!</h1>'};
 const pythonWorkerSource=`importScripts("https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js");
let pyodide,outputLength=0;
const write=text=>{const remaining=20000-outputLength;if(remaining<=0)return;const chunk=String(text).slice(0,remaining);outputLength+=chunk.length;self.postMessage({kind:"output",text:chunk});};
self.onmessage=async({data})=>{if(data?.kind!=="run")return;try{if(!pyodide)pyodide=await loadPyodide({indexURL:"https://cdn.jsdelivr.net/pyodide/v0.27.7/full/"});pyodide.setStdout({batched:write});pyodide.setStderr({batched:text=>write("\\n"+text)});await pyodide.runPythonAsync(data.code);self.postMessage({kind:"complete"});}catch(error){self.postMessage({kind:"error",text:String(error)});}};`;
 const javascriptWorkerSource=`let outputLength=0;
self.onmessage=({data})=>{if(data?.kind!=="run")return;const format=value=>{if(typeof value==="string")return value;try{return JSON.stringify(value)}catch{return String(value)}};const log=(...values)=>{const remaining=20000-outputLength;if(remaining<=0)return;const text=values.map(format).join(" ").slice(0,remaining);outputLength+=text.length;if(text)self.postMessage({kind:"output",text});};const safeConsole={log,info:log,warn:log,error:log};try{new Function("console",data.code)(safeConsole);self.postMessage({kind:"complete"});}catch(error){self.postMessage({kind:"error",text:String(error)});}};`;
 function runInSandbox(code,workerSource,language){
  if(code.length>100000)return Promise.reject(new Error('Source is limited to 100 KB.'));
  const frame=document.createElement('iframe');frame.sandbox='allow-scripts';frame.hidden=true;
  const channel='itclub-'+language,runChannel=channel+'-run',cancelChannel=channel+'-cancel';
  const srcdoc=`<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' 'wasm-unsafe-eval' https://cdn.jsdelivr.net; worker-src data:; connect-src https://cdn.jsdelivr.net; object-src 'none'; base-uri 'none'"><script>
const workerSource=${JSON.stringify(workerSource)},channel=${JSON.stringify(channel)},runChannel=${JSON.stringify(runChannel)},cancelChannel=${JSON.stringify(cancelChannel)};
let worker;
const stop=()=>worker?.terminate();
try{
 worker=new Worker("data:text/javascript;charset=utf-8,"+encodeURIComponent(workerSource));
 worker.onmessage=e=>{parent.postMessage({channel,...e.data},"*");if(e.data?.kind==="complete"||e.data?.kind==="error")stop()};
 worker.onerror=e=>{parent.postMessage({channel,kind:"error",text:e.message||"Execution worker failed."},"*");stop()};
 addEventListener("message",e=>{if(e.source!==parent)return;if(e.data?.channel===runChannel)worker.postMessage({kind:"run",code:String(e.data.code)});else if(e.data?.channel===cancelChannel)stop()});
 parent.postMessage({channel,kind:"ready"},"*");
}catch(error){parent.postMessage({channel,kind:"error",text:error.message||"Execution worker could not start."},"*")}
</script>`;
  return new Promise((resolve,reject)=>{
   let finished=false,outputLength=0,timeout;
   const logs=[];
   const finish=error=>{if(finished)return;finished=true;clearTimeout(timeout);window.removeEventListener('message',onMessage);frame.contentWindow?.postMessage({channel:cancelChannel},'*');frame.remove();if(error)reject(error);else resolve(logs.join('')||'Program finished (no output).');};
   const onMessage=e=>{
    if(e.source!==frame.contentWindow||e.data?.channel!==channel)return;
    if(e.data.kind==='ready'){frame.contentWindow.postMessage({channel:runChannel,code},'*');return;}
    if(e.data.kind==='output'){const remaining=20000-outputLength;if(remaining>0){const text=String(e.data.text??'').slice(0,remaining);logs.push(text);outputLength+=text.length;output.textContent=logs.join('');}return;}
    if(e.data.kind==='error'){finish(new Error(String(e.data.text??'Execution failed.').slice(0,2000)));return;}
    if(e.data.kind==='complete')finish();
   };
   window.addEventListener('message',onMessage);
   timeout=window.setTimeout(()=>finish(new Error('Execution timed out after 20 seconds.')),20000);
   frame.srcdoc=srcdoc;document.body.append(frame);
  });
 }
 function runPythonInSandbox(code){return runInSandbox(code,pythonWorkerSource,'python');}
 function runJavaScriptInSandbox(code){return runInSandbox(code,javascriptWorkerSource,'javascript');}
 document.querySelectorAll('.language-card').forEach(card=>card.addEventListener('click',()=>{document.querySelectorAll('.language-card').forEach(x=>x.classList.remove('active'));card.classList.add('active');language=card.dataset.language;title.textContent=language;editor.value=card.dataset.code||starters[language]||'';output.textContent='Ready to run your '+language+' program.';status.textContent='READY';}));
 if(copy)copy.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(editor.value);copy.textContent='Copied';setTimeout(()=>copy.textContent='Copy',1400);}catch(e){output.textContent='Clipboard access is unavailable in this browser.';}});
 // Editor conveniences: paired delimiters, quote pairing, auto-indent, Tab indentation, and closing-pair skip.
 editor.addEventListener('keydown',e=>{const pairs={'(':')','[':']','{':'}','"':'"',"'":"'",'`':'`'};const start=editor.selectionStart,end=editor.selectionEnd,value=editor.value;
  if(e.key==='Tab'){e.preventDefault();const before=value.slice(0,start),after=value.slice(end);editor.value=before+'    '+after;editor.setSelectionRange(start+4,start+4);return;}
  if(e.key==='Enter'){e.preventDefault();const line=beforeLine(value,start),indent=(line.match(/^\s*/)||[''])[0],extra=/[([{]\s*$/.test(line)?'    ':'';const insert='\n'+indent+extra;editor.setRangeText(insert,start,end,'end');return;}
  if(pairs[e.key]){if(start===end&&value[start]===pairs[e.key]){e.preventDefault();editor.setSelectionRange(start+1,start+1);return;}e.preventDefault();editor.setRangeText(e.key+value.slice(start,end)+pairs[e.key],start,end,'select');if(start===end)editor.setSelectionRange(start+1,start+1);else editor.setSelectionRange(start+1,start+1+(end-start));return;}
  if(e.key==='Backspace'&&start===end&&pairs[value[start-1]]===value[start]){e.preventDefault();editor.setRangeText('',start-1,start+1,'end');}
 });
 function beforeLine(v,pos){return v.slice(0,pos).split('\n').pop()||'';}
 async function runJavaScript(code){return runJavaScriptInSandbox(code);}
 async function runWandbox(code,lang){const listRes=await fetch('https://wandbox.org/api/list.json');if(!listRes.ok)throw new Error('Compiler service returned HTTP '+listRes.status);const compilers=await listRes.json();const aliases={Java:/java/i,C:/gcc|clang/i,'C++':/g\+\+|clang\+\+/i,'C#':/csharp|mono/i,PHP:/php/i,Swift:/swift/i,Kotlin:/kotlin/i,TypeScript:/typescript/i,Go:/\bgo\b/i,Rust:/rust/i,Scala:/scala/i,Dart:/dart/i,R:/^r-/i,Ruby:/ruby/i};const rx=aliases[lang];const compiler=compilers.find(x=>rx&&rx.test(x.name||'')&&!/deprecated|old/i.test(x.name||''));if(!compiler)throw new Error('No compatible public compiler was found for '+lang+'.');const res=await fetch('https://wandbox.org/api/compile.json',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({compiler:compiler.name,code,stdin:'',options:'warning,gnu++2a'})});if(!res.ok)throw new Error('Fallback compiler returned HTTP '+res.status);const data=await res.json();return [data.program_output,data.compiler_output,data.compiler_error].filter(Boolean).join('\n')||'Program finished with no output.';}
 async function execute(){const code=editor.value;output.textContent='Running…';status.textContent='RUNNING';run.disabled=true;try{if(language==='JavaScript'){output.textContent=await runJavaScript(code);}else if(language==='Python'){status.textContent='LOADING PYTHON';output.textContent='';output.textContent=await runPythonInSandbox(code);}else if(language==='HTML'){const frame=document.createElement('iframe');frame.sandbox='';frame.className='html-preview';frame.srcdoc=code;output.replaceChildren(frame);}else if(language==='SQL'){const match=code.match(/SELECT\s+['"]([^'"]+)['"]\s+AS\s+(\w+)/i);if(match)output.textContent=match[2]+'\n'+match[1];else throw new Error('This SQL demo currently supports SELECT text AS column_name.');}else{let result='';try{const runtime=piston[language];if(runtime){const r=await fetch('https://emkc.org/api/v2/piston/execute',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({language:runtime[0],version:runtime[1],files:[{content:code}],stdin:'',compile_timeout:10000,run_timeout:10000}),signal:AbortSignal.timeout(20000)});if(r.ok){const d=await r.json();result=[d.run?.stdout,d.run?.stderr,d.compile?.output].filter(Boolean).join('\n');}else result=await runWandbox(code,language);}else result=await runWandbox(code,language);}catch(err){throw new Error(err.message+' This language needs an available online compiler; Python and JavaScript run in the browser.');}output.textContent=result||'Program finished with no output.';}status.textContent='COMPLETED';}catch(e){output.textContent='Execution error: '+e.message;status.textContent='ERROR';}finally{run.disabled=false;}}
 run?.addEventListener('click',execute);const first=document.querySelector('.language-card[data-language="Python"]');if(first){first.classList.add('active');title.textContent='Python';}
})();
