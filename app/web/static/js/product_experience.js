(() => {
  const palette=document.querySelector('.command-palette'); const input=document.querySelector('[data-command-input]'); const results=document.querySelector('[data-command-results]');
  if (palette) {
    let timer; let active=0;
    const close=()=>{palette.hidden=true;document.querySelector('.command-backdrop').hidden=true;document.body.classList.remove('help-open')};
    const open=()=>{palette.hidden=false;document.querySelector('.command-backdrop').hidden=false;document.body.classList.add('help-open');input.focus();input.dispatchEvent(new Event('input'))};
    document.querySelector('[data-command-open]').addEventListener('click',open); document.querySelectorAll('[data-command-close]').forEach(x=>x.addEventListener('click',close));
    document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();open()}else if(e.key==='Escape'&&!palette.hidden)close();else if(!palette.hidden&&['ArrowDown','ArrowUp'].includes(e.key)){e.preventDefault();const rows=[...results.querySelectorAll('a')];if(rows.length){active=(active+(e.key==='ArrowDown'?1:-1)+rows.length)%rows.length;rows[active].focus()}}else if(!palette.hidden&&e.key==='Enter'&&document.activeElement===input){results.querySelector('a')?.click()}});
    input.addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(async()=>{results.innerHTML='<div class="skeleton"></div>';const r=await fetch(`/api/search?q=${encodeURIComponent(input.value)}`);const data=await r.json();results.replaceChildren();active=0;if(!data.results.length){results.innerHTML='<div class="empty"><h2>Nenhum resultado</h2><p>Revise o termo ou use a busca avançada.</p></div>';return}data.results.forEach((item,index)=>{const a=document.createElement('a');a.href=item.url;a.className='command-result';a.dataset.index=index;a.innerHTML=`<span class="badge">${item.kind}</span><strong>${item.title}</strong><small>${item.subtitle}</small>`;a.addEventListener('click',()=>remember(item));results.append(a)});},180)});
    function remember(item){const recent=JSON.parse(localStorage.getItem('govflow-recent')||'[]').filter(x=>x.url!==item.url);localStorage.setItem('govflow-recent',JSON.stringify([item,...recent].slice(0,8)))}
    document.querySelector('[data-favorite-page]').addEventListener('click',()=>{const item={title:document.querySelector('h1')?.textContent||document.title,url:location.pathname+location.search};const rows=JSON.parse(localStorage.getItem('govflow-favorites')||'[]').filter(x=>x.url!==item.url);localStorage.setItem('govflow-favorites',JSON.stringify([item,...rows].slice(0,12)));document.querySelector('[data-favorite-page]').textContent='Página favoritada'});
  }
  const filter=document.querySelector('.demand-filters'); if(filter){const status=document.querySelector('[data-filter-status]');document.querySelector('[data-save-filter]').addEventListener('click',()=>{localStorage.setItem('govflow-demand-filter',new URLSearchParams(new FormData(filter)).toString());status.textContent='Filtro salvo neste navegador.'});document.querySelector('[data-load-filter]').addEventListener('click',()=>{const saved=localStorage.getItem('govflow-demand-filter');if(saved)location.href=`/demands?${saved}`;else status.textContent='Nenhum filtro salvo.'})}
  const tour=document.querySelector('[data-onboarding]'); if (!tour) return;
  const steps=[['Dashboard','Leia indicadores e pontos de atenção.'],['Nova Demanda','Registre necessidades com orientação progressiva.'],['Central de Demandas','Localize e acompanhe o ciclo oficial.'],['Projeto 360º','Aprofunde operação, governança e Engenharia.'],['Governança','Atue sobre gates, checklists e inconsistências.'],['Engenharia','Consulte requisitos e rastreabilidade.']]; let step=0;
  const render=()=>{tour.querySelector('[data-tour-title]').textContent=steps[step][0];tour.querySelector('[data-tour-copy]').textContent=steps[step][1];tour.querySelector('[data-tour-progress]').textContent=`${step+1} de ${steps.length}`};
  let tourReturnFocus = null;
  const finish = (value) => {
    tour.hidden = true;
    localStorage.setItem("govflow-tour", value);
    const target = tourReturnFocus || document.querySelector(".skip-link");
    target?.focus();
  };
  document.querySelector('[data-tour-next]').addEventListener('click',()=>{if(step===steps.length-1)finish('complete');else{step++;render()}});document.querySelector('[data-tour-skip]').addEventListener('click',()=>finish('skipped'));document.querySelector('[data-tour-later]').addEventListener('click',()=>finish('later'));document.querySelector('[data-tour-restart]').addEventListener('click',(event)=>{tourReturnFocus=event.currentTarget;step=0;render();tour.hidden=false;tour.querySelector('[data-tour-next]').focus()});
  if(!localStorage.getItem('govflow-tour')){render();tour.hidden=false;tour.querySelector('[data-tour-next]').focus()}
})();
