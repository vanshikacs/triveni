// Vite inserts the exact public build filenames. Private API traffic passes directly to the network.
const root=self.registration.scope;
const prefix='triveni-static:'+new URL(root).pathname+':';
const current=prefix+'__BUILD_KEY__';
const urls=new Set((/* PUBLIC_ASSETS */ []).map(path=>new URL(path,root).href));
const offline=new URL('offline.html',root).href;
self.addEventListener('install',event=>event.waitUntil((async()=>{
  const cache=await caches.open(current);
  await cache.addAll(['offline.html','offline.js','icon-192.png'].map(path=>new Request(new URL(path,root),{credentials:'omit',cache:'reload'})));
})()));
self.addEventListener('activate',event=>event.waitUntil((async()=>{
  for(const name of await caches.keys())if(name.startsWith(prefix)&&name!==current)await caches.delete(name);
  await self.clients.claim();
})()));
self.addEventListener('fetch',event=>{
  const req=event.request,url=new URL(req.url);
  if(req.method!=='GET'||url.origin!==self.location.origin||req.headers.has('Authorization')||req.headers.has('X-Case-Token')||url.search)return;
  if(req.mode==='navigate'&&(url.pathname===new URL(root).pathname||url.pathname===new URL('index.html',root).pathname)){
    event.respondWith((async()=>{
      const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),10000);
      try{
        const response=await fetch(req,{signal:controller.signal});
        if(response.status<500)return response;
        return (await (await caches.open(current)).match(offline))||response;
      }catch{return (await (await caches.open(current)).match(offline))||Response.error();}
      finally{clearTimeout(timer);}
    })());return;
  }
  if(!urls.has(url.href))return;
  event.respondWith((async()=>{
    const cache=await caches.open(current),hit=await cache.match(url.href);
    if(hit)return hit;
    const result=await fetch(new Request(url.href,{credentials:'omit',redirect:'error'}));
    if(result.ok&&result.type==='basic'&&!/private|no-store/i.test(result.headers.get('cache-control')||''))await cache.put(url.href,result.clone());
    return result;
  })());
});
