const test=require('node:test'),assert=require('node:assert/strict'),fs=require('fs'),vm=require('vm'),path=require('path');
const context={window:{}};vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../app/js/series-policy.js'),'utf8'),context);
const policy=context.window.MovieBoxSeriesPolicy;
test('normal episode prompt shifts exactly one minute earlier',()=>{
  assert.equal(policy.promptAt(2400000,{}),2310000);
  assert.equal(policy.promptAt(100000,{}),30000);
});
test('valid credits marker also shifts one minute without inventing markers',()=>{
  assert.equal(policy.promptAt(2400000,{creditsStartMs:2200000}),2140000);
  for(const marker of [0,100,1200000,2400000,Infinity,'broken'])assert.equal(policy.promptAt(2400000,{creditsStartMs:marker}),2310000);
});
test('short video earliest prompt clamps to zero; unknown/nonfinite durations never prompt',()=>{
  for(const duration of [1,4000,50000])assert.equal(policy.promptAt(duration,{}),0);
  for(const duration of [0,-1,NaN,Infinity,-Infinity,undefined,'broken'])assert.equal(policy.promptAt(duration,{}),null);
});
test('episode order and final episode behavior unchanged',()=>{
  const seasons=[{se:1,episodeNumbers:[1,3]},{se:2,episodeNumbers:[1,5]}];
  assert.equal(JSON.stringify(policy.next(seasons,1,3)),JSON.stringify({season:2,episode:1}));
  assert.equal(policy.next(seasons,2,5),null);
});
