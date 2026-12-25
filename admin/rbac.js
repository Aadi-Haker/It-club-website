const rbacApiBase=['localhost','127.0.0.1'].includes(location.hostname.toLowerCase())?`${location.protocol}//${location.hostname}:18000`:'',rbacConfiguredApiBase=typeof window.ITCLUB_API_BASE==='string'?window.ITCLUB_API_BASE:rbacApiBase,RBAC_API=rbacConfiguredApiBase.replace(/\/+$/,'');
const rbacPermissionByLabel={
  Overview:'overview:read',
  'Membership applications':'submissions:read',
  'Event registrations':'submissions:read',
  'Contact messages':'submissions:read',
  Events:'events:read',
  Projects:'projects:read',
  'Team members':null,
  'Website content':'content:read',
  'Audit log':null,
};
let activeRbacPrincipal=null;
function rbacCsrf(){return document.cookie.split('; ').find(cookie=>cookie.startsWith('itclub_csrf='))?.split('=').slice(1).join('=')||'';}
async function rbacRequest(path,options={}){
  const response=await fetch(RBAC_API+path,{credentials:'include',...options,headers:{...(options.headers||{})}});
  if(!response.ok){let detail='Request failed';try{detail=(await response.json()).detail||detail;}catch{}throw Error(detail);}
  return response.status===204?null:response.json();
}
function applyRbacPrincipal(principal){
  if(principal.role==='member'){location.href='member.html';return;}
  activeRbacPrincipal=principal;
  const link=document.querySelector('#accessLink');
  if(link)link.classList.toggle('hidden',!principal.is_super_admin);
  document.querySelectorAll('#nav button').forEach(button=>{
    const permission=rbacPermissionByLabel[button.textContent];
    if(permission===null||permission===undefined){if(!principal.is_super_admin)button.remove();return;}
    if(!principal.is_super_admin&&!principal.permissions.includes(permission))button.remove();
  });
  filterRecordActions();
  const banner=document.querySelector('#impersonationStatus');
  if(!banner)return;
  banner.replaceChildren();
  if(!principal.acting_as){banner.classList.add('hidden');return;}
  banner.classList.remove('hidden');
  const message=document.createElement('span');
  message.textContent=`Inspecting Admin account ${principal.acting_as.username}. Super Admin permissions remain active.`;
  const stop=document.createElement('button');
  stop.type='button';stop.className='secondary';stop.textContent='Return to Super Admin view';
  stop.addEventListener('click',async()=>{try{await rbacRequest('/api/super-admin/impersonate',{method:'DELETE',headers:{'X-CSRF-Token':rbacCsrf(),'Origin':location.origin}});location.reload();}catch(error){window.alert(error.message);}});
  banner.append(message,stop);
}
function filterRecordActions(){
  if(!activeRbacPrincipal||activeRbacPrincipal.is_super_admin)return;
  const permissions=new Set(activeRbacPrincipal.permissions);
  const updatePermission={membership:'submissions:moderate',registration:'submissions:moderate',contact:'submissions:moderate',event:'events:update',project:'projects:update',content:'content:update'};
  const deletePermission={membership:'submissions:delete',registration:'submissions:delete',contact:'submissions:delete',event:'events:delete',project:'projects:delete',content:'content:delete'};
  document.querySelectorAll('#content tbody tr').forEach(row=>{
    const kind=row.cells[1]?.textContent?.trim();
    if(!permissions.has(updatePermission[kind]))row.querySelectorAll('[data-status]').forEach(button=>button.remove());
    if(!permissions.has(deletePermission[kind]))row.querySelectorAll('[data-delete]').forEach(button=>button.remove());
  });
}
window.addEventListener('itclub:authenticated',event=>applyRbacPrincipal(event.detail));
const rbacContent=document.querySelector('#content');
if(rbacContent)new MutationObserver(filterRecordActions).observe(rbacContent,{childList:true,subtree:true});
rbacRequest('/api/auth/me').then(applyRbacPrincipal).catch(()=>{});