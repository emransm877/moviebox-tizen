const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm');
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const app=path.resolve(__dirname,'../app');
const ui=fs.existsSync(path.join(app,'js/player.js'))?app:path.join(app,'src/main/assets/tv-ui');
function fixture(native){
  let timer;
  const menu={options:[{value:'auto',text:'Auto · 480p'},{value:'480'}],value:'480',
    add(option,index){this.options.splice(index,0,option);}};
  const context=vm.createContext({crypto:crypto.webcrypto,Uint8Array,URL,Intl,location:{protocol:'file:'},tizen:{},
    setTimeout(fn,ms){timer={fn,ms};},clearTimeout(){timer=null;},document:{getElementById:id=>id==='quality-select'?menu:null},
    Option:function(text,value){this.text=text;this.value=value;}});
  context.window=context;
  for(const file of ['api','player'])vm.runInContext(fs.readFileSync(path.join(ui,'js',file+'.js'),'utf8'),context);
  const api=new context.MovieBoxAPI();api.warm=async()=>{};api.native=(route,p)=>native(p.resolution,p);
  return {load:()=>api.playback({subjectType:2,subjectId:'example'},1,3),menu,
    start(stream){
      const player=Object.assign(Object.create(context.MovieBoxPlayer.prototype),{
        stream,streams:[stream],active:true,epoch:5,preference:'480',position:55321,paused:true});
      player.refreshQualities(stream,5);return player;
    },
    fire(){assert.equal(timer.ms,2500);timer.fn();},timer:()=>timer};
}
const row=(resolution,fields={})=>({resolution,se:1,ep:3,resourceId:'id'+resolution,resourceLink:'https://example.invalid/'+resolution,
  duration:2100,size:10000000,...fields});
const batch=(list,qualities)=>({list,collectionResolutions:qualities.map(q=>typeof q==='number'?{resolution:q,requireMemberType:0}:q)});
const settled=()=>new Promise(resolve=>setImmediate(resolve));

test('one delayed recovery restores advertised 4K and HD without replacing paused playback or its selection',async()=>{
  const calls=[];
  const f=fixture((q,p)=>{
    calls.push(q);assert.equal(p.se,1);assert.equal(p.epFrom,3);
    if(calls.length<=3){
      if(q===720)throw Error('Service HTTP 503');
      return batch([row(480)],[480,720,1080,2160]);
    }
    return batch([row(q)],[480,720,1080,2160]);
  });
  const [sd]=await f.load(),player=f.start(sd);
  assert.deepEqual(calls,[1080,720,2160]);f.fire();await settled();
  assert.deepEqual(calls,[1080,720,2160,2160,1080,720]);
  assert.deepEqual(f.menu.options.map(o=>o.value),['auto','2160','1080','720','480']);
  assert.equal(f.menu.options[0].text,'Auto · 480p');assert.equal(f.menu.value,'480');
  assert.equal(player.paused,true);assert.equal(player.stream,sd);assert.equal(player.position,55321);
  assert.equal(player.preference,'480');await sd.refreshQualities();assert.equal(calls.length,6);
});
test('only 480p with no higher advertised and unlocked option never starts recovery',async()=>{
  for(const qualities of [[480],[480,{resolution:720,vipLocked:true},{resolution:2160,requireMemberType:1}]]){
    const calls=[];const f=fixture(q=>{calls.push(q);return batch([row(480)],qualities);});
    f.start((await f.load())[0]);assert.equal(f.timer(),null);assert.deepEqual(calls,[1080]);
  }
});
test('403, 429 and service refusals stop automatic lookups',async()=>{
  for(const message of ['Service HTTP 403','Service HTTP 429','Membership required']){
    const f=fixture(q=>{if(q===720)throw Error(message);return batch([row(480)],[480,720]);});
    f.start((await f.load())[0]);assert.equal(f.timer(),null);
  }
});
test('new locks, another episode, unadvertised rows, fallback and other cuts never enter the menu',async()=>{
  let refresh=false;
  const f=fixture(q=>refresh?batch([row(2160),row(1080,{ep:4}),row(720,{duration:2222}),row(480),row(1440)],
    [{resolution:2160,requireMemberType:1},720,1080]):batch([row(480)],[480,720,1080,2160]));
  const [sd]=await f.load(),player=f.start(sd);refresh=true;f.fire();await settled();
  assert.deepEqual(f.menu.options.map(o=>o.value),['auto','480']);assert.equal(player.streams.length,1);
});
test('an in-flight result cannot overwrite the next episode',async()=>{
  let resolve,requests=0;
  const f=fixture(()=>++requests===1?batch([row(480)],[480,1080]):new Promise(r=>{resolve=r;}));
  const player=f.start((await f.load())[0]);f.fire();player.epoch++;resolve(batch([row(1080)],[1080]));await settled();
  assert.equal(player.streams.length,1);assert.equal(f.menu.options.length,2);
});
test('persistent 480p fallback stays accurately labelled and retry count is capped',async()=>{
  const calls=[];const f=fixture(q=>{calls.push(q);return batch([row(480)],[480,540,720,1080,1440,2160]);});
  const [sd]=await f.load();const n=calls.length;f.start(sd);f.fire();await settled();
  assert.equal(calls.length,n+3);assert.equal(f.menu.options.length,2);assert.equal(f.menu.value,'480');
});

test('missing metadata permits one normal retry and rejects invalid recovery URLs',async()=>{
  for(const link of [{},'http://example.invalid/hd','https://user@media.invalid/hd','https://media.invalid/video']){
    let n=0;const f=fixture(q=>{assert.equal(q,1080);return batch([++n===1?row(480):row(1080,{resourceLink:link})],[]);});
    f.start((await f.load())[0]);f.fire();await settled();
    assert.equal(f.menu.options.length,link==='https://media.invalid/video'?3:2);assert.equal(n,2);
  }
});
