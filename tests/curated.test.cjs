const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm');
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const app=path.resolve(__dirname,'../app');
const ui=fs.existsSync(path.join(app,'js/player.js'))?app:path.join(app,'src/main/assets/tv-ui');
function fixture(){
  const c=vm.createContext({crypto:crypto.webcrypto,Uint8Array,URL,Intl,location:{protocol:'file:'},tizen:{},setTimeout(){},setInterval(){},clearTimeout(){},matchMedia:()=>({matches:false}),document:{hidden:false}});
  c.window=c;
  for(const name of ['carousel','api'])vm.runInContext(fs.readFileSync(path.join(ui,'js',name+'.js'),'utf8'),c);
  const api=new c.MovieBoxAPI(),requests=[],pages=[];
  api.warm=async()=>{};api.catalogue=async(kind,{sort})=>{pages.push([kind,sort]);return {items:[]};};
  api.native=async(_,args)=>{
    requests.push(args);
    const row={resolution:480,duration:1800,size:50000000,resourceLink:'https://media.invalid/video',se:args.se,ep:args.epFrom};
    if(args.subjectId==='cam')row.qualityTag='HD-CAM';
    if(args.subjectId==='locked')row.requireMemberType=1;
    if(args.subjectId==='short')row.duration=30;
    if(args.subjectId==='bad')row.resourceLink='https://user@media.invalid/video';
    return {list:[row]};
  };
  return {api,requests,pages,carousel:new c.MovieBoxCarousel({interacting:()=>false,canRotate:()=>true,render(){}})};
}
function movie(id,fields={}){return {subjectId:id,title:'Film '+id,subjectType:1,countryName:'US',releaseDate:new Date(Date.now()-86400000).toISOString(),cover:{url:'https://art.invalid/'+id},imdbRatingValue:7,...fields};}
test('ranked and current eligible 480p movies and Hindi shows only, with no rail mutations',async()=>{
  const {api,requests,carousel}=fixture();
  const rows=[movie('one'),movie('show',{countryName:'India',originalLanguage:'hi',subjectType:2,currentSeason:{se:4}}),
    movie('dub',{title:'Film one [Hindi]'}),movie('outside',{countryName:'UK'}),movie('south',{countryName:'India',language:'Tamil'}),
    movie('future',{releaseDate:'2099-01-01'}),movie('old',{releaseDate:'2020-01-01'}),movie('few',{imdbVotes:80}),movie('cam',{title:'Neutral title'}),movie('locked'),movie('short'),movie('bad')];
  const before=JSON.stringify(rows);
  await carousel.load(api,{title:'Trending',items:rows});
  assert.deepEqual(Array.from(carousel.items,x=>x.subjectId).sort(),['one','show']);
  assert.equal(requests.length,6);assert.equal(requests.find(x=>x.subjectId==='show').se,4);
  assert.equal(JSON.stringify(rows),before);assert.equal(api.captionCache.size,0);
});
test('eight-offer cap, two ranked pages maximum, and no unavailable fallback',async()=>{
  const {api,requests,pages,carousel}=fixture();
  await carousel.load(api,Array.from({length:50},(_,i)=>movie(String(i+1),{imdbVotes:1500})));
  assert.equal(requests.length,8);assert.equal(pages.length,2);assert.equal(carousel.items.length,8);
  await carousel.load(api,[movie('none',{hasResource:false,rank:1}),movie('unknown')]);
  assert.equal(carousel.current(),null);
});

test('availability false, mixed and duplicate bad options reject the entire hero without downloading',async()=>{
  const {api,carousel}=fixture(),clean={resolution:480,size:6000000,duration:600,resourceLink:'https://media.invalid/a'};
  for(const list of [[{...clean,isAvailable:false}],[clean,{...clean,resolution:1080,quality:'CAM'}],[{...clean,qualityTag:'HD-CAM'},clean],[clean,{...clean,isAvailable:false}]]){
    api.native=async()=>({list});
    await carousel.load(api,[movie('sample',{rank:1})]);assert.equal(carousel.current(),null);
  }
  api.native=async()=>({list:[clean]});
  await carousel.load(api,[movie('sample',{rank:1,isAvailable:false})]);assert.equal(carousel.current(),null);
  await carousel.load(api,[movie('sample',{rank:1})]);assert.equal(carousel.current().subjectId,'sample');
});
