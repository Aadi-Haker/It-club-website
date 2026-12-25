const accessApiBase=['localhost','127.0.0.1'].includes(location.hostname.toLowerCase())?`${location.protocol}//${location.hostname}:18000`:'',accessConfiguredApiBase=typeof window.ITCLUB_API_BASE==='string'?window.ITCLUB_API_BASE:accessApiBase,ACCESS_API=accessConfiguredApiBase.replace(/\/+$/,'');
const accessElement=selector=>document.querySelector(selector);
let accessOptions;

function accessCsrf(){return document.cookie.split('; ').find(cookie=>cookie.startsWith('itclub_csrf='))?.split('=').slice(1).join('=')||'';}
async function accessRequest(path,options={}){
  const headers={...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})};
  if(options.method&&options.method!=='GET')headers.Origin=location.origin;
  const response=await fetch(ACCESS_API+path,{credentials:'include',...options,headers});
  if(!response.ok){let detail=`Request failed (${response.status})`;try{detail=(await response.json()).detail||detail;}catch{}throw Error(detail);}
  return response.status===204?null:response.json();
}
function accessWriteHeaders(){return {'X-CSRF-Token':accessCsrf()};}
function permissionLabel(permission){return permission.replace(':',' — ').replaceAll('_',' ');}
function renderPermissions(container,role,selected){
  container.replaceChildren();
  const available=accessOptions[role].assignable;
  for(const permission of available){
    const label=document.createElement('label');label.className='permission-choice';
    const input=document.createElement('input');input.type='checkbox';input.value=permission;input.checked=selected.includes(permission);
    const text=document.createElement('span');text.textContent=permissionLabel(permission);
    input.addEventListener('change',()=>{
      const readCheckbox=Array.from(container.querySelectorAll('input')).find(candidate=>candidate.value==='drafts:read');
      if(permission==='drafts:read'&&!input.checked){
        for(const candidate of container.querySelectorAll('input'))if(['drafts:create','drafts:update'].includes(candidate.value))candidate.checked=false;
      }else if(['drafts:create','drafts:update'].includes(permission)&&input.checked&&readCheckbox){readCheckbox.checked=true;}
    });
    label.append(input,text);container.append(label);
  }
}
function checkedPermissions(container){return Array.from(container.querySelectorAll('input:checked'),input=>input.value);}
function field(labelText,input){const label=document.createElement('label');label.append(document.createTextNode(labelText),input);return label;}
function makeButton(label,className,handler){const button=document.createElement('button');button.type='button';button.textContent=label;if(className)button.className=className;button.addEventListener('click',handler);return button;}

async function refreshAccounts(){
  const list=accessElement('#accountList'),error=accessElement('#accountError');
  list.replaceChildren();error.textContent='';
  try{
    const accounts=await accessRequest('/api/super-admin/accounts');
    if(!accounts.length){const empty=document.createElement('p');empty.className='notice';empty.textContent='No Admin or Member accounts have been created.';list.append(empty);return;}
    for(const account of accounts)list.append(renderAccount(account));
  }catch(problem){error.textContent=problem.message;}
}

