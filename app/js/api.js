/* Standalone Tizen adapter. Browser preview uses the optional loopback dev server. */
(function(root) {
  'use strict';
  const C = root.MovieBoxCrypto;
  const NATIVE = 'https://api6.aoneroom.com', PREFIX = '/wefeed-mobile-bff';
  const WEB = 'https://h5-api.aoneroom.com/wefeed-h5api-bff';
  function query(value) { return Object.keys(value).map(k => encodeURIComponent(k)+'='+encodeURIComponent(value[k])).join('&'); }
  function randomId() {
    const data = new Uint8Array(16); crypto.getRandomValues(data);
    return Array.from(data).map(v => v.toString(16).padStart(2,'0')).join('');
  }
  class MovieBoxAPI {
    constructor() {
      this.bannerIndex = {};
      this.webToken = ''; this.nativeToken = ''; this.warming = null; this.captionCache = new Map(); this.resourceContext = new Map(); this.captionTimes = new Map();
      this.detailCache = new Map(); this.detailPending = new Map();
      this.preview = !root.tizen && /^https?:$/.test(location.protocol);
      this.streamUserAgent = root.MovieBoxMediaUserAgent || 'com.community.oneroom/50020104 (Linux; U; Android 17; en_US; TizenTV; Build/LOCAL; Cronet/135.0.7012.3) MovieBoxTV/0.1';
      this.client = {package_name:'com.community.oneroom',version_name:'4.0.03.0930.03',version_code:50020104,
        os:'android',os_version:'17',device_id:randomId(),gaid:randomId().slice(0,16),install_ch:'google-play',install_store:'gp',
        brand:'Samsung',model:'TizenTV',system_language:'en',net:'NETWORK_WIFI',region:'US',timezone:Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC',
        sp_code:'20801','X-Child-UID':'','X-Play-Mode':'2','X-Idle-Data':'1','X-Family-Mode':'0','X-Content-Mode':'0'};
    }
    async proxy(method,args) {
      const response = await fetch('/dev-api', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({method:method,args:args || []})});
      const result = await response.json(); if (!response.ok || result.error) throw new Error(result.error || 'Preview service unavailable'); return root.MovieBoxArtwork ? root.MovieBoxArtwork.prepare(result.data,this.bannerIndex) : result.data;
    }
    request(url, body, headers, native) {
      return new Promise((resolve,reject) => {
        const xhr = new XMLHttpRequest(); xhr.open(body == null ? 'GET' : 'POST',url,true); xhr.timeout=18000;
        Object.keys(headers || {}).forEach(k => xhr.setRequestHeader(k,headers[k]));
        xhr.onload=() => {
          try {
            if (xhr.status < 200 || xhr.status >= 300) throw new Error('Service HTTP '+xhr.status);
            const user=xhr.getResponseHeader('x-user'); if (user) { const token=JSON.parse(user).token; if(native)this.nativeToken=token;else this.webToken=token; }
            const result=JSON.parse(xhr.responseText); if(result.code != null && Number(result.code)!==0)throw new Error(result.message || 'Service refused this request');
            const data=result.data == null ? result : result.data;
            resolve(root.MovieBoxArtwork ? root.MovieBoxArtwork.prepare(data,this.bannerIndex) : data);
          } catch(error) { reject(error); }
        };
        xhr.onerror=() => reject(new Error('Cannot reach MovieBox. Check the TV network.'));
        xhr.ontimeout=() => reject(new Error('MovieBox request timed out. Try again.'));
        xhr.send(body == null ? null : body);
      });
    }
    web(path, body) {
      const ts=String(Math.floor(Date.now()/1000));
      const headers={'Accept':'application/json','Content-Type':'application/json','X-Request-Lang':'en','X-Client-Info':JSON.stringify({timezone:this.client.timezone}),'X-Vip-Restrict':'1'};
      if(this.webToken)headers.Authorization='Bearer '+this.webToken;
      else headers['X-Client-Token']=ts+','+C.md5(ts.split('').reverse().join(''));
      return this.request(WEB+path,body==null?null:JSON.stringify(body),headers,false);
    }
    native(path,params,body) {
      const url=NATIVE+PREFIX+path+(params?'?'+query(params):'');
      const parsed=new URL(url); const sorted=Array.from(parsed.searchParams.keys()).sort().map(k=>k+'='+parsed.searchParams.get(k)).join('&');
      const canonical=parsed.pathname+(sorted?'?'+sorted:''); const ts=String(Date.now());
      const key=Array.from(atob('76iRl07s0xSN9jqmEWAt79EBJZulIQIsV64FZr2O')).map(c=>c.charCodeAt(0));
      const payload=body==null?null:JSON.stringify(body),data=payload==null?null:C.bytes(payload),method=payload==null?'GET':'POST';
      const signature=C.base64(C.hmac(key,[method,'application/json','application/json',data?String(data.length):'',ts,data?C.md5(data.slice(0,102400)):'',canonical].join('\n')));
      const headers={'Accept':'application/json','Content-Type':'application/json','X-Client-Token':ts+','+C.md5(ts.split('').reverse().join('')),
        'x-tr-signature':ts+'|2|'+signature,'X-Client-Info':JSON.stringify(this.client),'X-Client-Status':'0',
        'X-Child-UID':'','X-Play-Mode':'2','X-Idle-Data':'1','X-Family-Mode':'0','X-Content-Mode':'0'};
      if(this.nativeToken)headers.Authorization='Bearer '+this.nativeToken;
      return this.request(url,payload,headers,true);
    }
    warm() {
      if(!this.warming)this.warming=this.native('/tab-operating',{page:1,tabId:0,version:''}).catch(error=>{this.warming=null;throw error;});
      return this.warming;
    }
    async home() { if(this.preview)return this.proxy('home'); this.warm().catch(()=>{}); return this.web('/home?host=movieboxhd.net'); }
    async catalogue(kind,filters,page) {
      const body=root.MovieBoxCatalogue.body(kind,filters,page);
      if(this.preview)return this.proxy('catalogue',[kind,filters||{},body.page]);
      const result=await this.web('/subject/filter',body),pager=result.pager||{};
      return Object.assign({},result,{hasMore:pager.hasMore===true||pager.hasMore===1,nextPage:Number(pager.nextPage)||body.page+1});
    }
    async search(keyword,page) { if(this.preview)return this.proxy('search',[keyword,page||1]);await this.warm();const result=await this.native('/subject-api/search',{host:NATIVE},{keyword:keyword,page:page||1,perPage:10,subjectType:0});return Object.assign({},result,{hasMore:!!(result.pager&&result.pager.hasMore),nextPage:result.pager&&result.pager.nextPage}); }
    async suggest(keyword) { if(this.preview)return this.proxy('suggest',[keyword]);await this.warm();const result=await this.native('/subject-api/search-suggest',{keyword:keyword,perPage:10,resultMode:0});return result.items||[]; }
    async detail(subject) {
      if(!this.preview)await this.warm();
      const identity=this.nativeToken,key=JSON.stringify([identity,String(subject.subjectId),Number(subject.subjectType)]),now=Date.now();
      const clone=value=>JSON.parse(JSON.stringify(value)),cached=this.detailCache.get(key);
      if(cached&&now-cached.at<60000){this.detailCache.delete(key);this.detailCache.set(key,cached);return clone(cached.data);}
      if(cached)this.detailCache.delete(key);
      if(this.detailPending.has(key))return clone(await this.detailPending.get(key));
      const load=async()=>{
        let result;
        if(this.preview)result=await this.proxy('detail',[subject]);
        else {
          const params={host:NATIVE,subjectId:subject.subjectId};
          const season=Number(subject.subjectType)===2?this.native('/subject-api/season-info',params).then(data=>({data}),error=>({error})):null;
          const actual=await this.native('/subject-api/get',params);
          if(!actual||String(actual.subjectId)!==String(subject.subjectId)||![1,2].includes(Number(actual.subjectType)))throw new Error('Title details did not match the selected title.');
          result={subject:actual,isSeries:Number(actual.subjectType)===2,resource:{seasons:[]}};
          if(result.isSeries){const metadata=season?await season:{data:await this.native('/subject-api/season-info',params)};if(metadata.error)throw metadata.error;if(metadata.data&&metadata.data.subjectId!=null&&String(metadata.data.subjectId)!==String(subject.subjectId))throw new Error('Episode details did not match the selected title.');result.resource.seasons=(metadata.data||{}).seasons||[];}
        }
        if(!result||!result.subject||String(result.subject.subjectId)!==String(subject.subjectId)||![1,2].includes(Number(result.subject.subjectType)))throw new Error('Title details did not match the selected title.');
        if(identity===this.nativeToken){this.detailCache.set(key,{at:Date.now(),data:clone(result)});while(this.detailCache.size>64)this.detailCache.delete(this.detailCache.keys().next().value);}
        return result;
      };
      const pending=load();this.detailPending.set(key,pending);
      try{return clone(await pending);}finally{this.detailPending.delete(key);}
    }
    async playback(subject,season,episode,offerOnly=false) {
      if(offerOnly&&this.preview)return false;
      if(this.preview)return this.proxy('playback',[subject,season||0,episode||0]);
      await this.warm();if(Number(subject.subjectType)===1)season=episode=0;
      if(Number(subject.subjectType)===2 && !(season>0 && episode>0))throw new Error('Choose a season and episode.');
      const fetchQuality=resolution=>this.native('/subject-api/resource',{host:NATIVE,subjectId:subject.subjectId,page:1,perPage:20,all:0,startPosition:1,endPosition:1,pagerMode:season>0?2:0,resolution:resolution,se:season||0,epFrom:episode||0,epTo:episode||0});
      const first=await fetchQuality(1080), found=new Map(), locked=new Set(), allowed=new Set();
      const restricted=row=>Number(row.requireMemberType||0)!==0||!!row.vipLocked||!!row.vip_locked||!!row.limited;
      function httpsMedia(value){
        if(typeof value!=='string'||/\s/.test(value))return false;
        try{
          const url=new URL(value);
          return url.protocol==='https:'&&!!url.hostname&&!url.username&&!url.password&&url.pathname!=='/';
        }catch(_){return false;}
      }
      let refused=false;
      const collect=(batch,recovery=false)=>{
        if(restricted(batch)){refused=true;return;}
        // A denial in any response takes precedence over missing flags elsewhere.
        (batch.collectionResolutions||[]).forEach(row=>{
          const q=Number(row.resolution);
          if(restricted(row))locked.add(q);
          else if(batch===first&&Number.isInteger(q)&&q>0&&q<=2160)allowed.add(q);
        });
        (batch.list||[]).forEach(row=>{
          if(restricted(row))locked.add(Number(row.resolution||batch.resolution));
        });
        locked.forEach(q=>found.delete(q));
        (batch.list||[]).forEach(item=>{
          const quality=Number(item.resolution||batch.resolution||0),duration=Number(item.duration||0),size=Number(item.size||0);
          if(season>0&&(Number(item.se)!==Number(season)||Number(item.ep)!==Number(episode)))return;
          if(!item.resourceLink||restricted(item)||!Number.isInteger(quality)||quality<=0||quality>2160||locked.has(quality))return;
          if(recovery&&!httpsMedia(item.resourceLink))return;
          if(recovery&&(quality<=480||(allowed.size&&!allowed.has(quality))))return;
          if(offerOnly){
            // Every selectable row must be usable, including same-resolution alternatives.
            if(!httpsMedia(item.resourceLink)||!root.MovieBoxCarousel.validOffer(batch,item,size,duration))refused=true;
            else found.set(quality,true);
            return;
          }
          if(duration>0 && size>0 && size<3145728)return;
          const stream={url:item.resourceLink,resolutions:quality,duration:duration,size:size,id:String(item.resourceId||''),
            headers:{'User-Agent':this.streamUserAgent},season:Number(item.se||0),episode:Number(item.ep||0)};
          if(!found.has(quality)||size>found.get(quality).size)found.set(quality,stream);
          this.captionCache.set(subject.subjectId+':'+stream.id,item.extCaptions||[]);
          this.captionTimes.set(subject.subjectId+':'+stream.id,Date.now());
          this.resourceContext.set(subject.subjectId+':'+stream.id,{season:stream.season,episode:stream.episode,
            encodedEpisode:Number(item.episode || item.ep || 0),duration:duration});
        });
      };
      collect(first);
      if(offerOnly)return !refused&&found.size>0;
      if(refused)throw new Error('No playable unlocked stream is available.');
      let retryable=true;
      const lookup=async(q,recovery)=>{
        try{collect(await fetchQuality(q),recovery);}
        catch(error){
          // Never repeat a service refusal, access error or rate limit.
          if(!/timed? ?out|network|cannot reach|check your connection|Service HTTP (408|500|502|503|504)$/i.test(error.message))retryable=false;
        }
      };
      const missing=()=>Array.from(allowed).filter(q=>!locked.has(q)&&!found.has(q));
      await Promise.all(missing().filter(q=>q!==1080).map(q=>lookup(q,false)));
      const sorted=()=>Array.from(found.values()).sort((a,b)=>b.resolutions-a.resolutions);
      const streams=sorted();
      if(!streams.length)throw new Error('No playable unlocked stream is available.');
      const retry=missing().filter(q=>q>480).sort((a,b)=>b-a).slice(0,3);
      // Missing metadata permits one repeat of the original normal request only.
      if(!allowed.size)retry.push(1080);
      if(!refused&&!locked.size&&retryable&&retry.length&&streams.length===1&&streams[0].resolutions===480){
        // Share one delayed refresh across repeated opens of this cached source.
        let pending;
        Object.defineProperty(streams[0],'refreshQualities',{value:()=>{
          if(!pending)pending=Promise.all(retry.map(q=>lookup(q,true))).then(()=>sorted().filter(s=>s.resolutions>480));
          return pending;
        }});
      }
      return streams;
    }
    async captions(subject,id,options) {
      if(this.preview)return this.proxy('captions',[subject,id]);const cached=this.captionCache.get(subject.subjectId+':'+id);
      options=options||{};
      if(!options.refresh&&cached&&cached.length&&Date.now()-(this.captionTimes.get(subject.subjectId+':'+id)||0)<240000)return {captions:cached};
      const context=this.resourceContext.get(subject.subjectId+':'+id)||{};
      const endpoints=[['/subject-api/get-ext-captions',{resourceId:id,episode:context.encodedEpisode||context.episode||0}],
        ['/subject-api/get-stream-captions',{streamId:id}]];
      let failure=null, succeeded=false;
      for(const [path,params] of endpoints){
        try {
          const result=await this.native(path,Object.assign({host:NATIVE,subjectId:subject.subjectId},params));succeeded=true;
          const captions=Array.isArray(result)?result:result.captions||result.extCaptions||result.list||result.items||[];
          if(captions.length){this.captionCache.set(subject.subjectId+':'+id,captions);this.captionTimes.set(subject.subjectId+':'+id,Date.now());return {captions:captions};}
        }catch(error){failure=error;}
      }
      if(options.variantFallback!==false&&context.duration>0){
        const prefix=subject.subjectId+':';
        const peers=Array.from(this.resourceContext.entries()).filter(([key,peer])=>key.indexOf(prefix)===0&&key!==prefix+id&&peer.season===context.season&&peer.episode===context.episode&&Math.abs(peer.duration-context.duration)<=2).slice(0,3);
        for(const [key] of peers){
          try{const result=await this.captions(subject,key.slice(prefix.length),{refresh:options.refresh,variantFallback:false});if(result.captions.length)return result;}catch(error){failure=error;}
        }
      }
      if(failure&&!succeeded)throw failure;
      return {captions:[]};
    }
    async text(url,headers) {
      if(this.preview)return this.proxy('text',[url,headers||{}]);
      const response=await fetch(url);if(!response.ok)throw new Error('Subtitle download failed');return response.text();
    }
  }
  root.MovieBoxAPI=MovieBoxAPI;
})(typeof globalThis!=='undefined'?globalThis:window);
