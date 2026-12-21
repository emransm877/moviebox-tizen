(function (global) {
  'use strict';
  var edition=/\s*\[(?:Hindi|English|Tamil|Telugu|Bengali|Bangla|Kannada|Malayalam|Marathi|Punjabi|Urdu|Arabic|Spanish|French|Portuguese|Japanese|Korean|Chinese|Indonesian|Thai|Vietnamese|Turkish|Russian|German|Italian)\]\s*$/i;
  function visualKeys(item){var value=item.cover,record=typeof value==='string'?{url:value}:value||{},source=record.url||'',cover='',year=(String(item.releaseDate||'').match(/^\d{4}(?:$|-)/)||[''])[0].slice(0,4),title=String(item.title||'').replace(edition,'').trim().replace(/\s+/g,' ').toLocaleLowerCase();try{var parsed=new URL(source);if(/^https?:$/.test(parsed.protocol))cover=parsed.hostname.toLowerCase()+parsed.pathname;}catch(_){}return {cover:cover,title:year?title+'|'+year+'|'+Number(item.subjectType):''};}
  function unique(items){var ids={},covers={},titles={},result=[];(items||[]).forEach(function(item){if(!item)return;var id=String(item.subjectId||''),keys=visualKeys(item);if(!id||!item.title||![1,2].includes(Number(item.subjectType))||ids[id]||(keys.cover&&covers[keys.cover])||(keys.title&&titles[keys.title]))return;ids[id]=true;if(keys.cover)covers[keys.cover]=true;if(keys.title)titles[keys.title]=true;result.push(item);});return result;}
  function Carousel(options) {
    this.options=options; this.items=[]; this.index=0; this.paused=false; this.loaded=false; this.loading=false;
    this.timer=null;this.idleUntil=0;
  }
  Carousel.prototype.current=function () { return this.items[this.index] || null; };
  Carousel.prototype.set=function (items) {
    this.retained=(items||[]).slice();var previous=this.current(),clean=unique(items),seen={};clean.forEach(function(item){seen[String(item.subjectId)]=true;});
    if (!clean.length) return;
    if (previous && this.options.interacting() && !seen[String(previous.subjectId)]) clean=unique([previous].concat(clean));
    this.items=clean.slice(0,100); this.index=previous ? this.items.findIndex(function (item) { return String(item.subjectId)===String(previous.subjectId); }) : 0;
    if (this.index<0) this.index=0;
    this.render();this.schedule(2000);
  };
  Carousel.prototype.render=function () { this.options.render(this.current(),this.index,this.items.length,this.paused); };
  Carousel.prototype.move=function (step,automatic) {
    if (!this.items.length || (automatic && !this.options.canRotate())) return;
    if(!automatic)this.interact();
    this.index=(this.index+step+this.items.length)%this.items.length; this.render();
  };
  Carousel.prototype.interact=function(){this.idleUntil=Date.now()+8000;this.schedule(8000);};
  Carousel.prototype.schedule=function(delay){clearTimeout(this.timer);var self=this;if(this.paused||document.hidden||global.matchMedia('(prefers-reduced-motion: reduce)').matches)return;var remaining=this.idleUntil-Date.now();this.timer=setTimeout(function(){if(Date.now()<self.idleUntil){self.schedule();return;}if(!self.paused&&!document.hidden&&!global.matchMedia('(prefers-reduced-motion: reduce)').matches&&self.options.canRotate())self.move(1,true);self.schedule(6000);},remaining>0?remaining:(delay||6000));};
  Carousel.prototype.pause=function(value){this.paused=value!==false;clearTimeout(this.timer);this.render();if(!this.paused)this.schedule(2000);};
  Carousel.prototype.toggle=function () { this.pause(!this.paused); };
  Carousel.prototype.visibilityChanged=function(){clearTimeout(this.timer);if(!document.hidden&&!this.paused)this.schedule(2000);};
  var poor=/(^|[^a-z0-9])((hd|hq)?[ ._-]?cam(rip|print|era print)?|ts|tc|telesync|telecine|pre[ ._-]?dvd(rip)?|screener|trailer|teaser|preview|low quality|coming soon|not yet released|unavailable)(?![a-z0-9])/i;
  var ranked=/\b(trending|popular|hottest|most watched|top\s*\d+|blockbusters?)\b/i;
  function enabled(value){return /^(true|1)$/i.test(String(value));}
  function safe(row){
    if(!row||typeof row!=='object')return false;
    var flags=['isCam','isCAM','cam','isTrailer','isPreview','isComingSoon','isForbid','limited','vipLocked','vip_locked','isVip','locked','requireMemberType','requiredVipLevel','isUnavailable','isLowQuality'];
    if(flags.some(function(k){return !/^(false|0|)$/i.test(String(row[k]||''));}))return false;
    if(('hasResource' in row&&!enabled(row.hasResource))||('isAvailable' in row&&!enabled(row.isAvailable)))return false;
    if(row.accessStrategy&&!safe(row.accessStrategy))return false;
    return !['title','name','quality','qualityTag','qualityLabel','versionName','resourceName','fileName','releaseStatus','status','tags','labels','resourceDetectors','coverLabel','corner'].some(function(k){return poor.test(String(row[k]||''));});
  }
  Carousel.validOffer=function(batch,row,size,duration){
    if(!safe(batch)||!safe(row)||!(duration>=300&&size>=3145728)||!Number.isFinite(duration)||!Number.isFinite(size))return false;
    try{return !poor.test(decodeURIComponent(new URL(row.resourceLink).pathname));}catch(_){return false;}
  };
  function recent(value,today){
    var stamp=String(value||'').split('T')[0];
    if(!/^\d{4}-\d{2}-\d{2}$/.test(stamp))return false;
    var date=new Date(stamp+'T00:00:00Z'),delta=today-date.getTime();
    return delta>=0&&delta<=365*86400000&&date.toISOString().slice(0,10)===stamp;
  }
  function popular(row,fromRankedFeed){
    if(['rank','popularityRank','trendingRank'].some(function(k){return Number(row[k])>0;})||
       ['isTrending','trending','isPopular'].some(function(k){return enabled(row[k]);}))return true;
    var votes=['imdbRatingCount','imdbVoteCount','imdbVotes'].filter(function(k){return row[k]!=null&&row[k]!=='';});
    if(votes.length)return votes.some(function(k){return Number(String(row[k]).replace(/,/g,''))>=1000;});
    return fromRankedFeed&&Number(row.imdbRatingValue)>=6&&Number(row.imdbRatingValue)<=10;
  }
  function market(row){
    var country=String(row.countryName||row.country||row.countryCode||'').trim().toLowerCase();
    var original=(Array.isArray(row.dubs)?row.dubs:[]).find(function(d){return d&&enabled(d.original);})||{};
    var language=String(row.originalLanguage||row.originalLanguageCode||row.originalLan||original.lanCode||original.lanName||row.language||row.lanName||row.lanCode||'').trim().toLowerCase().split(/[-_]/)[0];
    if(/^(us|usa|u\.s\.a\.|united states( of america)?)$/.test(country)&&/^(en|english|eng|)$/.test(language))return 'US';
    if(/^(in|india|ind)$/.test(country)&&(/^(hi|hin|hindi)$/.test(language)||(!language&&/\bbollywood\b/i.test([row.industry,row.genre,row.tags,row.category].join(' ')))))return 'IN';
    return '';
  }
  function candidate(row,fromRankedFeed,today){
    var type=Number(row.subjectType),id=String(row.subjectId||'').trim(),title=String(row.title||'').trim(),region=market(row);
    if(!id||id==='0'||!region||![1,2].includes(type)||!safe(row)||!popular(row,fromRankedFeed)||
       typeof row.title!=='string'||/^(unknown|untitled|n\/a|)$/i.test(title))return null;
    var art=typeof row.cover==='string'?row.cover:(row.cover||{}).url;
    try{var url=new URL(art);if(url.protocol!=='https:'||!url.hostname||url.username||url.password||url.pathname==='/')return null;}catch(_){return null;}
    var season=0,episode=0,date=row.releaseDate;
    if(type===2){
      var current=row.currentSeason||{};
      if(typeof current!=='object')current={se:current};
      if(!safe(current))return null;
      season=Number(current.se||row.seasonNumber||1);episode=Number(current.firstEpisode||1);
      if(!Number.isInteger(season)||!Number.isInteger(episode)||season<1||episode<1)return null;
      date=current.releaseDate||row.seasonReleaseDate||date;
    }
    if(!recent(date,today))return null;
    return {row:row,season:season,episode:episode,bucket:region+type};
  }
  function randomized(items){
    for(var i=items.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1)),tmp=items[i];items[i]=items[j];items[j]=tmp;}
    return items;
  }
  Carousel.prototype.load=async function(api,home){
    var token=this.requestId=(this.requestId||0)+1, self=this;
    var now=new Date(),today=Date.UTC(now.getFullYear(),now.getMonth(),now.getDate());
    var ids=new Set(),titles=new Set(),covers=new Set(),groups=new Map(),offers=[];
    function add(value,rankedFeed,depth){
      if(!value||typeof value!=='object'||depth>8)return;
      if(Array.isArray(value)){value.forEach(function(row){add(row,rankedFeed,depth+1);});return;}
      if(value.subjectId&&value.title){
        var item=candidate(value,rankedFeed,today);
        if(!item)return;
        var keys=visualKeys(value),id=String(value.subjectId),key=keys.title||value.title.trim().toLowerCase();
        if(ids.has(id)||titles.has(key)||covers.has(keys.cover))return;
        ids.add(id);titles.add(key);covers.add(keys.cover);
        if(!groups.has(item.bucket))groups.set(item.bucket,[]);
        groups.get(item.bucket).push(item);
        return;
      }
      var isRanked=rankedFeed||ranked.test([value.title,value.name,value.sectionTitle].join(' '));
      ['subject','subjects','items','subjectList','operatingList','list','data','tabs'].forEach(function(k){add(value[k],isRanked,depth+1);});
    }
    this.loading=true;this.loaded=false;this.items=[];this.index=0;this.render();
    function stale(){return token!==self.requestId;}
    try{
      add(home,false,0);
      // One Hottest page per type at most. Never replace the normal catalogue.
      for(var kind of ['movies','tv']){
        if(stale()||(ids.size>=8&&groups.size===4))break;
        try{add(await api.catalogue(kind,{sort:'Hottest'},1),true,0);}
        catch(e){if(/HTTP (401|403|429|441)/.test(e.message))return;}
      }
      var pools=randomized(Array.from(groups.values()).map(randomized)),remaining=8;
      // Serial metadata checks. No stream requests, downloads or image preloads here.
      while(pools.length&&remaining>0&&!stale()){
        var pool=pools.shift(),entry=pool.pop();
        if(pool.length)pools.push(pool);
        remaining--;
        try{
          if(await api.playback(entry.row,entry.season,entry.episode,true)===true)offers.push(entry.row);
        }catch(e){if(/HTTP (401|403|429|441)|timed out|cannot reach|check your connection/i.test(e.message))break;}
      }
    }finally{
      if(!stale()){
        this.loaded=true;this.loading=false;
        if(offers.length)this.set(offers);
        else this.render();
      }
    }
  };
  Carousel.unique=unique;Carousel.visualKeys=visualKeys;
  global.MovieBoxCarousel=Carousel;
})(window);
