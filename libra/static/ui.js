const $ = s => document.querySelector(s);
const toggle = $('#toggle');
const drawer=$('#menu');
const searchToggle=$('#search-toggle');
const collapse=$('#collapse-menu');
const mobileNav=matchMedia('(max-width:990px)');
if(collapse){
  function sidebar(collapsed){
    document.body.classList.toggle('sidebar-collapsed',collapsed);
    const label=collapsed?'Expand sidebar':'Collapse sidebar';
    collapse.setAttribute('aria-expanded',String(!collapsed));
    collapse.setAttribute('aria-label',label);
    collapse.title=label;
  }
  try{sidebar(localStorage.getItem('cgc-sidebar')==='collapsed');}catch{}
  collapse.addEventListener('click',()=>{
    const collapsed=!document.body.classList.contains('sidebar-collapsed');
    sidebar(collapsed);
    try{localStorage.setItem('cgc-sidebar',collapsed?'collapsed':'expanded');}catch{}
  });
}
function search(open) {
  searchToggle?.setAttribute('aria-expanded',String(open));
  $('.search')?.classList.toggle('expanded',open);
  if(open) $('.search input')?.focus();
}
function menu(open) {
  if(!drawer)return;
  const wasOpen=document.body.classList.contains('open');
  document.body.classList.toggle('open',open);
  $('.shell').inert=open;
  $('.skip').inert=open;
  drawer.inert=mobileNav.matches&&!open;
  toggle?.setAttribute('aria-expanded',String(open));
  if(open){
    search(false);
    drawer.setAttribute('role','dialog');
    drawer.setAttribute('aria-modal','true');
    $('#close-menu').focus();
  } else {
    drawer.removeAttribute('role');
    drawer.removeAttribute('aria-modal');
    if(wasOpen)toggle.focus();
  }
}
$('#close-menu')?.addEventListener('click',()=>menu(false));
searchToggle?.addEventListener('click',()=>search(searchToggle.getAttribute('aria-expanded')!=='true'));
mobileNav.addEventListener('change',()=>menu(false));
menu(false);
window.addEventListener('pageshow',()=>menu(false));
toggle?.addEventListener('click',()=>menu(!document.body.classList.contains('open')));
$('.shade')?.addEventListener('click',()=>menu(false));
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){
    menu(false);
    if($('.search.expanded')){
      search(false);
      if(mobileNav.matches)searchToggle.focus();
    }
    const account=$('.account[open]');
    if(account){
      account.open=false;
      account.querySelector('summary').focus();
    }
  }
  if(document.body.classList.contains('open')){
    if(e.key==='Tab'){
      const controls=[...drawer.querySelectorAll('a,button')];
      const first=controls[0],last=controls.at(-1);
      if(e.shiftKey && e.target===first){e.preventDefault();last.focus();}
      if(!e.shiftKey && e.target===last){e.preventDefault();first.focus();}
    }
    return;
  }
  const commandSearch=(e.ctrlKey||e.metaKey) && e.key.toLowerCase()==='k';
  if($('.search') && (commandSearch ||
      (e.key==='/' && !e.target.closest('input,textarea,select,[contenteditable]')))){
    e.preventDefault();
    search(true);
  }
});
document.addEventListener('click',e=>{
  e.target.closest('[data-dismiss-toast]')?.closest('.toast').remove();
  if(!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&!e.altKey){
    e.target.closest('.dashboard-page .intro .btn')?.setAttribute('aria-busy','true');
  }
  if(!e.target.closest('.account')) $('.account')?.removeAttribute('open');
  if(!e.target.closest('.search,#search-toggle')) search(false);
});
document.querySelectorAll('.cover img').forEach(img=>{
  const ready=()=>{
    if(img.naturalWidth<2 || img.naturalHeight<2) img.remove();
    else img.classList.add('loaded');
  };
  img.addEventListener('error',()=>img.remove(),{once:true});
  img.addEventListener('load',ready,{once:true});
  if(img.complete)ready();
});
let dirty=false;
document.addEventListener('input',e=>{
  if(e.target.closest('form[method=post].grid')) dirty=true;
  if(e.target.name==='confirm'||e.target.name==='password'){
    const check=e.target.form.elements.confirm;
    if(check)check.setCustomValidity(check.value!==e.target.form.elements.password.value?'Passwords must match.':'');
  }
});
document.querySelectorAll('input[type="file"]').forEach(input=>input.onchange=()=>{
  input.setCustomValidity(input.files[0]?.size>500000?'Choose an image up to 500 KB.':'');
  input.reportValidity();
});
window.addEventListener('beforeunload',e=>{
  if(dirty){ e.preventDefault(); e.returnValue=''; }
});
document.addEventListener('submit',e=>{
  const form=e.target;
  if(form.getAttribute('aria-busy')==='true'){e.preventDefault();return;}
  if(form.dataset.confirm && !confirm(form.dataset.confirm)){e.preventDefault();return;}
  if(form.matches('.grid')) dirty=false;
  if(form.method==='post'){
    form.setAttribute('aria-busy','true');
    // Wait until the browser has collected the submitter's name and value.
    setTimeout(()=>{
      for(const button of form.querySelectorAll('button:not(:disabled)')){
        if(button.type!=='submit')continue;
        button.disabled=true;
        button.dataset.pending='';
      }
      if(e.submitter)e.submitter.dataset.submitting='';
    },0);
  }
});
window.addEventListener('pageshow',()=>{
  document.querySelectorAll('[data-pending]').forEach(button=>{
    button.disabled=false;
    delete button.dataset.pending;
    delete button.dataset.submitting;
  });
  document.querySelectorAll('form[aria-busy], .dashboard-page .intro [aria-busy]')
    .forEach(el=>el.removeAttribute('aria-busy'));
});
document.querySelectorAll('[data-change]').forEach(el=>el.onchange=()=>el.form.requestSubmit());
document.querySelectorAll('table').forEach(table=>{
  const headers=[...table.querySelectorAll('th')];
  table.querySelectorAll('tbody tr').forEach(row=>[...row.cells].forEach((cell,i)=>{
    if(cell.colSpan===1) cell.dataset.label=headers[i].textContent;
  }));
});
const canvas=$('#trend');
if(canvas && typeof Chart!=='undefined'){
  const {issued,returned,labels,titles}=JSON.parse(canvas.dataset.series);
  const burgundy='#a83232', green='#327b69';
  Chart.defaults.font.family='Inter, Libra, sans-serif';
  Chart.defaults.color='#666861';
  new Chart(canvas,{type:'line',data:{labels,datasets:[
    {label:'Issued',data:issued,borderColor:burgundy,fill:true,backgroundColor:'rgba(168,50,50,.06)'},
    {label:'Returned',data:returned,borderColor:green,borderDash:[5,4]}
  ]},options:{responsive:true,maintainAspectRatio:false,animation:false,
    interaction:{mode:'index',intersect:false},
    elements:{line:{cubicInterpolationMode:'monotone',borderWidth:2},point:{radius:labels.length>12?0:3,backgroundColor:'#fff',borderWidth:2,hoverRadius:5}},
    plugins:{legend:{display:false},tooltip:{padding:12,backgroundColor:'#252821',cornerRadius:8,
      callbacks:{title:points=>titles[points[0].dataIndex]}}},
    scales:{x:{grid:{display:false},border:{display:false},ticks:{maxRotation:0,maxTicksLimit:7,padding:9}},
      y:{beginAtZero:true,suggestedMax:5,grid:{color:'#edeae4',drawTicks:false},border:{display:false,dash:[4,4]},ticks:{precision:0,maxTicksLimit:6,padding:9}}}
  }});
  canvas.parentElement.classList.add('chart-ready');
  $('.trend-periods').addEventListener('click',e=>{
    if(!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&!e.altKey&&e.target.closest('a')){
      canvas.parentElement.setAttribute('aria-busy','true');
    }
  });
  window.addEventListener('pageshow',()=>canvas.parentElement.removeAttribute('aria-busy'));
}
