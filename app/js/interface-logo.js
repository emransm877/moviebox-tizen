(function(global){
  'use strict';
  var choices=[['default','Original logo'],['projection-vault','Projection vault'],['shutter-pulse','Shutter pulse'],['screen-portal','Screen portal'],['splice-engine','Splice engine']];
  var files={'projection-vault':'01','shutter-pulse':'02','screen-portal':'03','splice-engine':'04'},state=null,save=null;
  function key(value){return value==='default'?'default':Object.prototype.hasOwnProperty.call(files,value)?value:'projection-vault';}
  function source(value,theme){var number=files[key(value)];return number?'assets/interface-logos/'+number+'-'+theme+'.svg':'assets/moviebox-logo-'+theme+'.svg';}
  function apply(){
    if(!state)return;
    var selected=key(state.settings.interfaceLogo),theme=document.documentElement.dataset.theme||'obsidian',path=source(selected,theme);
    var logo=document.querySelector('.brand img');if(logo)logo.src=path;
    document.documentElement.style.setProperty('--interface-logo-image','url("'+new URL(path,document.baseURI).href+'")');
    var picker=document.getElementById('interface-logo');if(picker)picker.value=selected;
  }
  function init(value,persist){
    state=value;save=persist;var picker=document.getElementById('interface-logo');
    if(picker){picker.textContent='';choices.forEach(function(pair){var option=document.createElement('option');option.value=pair[0];option.textContent=pair[1];picker.appendChild(option);});picker.onchange=function(){state.settings.interfaceLogo=key(this.value);apply();save();};}
    apply();
  }
  document.addEventListener('moviebox-theme-change',apply);
  global.MovieBoxInterfaceLogo={choices:choices,key:key,source:source,apply:apply,init:init};
})(window);
