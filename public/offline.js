const field=document.querySelector('#draft');
const result=document.querySelector('#result');
const key=location.pathname.startsWith('/jury-workspace/')?'triveni-hosted-jury:triveni-opt-in-draft':'triveni-opt-in-draft';
try {field.value=sessionStorage.getItem(key)||'';} catch {result.textContent='Tab storage unavailable.';}
document.querySelector('#save').onclick=()=>{try{sessionStorage.setItem(key,field.value);result.textContent='Draft saved in this tab. Submission requires a connection.';}catch{result.textContent='Draft storage unavailable. Keep this page open.';}};
document.querySelector('#clear').onclick=()=>{try{sessionStorage.removeItem(key);field.value='';result.textContent='Draft cleared.';}catch{result.textContent='Tab storage unavailable.';}};
document.querySelector('#retry').onclick=()=>location.reload();
