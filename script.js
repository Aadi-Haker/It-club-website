// IT Club website interactions. Official records are submitted to the backend API;
// browser storage is used only for the visual theme preference.
const sharedFooterScript=document.createElement('script');sharedFooterScript.src=new URL('footer.js',document.currentScript?.src||location.href).href;sharedFooterScript.async=false;document.head.append(sharedFooterScript);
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
function showTeamPhotoFallback(image){image.hidden=true;image.nextElementSibling?.classList.add('fallback-visible');}
document.querySelectorAll('.team-photo').forEach(image=>{image.addEventListener('error',()=>showTeamPhotoFallback(image),{once:true});if(image.complete&&image.naturalWidth===0)showTeamPhotoFallback(image);});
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
 const reference=(formValues(selectionForm).reference||'').trim();
 const field=selectionForm.elements.namedItem('reference');
 if(!/^(?:[A-Fa-f0-9]{12}|[A-Fa-f0-9]{32})$/.test(reference)){selectionResult.textContent='Please enter the application reference from your membership confirmation.';selectionResult.dataset.result='error';selectionResult.hidden=false;field.focus();return;}
 const button=selectionForm.querySelector('button[type="submit"]'),buttonLabel=button.textContent;
 button.disabled=true;button.textContent='Checking…';selectionResult.textContent='Checking your result…';selectionResult.dataset.result='pending';selectionResult.hidden=false;
 try{
  const result=await apiPost('/api/public/selection-check',{reference});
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

// Code Lab: keep local runtimes isolated and make remote compiler requests cancellable.
(function () {
  const editor = document.getElementById("codeEditor");
  if (!editor) return;

  const output = document.getElementById("codeOutput");
  const status = document.getElementById("runStatus");
  const title = document.getElementById("editorLanguage");
  const run = document.getElementById("runCode");
  const copy = document.getElementById("copyCode");
  if (!output || !status || !title || !run) return;
  const MAX_SOURCE_BYTES = 1_000_000;
  const MAX_STDIN_BYTES = 1_000_000;
  const MAX_OUTPUT_CHARACTERS = 10_000_000;
  const MAX_OUTPUT_MESSAGE_CHARACTERS = 16_384;
  const MAX_COMPILER_RESPONSE_BYTES = 2_000_000;
  const RUN_TIMEOUT_MS = 60_000;
  const COMPILER_TIMEOUT_MS = 30_000;
  const OUTPUT_TRUNCATION_NOTICE = `\n[Output truncated at ${MAX_OUTPUT_CHARACTERS.toLocaleString()} characters; execution stopped.]`;
  let language = "Python";
  let currentRun = null;
  let currentRunId = 0;
  let compilerList = null;
  let capturedOutputLength = 0;

  const piston = {
    Java: ["java", "15.0.2"],
    C: ["c", "10.2.0"],
    "C++": ["c++", "10.2.0"],
    "C#": ["csharp", "6.12.0"],
    PHP: ["php", "8.2.3"],
    Swift: ["swift", "5.5.3"],
    Kotlin: ["kotlin", "1.8.20"],
    TypeScript: ["typescript", "5.0.3"],
    Go: ["go", "1.16.2"],
    Rust: ["rust", "1.68.2"],
    Scala: ["scala", "3.2.2"],
    Dart: ["dart", "2.19.6"],
    R: ["r", "4.1.1"],
    Ruby: ["ruby", "3.0.1"],
  };
  const starters = {
    Python: 'print("Hello, World!")',
    JavaScript: 'console.log("Hello, World!");',
    SQL: "SELECT 'Hello, World!' AS message;",
    HTML: "<!doctype html>\n<h1>Hello, World!</h1>",
  };
  const pythonWorkerSource = `importScripts("https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js");
let pyodide,outputLength=0,pendingOutput="",outputLimitSent=false;
const maxOutput=${MAX_OUTPUT_CHARACTERS},maxMessage=${MAX_OUTPUT_MESSAGE_CHARACTERS};
const flushOutput=()=>{while(pendingOutput){const chunk=pendingOutput.slice(0,maxMessage);pendingOutput=pendingOutput.slice(chunk.length);self.postMessage({kind:"output",text:chunk});}};
const write=text=>{const value=String(text),remaining=maxOutput-outputLength;if(remaining<=0){flushOutput();if(!outputLimitSent){outputLimitSent=true;self.postMessage({kind:"output-limit"});}return value.length;}const chunk=value.slice(0,remaining);outputLength+=chunk.length;pendingOutput+=chunk;if(pendingOutput.includes("\\n")||pendingOutput.length>=maxMessage)flushOutput();if(chunk.length<value.length){flushOutput();if(!outputLimitSent){outputLimitSent=true;self.postMessage({kind:"output-limit"});}}return value.length;};
const installPythonStreams=()=>{pyodide.globals.set("__itclub_write_stdout",write);pyodide.globals.set("__itclub_write_stderr",write);pyodide.globals.set("__itclub_flush_stdout",flushOutput);pyodide.globals.set("__itclub_flush_stderr",flushOutput);pyodide.runPython("import sys\\nclass _ITClubTextStream:\\n def __init__(self, write, flush): self._write, self._flush = write, flush\\n def write(self, text): return self._write(text)\\n def flush(self): self._flush()\\n def isatty(self): return False\\n @property\\n def encoding(self): return 'utf-8'\\nsys.stdout = _ITClubTextStream(__itclub_write_stdout, __itclub_flush_stdout)\\nsys.stderr = _ITClubTextStream(__itclub_write_stderr, __itclub_flush_stderr)");};
const makeStdin=text=>{const lines=text.length?text.split(/\\r\\n|\\n|\\r/):[],hasTrailingNewline=/\\r$|\\n$/.test(text);let index=0;return()=>{if(index>=lines.length||(hasTrailingNewline&&index===lines.length-1))return null;return lines[index++];};};
self.onmessage=async({data})=>{if(data?.kind!=="run")return;try{if(!pyodide)pyodide=await loadPyodide({indexURL:"https://cdn.jsdelivr.net/pyodide/v0.27.7/full/"});pendingOutput="";outputLength=0;outputLimitSent=false;pyodide.setStdin({stdin:makeStdin(String(data.stdin??"")),isatty:true});installPythonStreams();await pyodide.runPythonAsync(data.code);flushOutput();self.postMessage({kind:"complete"});}catch(error){flushOutput();self.postMessage({kind:"error",text:String(error)});}};`;
  const javascriptWorkerSource = `let outputLength=0;
const maxOutput=${MAX_OUTPUT_CHARACTERS};
const normalizeError=error=>{const stack=error.stack || String(error);return stack.replace(/itclub-user-snippet\\.js:(\\d+):(\\d+)/g,(_,line,column)=>"itclub-user-snippet.js:"+Math.max(1,Number(line)-2)+":"+column);};
self.onmessage=async({data})=>{if(data?.kind!=="run")return;const format=value=>{if(typeof value==="string")return value;try{return JSON.stringify(value)}catch{return String(value)}};const log=(...values)=>{const text=values.map(format).join(" "),remaining=maxOutput-outputLength;if(remaining<=0){self.postMessage({kind:"output-limit"});return;}const chunk=text.slice(0,remaining);outputLength+=chunk.length;if(chunk)self.postMessage({kind:"output",text:chunk});if(chunk.length<text.length||outputLength>=maxOutput)self.postMessage({kind:"output-limit"});};const safeConsole={log,info:log,warn:log,error:log};try{const execute=new Function("console",data.code+"\\n//# sourceURL=itclub-user-snippet.js");await execute(safeConsole);self.postMessage({kind:"complete"});}catch(error){self.postMessage({kind:"error",text:normalizeError(error)});}};`;

  const editorShell = document.createElement("div");
  editorShell.className = "code-editor-shell";
  const gutter = document.createElement("pre");
  gutter.className = "code-line-numbers";
  gutter.setAttribute("aria-hidden", "true");
  editor.parentNode.insertBefore(editorShell, editor);
  editorShell.append(gutter, editor);
  editor.classList.add("code-editor-input");
  editor.wrap = "off";

  const stdinPanel = document.createElement("div");
  stdinPanel.className = "code-stdin-panel";
  const inputLabel = document.createElement("label");
  inputLabel.htmlFor = "codeStdin";
  inputLabel.textContent = "Program input (one line per Python input() call; grey examples are placeholders)";
  const stdinInput = document.createElement("textarea");
  stdinInput.id = "codeStdin";
  stdinInput.rows = 4;
  stdinInput.spellcheck = false;
  stdinInput.placeholder = "Enter values, one per line\nExample only: 12.5\n42";
  stdinPanel.append(inputLabel, stdinInput);
  editorShell.after(stdinPanel);

  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.id = "codeRunCancel";
  cancel.className = "btn btn-dark btn-sm code-run-cancel";
  cancel.textContent = "■ Cancel run";
  cancel.disabled = true;
  cancel.setAttribute("aria-label", "Cancel code execution");
  run.parentElement.append(cancel);

  const outputHeading = document.querySelector(".output-heading");
  const clear = document.createElement("button");
  clear.type = "button";
  clear.id = "codeOutputClear";
  clear.className = "code-output-action";
  clear.textContent = "Clear output";
  outputHeading.insertBefore(clear, status);

  function updateLineNumbers() {
    const lineHeight = Number.parseFloat(window.getComputedStyle(editor).lineHeight) || 27;
    const topPadding = Number.parseFloat(window.getComputedStyle(editor).paddingTop) || 16;
    const lineCount = countLines(editor.value, editor.value.length);
    const activeLine = countLines(editor.value, editor.selectionStart);
    const firstLine = Math.min(lineCount, Math.max(1, Math.floor(editor.scrollTop / lineHeight) + 1));
    const visibleLineCount = Math.ceil(editor.clientHeight / lineHeight) + 2;
    const lastLine = Math.min(lineCount, firstLine + visibleLineCount - 1);
    gutter.style.flexBasis = `${Math.max(3, String(lineCount).length) + 3}ch`;
    const fragment = document.createDocumentFragment();
    for (let index = firstLine; index <= lastLine; index += 1) {
      const line = document.createElement("span");
      line.className = `code-line-number${index === activeLine ? " is-active" : ""}`;
      line.style.top = `${topPadding + ((index - 1) * lineHeight) - editor.scrollTop}px`;
      line.style.height = `${lineHeight}px`;
      line.textContent = String(index);
      fragment.append(line);
    }
    gutter.replaceChildren(fragment);
  }

  function countLines(value, end) {
    let lines = 1;
    for (let index = 0; index < end; index += 1) {
      if (value.charCodeAt(index) === 10) lines += 1;
    }
    return lines;
  }

  let lineUpdateScheduled = false;
  function scheduleLineNumberUpdate() {
    if (lineUpdateScheduled) return;
    lineUpdateScheduled = true;
    window.requestAnimationFrame(() => {
      lineUpdateScheduled = false;
      updateLineNumbers();
    });
  }

  if (window.ResizeObserver) {
    new ResizeObserver(scheduleLineNumberUpdate).observe(editor);
  } else {
    window.addEventListener("resize", scheduleLineNumberUpdate, { passive: true });
  }

  editor.addEventListener("input", updateLineNumbers);
  editor.addEventListener("keyup", updateLineNumbers);
  editor.addEventListener("click", updateLineNumbers);
  editor.addEventListener("select", updateLineNumbers);
  editor.addEventListener("scroll", scheduleLineNumberUpdate, { passive: true });
  updateLineNumbers();

  function appendOutput(text, runId) {
    if (currentRun?.id !== runId) return false;
    const value = String(text);
    const remaining = MAX_OUTPUT_CHARACTERS - capturedOutputLength;
    const chunk = value.slice(0, Math.max(remaining, 0));
    if (chunk) {
      output.append(document.createTextNode(chunk));
      capturedOutputLength += chunk.length;
    }
    return value.length > chunk.length;
  }

  function appendTruncationNotice() {
    output.append(document.createTextNode(OUTPUT_TRUNCATION_NOTICE));
  }

  function formatError(error) {
    return error instanceof Error ? error.stack || String(error) : String(error);
  }

  function formatExecutionError(error, runnerLanguage) {
    const message = String(error ?? "Execution failed.");
    if (runnerLanguage === "python" && message.includes("EOFError: EOF when reading a line")) {
      return "This program needs more input. Add one value per line in the input box and run again.";
    }
    return message.slice(0, 20_000);
  }

  function formatRunError(error) {
    if (typeof error?.executionOutput === "string") return error.executionOutput.slice(0, 20_000);
    return `Execution error: ${formatError(error).slice(0, 20_000)}`;
  }

  function cancelCurrentRun(message = "Run cancelled by user.", finalStatus = "CANCELLED") {
    const runState = currentRun;
    if (!runState) return;
    currentRun = null;
    window.clearTimeout(runState.timeout);
    runState.controller.abort(new Error(message));
    run.disabled = false;
    cancel.disabled = true;
    status.textContent = finalStatus;
    output.append(document.createTextNode(`${output.textContent ? "\n" : ""}${message}`));
  }

  function runInSandbox(code, workerSource, runnerLanguage, signal, runId, stdinText = "") {
    if (signal.aborted) return Promise.reject(signal.reason || new Error("Run cancelled."));
    const frame = document.createElement("iframe");
    frame.sandbox = "allow-scripts";
    frame.hidden = true;
    frame.title = `${runnerLanguage} code execution sandbox`;
    const channel = `itclub-${runnerLanguage}-${runId}`;

    return new Promise((resolve, reject) => {
      let finished = false;
      const finish = (error, result = {}) => {
        if (finished) return;
        finished = true;
        window.removeEventListener("message", onMessage);
        signal.removeEventListener("abort", onAbort);
        frame.contentWindow?.postMessage({ channel, kind: "cancel" }, "*");
        frame.remove();
        if (error) reject(error);
        else resolve(result);
      };
      const onAbort = () => finish(signal.reason instanceof Error ? signal.reason : new Error("Run cancelled."));
      const onMessage = (event) => {
        if (event.source !== frame.contentWindow || event.data?.channel !== channel || currentRun?.id !== runId) return;
        if (event.data.kind === "ready") {
          frame.contentWindow.postMessage({ channel, kind: "run", workerSource, code, stdin: stdinText }, "*");
          return;
        }
        if (event.data.kind === "output") {
          if (appendOutput(event.data.text ?? "", runId)) {
            appendTruncationNotice();
            finish(null, { truncated: true });
          }
          return;
        }
        if (event.data.kind === "output-limit") {
          appendTruncationNotice();
          finish(null, { truncated: true });
          return;
        }
        if (event.data.kind === "error") {
          const text = formatExecutionError(event.data.text, runnerLanguage);
          const error = new Error(text);
          if (runnerLanguage === "python") error.executionOutput = text;
          finish(error);
          return;
        }
        if (event.data.kind === "complete") finish();
      };
      window.addEventListener("message", onMessage);
      signal.addEventListener("abort", onAbort, { once: true });
      frame.src = `/code-runner.html?channel=${encodeURIComponent(channel)}`;
      document.body.append(frame);
    });
  }

  async function runWandbox(code, lang, signal, stdinText = "") {
    const aliases = {
      Java: /java/i,
      C: /gcc|clang/i,
      "C++": /g\+\+|clang\+\+/i,
      "C#": /csharp|mono/i,
      PHP: /php/i,
      Swift: /swift/i,
      Kotlin: /kotlin/i,
      TypeScript: /typescript/i,
      Go: /\bgo\b/i,
      Rust: /rust/i,
      Scala: /scala/i,
      Dart: /dart/i,
      R: /^r-/i,
      Ruby: /ruby/i,
    };
    if (!compilerList) {
      const response = await fetch("https://wandbox.org/api/list.json", { signal });
      if (!response.ok) throw new Error(`Compiler service returned HTTP ${response.status}.`);
      compilerList = await readJsonLimited(response, signal);
    }
    const pattern = aliases[lang];
    const compiler = compilerList.find((item) => pattern && pattern.test(item.name || "") && !/deprecated|old/i.test(item.name || ""));
    if (!compiler) throw new Error(`No compatible public compiler was found for ${lang}.`);
    const response = await fetch("https://wandbox.org/api/compile.json", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ compiler: compiler.name, code, stdin: stdinText, options: "warning,gnu++2a" }),
      signal,
    });
    if (!response.ok) throw new Error(`Fallback compiler returned HTTP ${response.status}.`);
    const data = await readJsonLimited(response, signal);
    const parts = [];
    if (data.compiler_output) parts.push(`Compiler output:\n${data.compiler_output}`);
    if (data.compiler_error) parts.push(`Compiler error:\n${data.compiler_error}`);
    if (data.program_output) parts.push(data.program_output);
    return {
      text: parts.join("\n"),
      error: Boolean(data.compiler_error) || (data.status !== undefined && String(data.status) !== "0"),
    };
  }

  async function readJsonLimited(response, signal) {
    const reader = response.body?.getReader();
    if (!reader) {
      const text = await response.text();
      if (new TextEncoder().encode(text).byteLength > MAX_COMPILER_RESPONSE_BYTES) {
        throw new Error("Compiler response exceeded the 2 MB response limit.");
      }
      return JSON.parse(text);
    }

    const chunks = [];
    let totalBytes = 0;
    try {
      while (true) {
        if (signal.aborted) throw signal.reason || new Error("Run cancelled.");
        const { done, value } = await reader.read();
        if (done) break;
        totalBytes += value.byteLength;
        if (totalBytes > MAX_COMPILER_RESPONSE_BYTES) {
          await reader.cancel();
          throw new Error("Compiler response exceeded the 2 MB response limit.");
        }
        chunks.push(value);
      }
    } catch (error) {
      try { await reader.cancel(); } catch { /* The response stream may already be closed. */ }
      throw error;
    }

    const bytes = new Uint8Array(totalBytes);
    let offset = 0;
    for (const chunk of chunks) {
      bytes.set(chunk, offset);
      offset += chunk.byteLength;
    }
    return JSON.parse(new TextDecoder().decode(bytes));
  }

  function formatPistonResult(data) {
    const compile = data.compile || {};
    const execution = data.run || {};
    const parts = [];
    if (compile.stdout) parts.push(`Compiler stdout:\n${compile.stdout}`);
    if (compile.stderr) parts.push(`Compiler stderr:\n${compile.stderr}`);
    if (compile.output && !compile.stdout && !compile.stderr) parts.push(`Compiler output:\n${compile.output}`);
    if (execution.stdout) parts.push(execution.stdout);
    if (execution.stderr) parts.push(`stderr:\n${execution.stderr}`);
    if (!execution.stdout && !execution.stderr && execution.output) parts.push(execution.output);
    const error = (compile.code !== undefined && compile.code !== null && compile.code !== 0) ||
      (execution.code !== undefined && execution.code !== null && execution.code !== 0);
    return { text: parts.join("\n"), error };
  }

  async function runRemoteCompiler(code, lang, signal, stdinText = "") {
    const runtime = piston[lang];
    if (runtime) {
      try {
        const response = await fetch("https://emkc.org/api/v2/piston/execute", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            language: runtime[0],
            version: runtime[1],
            files: [{ content: code }],
            stdin: stdinText,
            compile_timeout: COMPILER_TIMEOUT_MS,
            run_timeout: COMPILER_TIMEOUT_MS,
          }),
          signal,
        });
        if (response.ok) return formatPistonResult(await readJsonLimited(response, signal));
        try { await response.body?.cancel(); } catch { /* Continue with the configured fallback compiler. */ }
      } catch (error) {
        if (signal.aborted || error?.name === "AbortError") throw error;
      }
    }
    if (signal.aborted) throw signal.reason || new Error("Run cancelled.");
    return runWandbox(code, lang, signal, stdinText);
  }

  function boundedResultText(text) {
    const value = String(text || "");
    if (value.length <= MAX_OUTPUT_CHARACTERS) return { text: value, truncated: false };
    return { text: `${value.slice(0, MAX_OUTPUT_CHARACTERS)}${OUTPUT_TRUNCATION_NOTICE}`, truncated: true };
  }

  async function execute() {
    if (currentRun) cancelCurrentRun("Run superseded by a newer request.", "CANCELLED");
    const code = editor.value;
    if (new TextEncoder().encode(code).byteLength > MAX_SOURCE_BYTES) {
      output.textContent = "Execution error: source is limited to 1 MB.";
      status.textContent = "ERROR";
      return;
    }
    const stdinText = stdinInput.value;
    if (new TextEncoder().encode(stdinText).byteLength > MAX_STDIN_BYTES) {
      output.textContent = "Execution error: program input is limited to 1 MB.";
      status.textContent = "ERROR";
      return;
    }

    output.replaceChildren();
    capturedOutputLength = 0;
    status.textContent = "RUNNING";
    run.disabled = true;
    cancel.disabled = false;
    const controller = new AbortController();
    const runState = { id: ++currentRunId, controller, timeout: null };
    currentRun = runState;
    runState.timeout = window.setTimeout(() => {
      if (currentRun === runState) cancelCurrentRun(`Execution timed out after ${RUN_TIMEOUT_MS / 1000} seconds.`, "TIMEOUT");
    }, RUN_TIMEOUT_MS);

    try {
      let result = { text: "", error: false, truncated: false };
      if (language === "JavaScript" || language === "Python") {
        if (language === "Python") status.textContent = "LOADING PYTHON";
        result = await runInSandbox(
          code,
          language === "Python" ? pythonWorkerSource : javascriptWorkerSource,
          language.toLowerCase(),
          controller.signal,
          runState.id,
          stdinText,
        );
      } else if (language === "HTML") {
        const frame = document.createElement("iframe");
        frame.sandbox = "";
        frame.className = "html-preview";
        frame.title = "HTML snippet preview";
        frame.srcdoc = code;
        output.replaceChildren(frame);
        result.visual = true;
      } else if (language === "SQL") {
        const match = code.match(/SELECT\s+['"]([^'"]+)['"]\s+AS\s+(\w+)/i);
        if (!match) throw new Error("This SQL demo currently supports SELECT text AS column_name.");
        result.text = `${match[2]}\n${match[1]}`;
      } else {
        result = await runRemoteCompiler(code, language, controller.signal, stdinText);
      }

      if (currentRun !== runState) return;
      if (result.text) {
        const bounded = boundedResultText(result.text);
        output.textContent = bounded.text;
        result.truncated = result.truncated || bounded.truncated;
      }
      if (!output.textContent && !result.visual) output.textContent = "Program finished (no output).";
      status.textContent = result.error ? "ERROR" : result.truncated ? "OUTPUT LIMIT" : result.visual ? "PREVIEW" : "COMPLETED";
    } catch (error) {
      if (currentRun !== runState) return;
      const detail = formatRunError(error);
      if (appendOutput(`${output.textContent ? "\n" : ""}${detail}`, runState.id)) appendTruncationNotice();
      status.textContent = "ERROR";
    } finally {
      if (currentRun === runState) {
        window.clearTimeout(runState.timeout);
        currentRun = null;
        run.disabled = false;
        cancel.disabled = true;
      }
    }
  }

  document.querySelectorAll(".language-card").forEach((card) => card.addEventListener("click", () => {
    if (currentRun) cancelCurrentRun("Run cancelled because the language changed.", "CANCELLED");
    document.querySelectorAll(".language-card").forEach((item) => item.classList.remove("active"));
    card.classList.add("active");
    language = card.dataset.language;
    title.textContent = language;
    stdinPanel.hidden = language !== "Python" && !piston[language];
    editor.value = card.dataset.code || starters[language] || "";
    updateLineNumbers();
    output.textContent = `Ready to run your ${language} program.`;
    status.textContent = "READY";
  }));

  if (copy) copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(editor.value);
      copy.textContent = "Copied";
      window.setTimeout(() => { copy.textContent = "Copy"; }, 1400);
    } catch {
      output.textContent = "Clipboard access is unavailable in this browser.";
    }
  });

  clear.addEventListener("click", () => {
    if (currentRun) cancelCurrentRun("Run cancelled because output was cleared.", "CANCELLED");
    output.replaceChildren();
    capturedOutputLength = 0;
    if (!currentRun) output.textContent = "Output cleared.";
  });
  cancel.addEventListener("click", () => cancelCurrentRun());

  // Editor conveniences: paired delimiters, quote pairing, auto-indent, Tab indentation, and closing-pair skip.
  editor.addEventListener("keydown", (event) => {
    const pairs = { "(": ")", "[": "]", "{": "}", '"': '"', "'": "'", "`": "`" };
    const start = editor.selectionStart;
    const end = editor.selectionEnd;
    const value = editor.value;
    if (event.key === "Tab") {
      event.preventDefault();
      const before = value.slice(0, start);
      const after = value.slice(end);
      editor.value = `${before}    ${after}`;
      editor.setSelectionRange(start + 4, start + 4);
      updateLineNumbers();
      return;
    }
    if (event.key === "Enter") {
      event.preventDefault();
      const line = value.slice(0, start).split("\n").pop() || "";
      const indent = (line.match(/^\s*/) || [""])[0];
      const extra = /[([{]\s*$/.test(line) ? "    " : "";
      editor.setRangeText(`\n${indent}${extra}`, start, end, "end");
      updateLineNumbers();
      return;
    }
    if (pairs[event.key]) {
      if (start === end && value[start] === pairs[event.key]) {
        event.preventDefault();
        editor.setSelectionRange(start + 1, start + 1);
        updateLineNumbers();
        return;
      }
      event.preventDefault();
      editor.setRangeText(`${event.key}${value.slice(start, end)}${pairs[event.key]}`, start, end, "select");
      if (start === end) editor.setSelectionRange(start + 1, start + 1);
      else editor.setSelectionRange(start + 1, start + 1 + (end - start));
      updateLineNumbers();
      return;
    }
    if (event.key === "Backspace" && start === end && pairs[value[start - 1]] === value[start]) {
      event.preventDefault();
      editor.setRangeText("", start - 1, start + 1, "end");
      updateLineNumbers();
    }
  });

  run?.addEventListener("click", execute);
  const first = document.querySelector('.language-card[data-language="Python"]');
  if (first) {
    first.classList.add("active");
    title.textContent = "Python";
  }
  stdinPanel.hidden = language !== "Python";
})();