function renderAccount(account){
  const card=document.createElement('article');card.className='account-card';
  const heading=document.createElement('h3');heading.textContent=`Account #${account.id} · ${account.role} · ${account.active?'Active':'Suspended'}`;card.append(heading);
  const form=document.createElement('form');
  const username=document.createElement('input');username.value=account.username;username.minLength=3;username.maxLength=80;username.pattern='[A-Za-z0-9][A-Za-z0-9._@-]*';username.required=true;form.append(field('Account ID',username));
  const role=document.createElement('select');
  for(const [value,labelText] of [['admin','Admin'],['member','Member']]){const option=document.createElement('option');option.value=value;option.textContent=labelText;role.append(option);}
  role.value=account.role;form.append(field('Role',role));
  const fieldset=document.createElement('fieldset'),legend=document.createElement('legend'),permissions=document.createElement('div');
  legend.textContent='Granular permissions';permissions.className='permission-grid';fieldset.append(legend,permissions);form.append(fieldset);
  renderPermissions(permissions,account.role,account.permissions);
  role.addEventListener('change',()=>renderPermissions(permissions,role.value,accessOptions[role.value].default));
  const actions=document.createElement('div');actions.className='account-actions';
  const error=document.createElement('p');error.className='error';error.setAttribute('role','alert');
  actions.append(makeButton('Save account and permissions','',async()=>{
    error.textContent='';
    try{await accessRequest(`/api/super-admin/accounts/${account.id}`,{method:'PATCH',headers:accessWriteHeaders(),body:JSON.stringify({username:username.value,role:role.value,permissions:checkedPermissions(permissions)})});await refreshAccounts();await refreshAudit();}
    catch(problem){error.textContent=problem.message;}
  }));
  actions.append(makeButton(account.active?'Suspend':'Reactivate','secondary',async()=>{
    error.textContent='';
    try{await accessRequest(`/api/super-admin/accounts/${account.id}`,{method:'PATCH',headers:accessWriteHeaders(),body:JSON.stringify({active:!account.active})});await refreshAccounts();await refreshAudit();}
    catch(problem){error.textContent=problem.message;}
  }));
  actions.append(makeButton('Reset password','secondary',async()=>{
    const password=window.prompt('Enter a new password (at least 14 characters).');
    if(password===null)return;
    error.textContent='';
    try{await accessRequest(`/api/super-admin/accounts/${account.id}/reset-password`,{method:'POST',headers:accessWriteHeaders(),body:JSON.stringify({password})});window.alert('Password reset. Existing sessions for this account were revoked.');await refreshAudit();}
    catch(problem){error.textContent=problem.message;}
  }));
  actions.append(makeButton('Delete account','secondary',async()=>{
    if(!window.confirm(`Permanently delete ${account.username} and their drafts?`))return;
    error.textContent='';
    try{await accessRequest(`/api/super-admin/accounts/${account.id}`,{method:'DELETE',headers:accessWriteHeaders()});await refreshAccounts();await refreshAudit();}
    catch(problem){error.textContent=problem.message;}
  }));
  if(account.role==='admin'&&account.active)actions.append(makeButton('View as Admin','secondary',async()=>{
    error.textContent='';
    try{await accessRequest(`/api/super-admin/impersonate/${account.id}`,{method:'POST',headers:accessWriteHeaders()});location.href='index.html';}
    catch(problem){error.textContent=problem.message;}
  }));
  form.append(actions,error);card.append(form);
  const created=document.createElement('p');created.className='notice';created.textContent=`Created by ${account.created_by} on ${new Date(account.created_at).toLocaleString()}.`;card.append(created);
  return card;
}

async function refreshAudit(){
  const list=accessElement('#auditList');list.replaceChildren();
  try{
    const rows=await accessRequest('/api/super-admin/audit');
    if(!rows.length){const empty=document.createElement('p');empty.className='notice';empty.textContent='No audited actions yet.';list.append(empty);return;}
    for(const row of rows){
      const item=document.createElement('article');item.className='audit-row';
      const description=document.createElement('strong');description.textContent=`${row.actor} · ${row.action} · ${row.resource}${row.reference?` #${row.reference}`:''}`;
      const detail=document.createElement('div');detail.textContent=row.detail||'';
      const time=document.createElement('time');time.dateTime=row.created_at;time.textContent=new Date(row.created_at).toLocaleString();
      item.append(description,detail,time);list.append(item);
    }
  }catch(problem){const error=document.createElement('p');error.className='error';error.textContent=problem.message;list.append(error);}
}

async function initializeAccess(){
  const message=accessElement('#accessMessage');
  try{
    const principal=await accessRequest('/api/auth/me');
    if(!principal.is_super_admin){message.textContent='Super Admin access is required. Your account cannot manage users, roles, or security audit data.';return;}
    accessOptions=await accessRequest('/api/super-admin/permissions');
    message.classList.add('hidden');accessElement('#accessApp').classList.remove('hidden');accessElement('#signOut').classList.remove('hidden');
    const role=accessElement('#createAccountForm [name="role"]');
    renderPermissions(accessElement('#createPermissions'),role.value,accessOptions[role.value].default);
    role.addEventListener('change',()=>renderPermissions(accessElement('#createPermissions'),role.value,accessOptions[role.value].default));
    accessElement('#createAccountForm').addEventListener('submit',async event=>{
      event.preventDefault();const error=accessElement('#createError');error.textContent='';
      const form=new FormData(event.currentTarget);
      try{
        await accessRequest('/api/super-admin/accounts',{method:'POST',headers:accessWriteHeaders(),body:JSON.stringify({username:form.get('username'),password:form.get('password'),role:form.get('role'),permissions:checkedPermissions(accessElement('#createPermissions'))})});
        event.currentTarget.reset();role.value='admin';renderPermissions(accessElement('#createPermissions'),'admin',accessOptions.admin.default);await refreshAccounts();await refreshAudit();
      }catch(problem){error.textContent=problem.message;}
    });
    accessElement('#refreshAccounts').addEventListener('click',refreshAccounts);
    accessElement('#signOut').addEventListener('click',async()=>{try{await accessRequest('/api/auth/logout',{method:'POST',headers:accessWriteHeaders()});}finally{location.href='index.html';}});
    await Promise.all([refreshAccounts(),refreshAudit()]);
  }catch(problem){message.textContent=problem.message==='Authentication required'||problem.message==='Session expired'?'Sign in through the Admin Console first, then open Users & Roles.':problem.message;}
}

initializeAccess();