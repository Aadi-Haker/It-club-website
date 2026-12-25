const memberApiBase=['localhost','127.0.0.1'].includes(location.hostname.toLowerCase())?`${location.protocol}//${location.hostname}:18000`:'',memberConfiguredApiBase=typeof window.ITCLUB_API_BASE==='string'?window.ITCLUB_API_BASE:memberApiBase,MEMBER_API=memberConfiguredApiBase.replace(/\/+$/,'');
const memberElement=selector=>document.querySelector(selector);
let memberCanUpdateDrafts=false;
function memberCsrf(){return document.cookie.split('; ').find(cookie=>cookie.startsWith('itclub_csrf='))?.split('=').slice(1).join('=')||'';}
async function memberRequest(path,options={}){
  const response=await fetch(MEMBER_API+path,{credentials:'include',...options,headers:{...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})}});
  if(!response.ok){let detail=`Request failed (${response.status})`;try{detail=(await response.json()).detail||detail;}catch{}throw Error(detail);}
  return response.status===204?null:response.json();
}
function memberWriteHeaders(){return {'X-CSRF-Token':memberCsrf(),'Origin':location.origin};}
async function loadDrafts(){
  const list=memberElement('#draftList');list.replaceChildren();
  try{
    const drafts=await memberRequest('/api/member/drafts');
    for(const draft of drafts){
      const card=document.createElement('article');card.className='account-card';
      if(!memberCanUpdateDrafts){const heading=document.createElement('h3');heading.textContent=draft.title;const summary=document.createElement('p');summary.textContent=typeof draft.data.summary==='string'?draft.data.summary:'';card.append(heading,summary);list.append(card);continue;}
      const form=document.createElement('form');form.className='account-form';
      const title=document.createElement('input');title.value=draft.title;title.maxLength=160;title.required=true;
      const summary=document.createElement('input');summary.value=typeof draft.data.summary==='string'?draft.data.summary:'';summary.maxLength=2000;
      const save=document.createElement('button');save.type='submit';save.textContent='Save my draft';
      form.append((()=>{const label=document.createElement('label');label.textContent='Draft title';label.append(title);return label;})(),(()=>{const label=document.createElement('label');label.textContent='Summary';label.append(summary);return label;})(),save);
      form.addEventListener('submit',async event=>{
        event.preventDefault();
        try{await memberRequest(`/api/member/drafts/${draft.id}`,{method:'PATCH',headers:memberWriteHeaders(),body:JSON.stringify({title:title.value,data:{summary:summary.value}})});await loadDrafts();}
        catch(error){memberElement('#draftError').textContent=error.message;}
      });
      card.append(form);list.append(card);
    }
  }catch(error){memberElement('#draftError').textContent=error.message;}
}
async function initializeMember(){
  try{
    const principal=await memberRequest('/api/auth/me');
    if(principal.role!=='member'){location.href='index.html';return;}
    memberElement('#memberHeading').textContent=`Member Workspace · ${principal.username}`;
    const permissions=new Set(principal.permissions);
    memberCanUpdateDrafts=permissions.has('drafts:update');
    if(permissions.has('workspace:read')){
      const items=await memberRequest('/api/member/workspace');const list=memberElement('#workspaceItems');list.replaceChildren();
      if(!items.length){const empty=document.createElement('p');empty.className='notice';empty.textContent='No published items are available.';list.append(empty);}
      for(const item of items){const card=document.createElement('article');card.className='account-card';const heading=document.createElement('h3');heading.textContent=item.title;const detail=document.createElement('p');detail.textContent=`${item.kind} · ${item.status}`;card.append(heading,detail);list.append(card);}
    }else{memberElement('#workspaceItems').textContent='Workspace read access has not been granted.';}
    if(permissions.has('drafts:read'))memberElement('#draftSection').classList.remove('hidden');
    if(permissions.has('drafts:create')){
      memberElement('#draftSection').classList.remove('hidden');
      memberElement('#draftForm').addEventListener('submit',async event=>{
        event.preventDefault();const form=new FormData(event.currentTarget);
        try{await memberRequest('/api/member/drafts',{method:'POST',headers:memberWriteHeaders(),body:JSON.stringify({title:form.get('title'),data:{summary:form.get('summary')}})});event.currentTarget.reset();await loadDrafts();}
        catch(error){memberElement('#draftError').textContent=error.message;}
      });
    }else memberElement('#draftForm').classList.add('hidden');
    if(permissions.has('drafts:read'))await loadDrafts();
    memberElement('#memberSignOut').addEventListener('click',async()=>{try{await memberRequest('/api/auth/logout',{method:'POST',headers:memberWriteHeaders()});}finally{location.href='index.html';}});
  }catch{location.href='index.html';}
}
initializeMember();