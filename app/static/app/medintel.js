(() => {
  const find = (s, root = document) => root.querySelector(s);
  const all = (s, root = document) => [...root.querySelectorAll(s)];
  const menu = find('.toggle'), nav = find('#navigation'), account = find('.account');
  function toggle(open) {
    nav.classList.toggle('open',open);
    menu.setAttribute('aria-expanded',String(open));
  }
  menu.addEventListener('click', () => toggle(!nav.classList.contains('open')));
  document.addEventListener('click', e => {
    if (!menu.contains(e.target)) toggle(false);
    if (account && !account.contains(e.target)) account.open = false;
  });
  document.addEventListener('keydown', e => {
    if(e.key === 'Escape') {
      if (nav.classList.contains('open')) { toggle(false); menu.focus(); }
      if (account && account.open) { account.open=false; find('summary', account).focus(); }
    }
  });
  function markNav() {
    all('a', nav).forEach(a => {
      const active = a.pathname === location.pathname && (!a.hash || a.hash === (location.hash || '#overview'));
      a.classList.toggle('current',active);
      if (active) a.setAttribute('aria-current','page'); else a.removeAttribute('aria-current');
    });
  }
  markNav();
  window.addEventListener('hashchange',markNav);
  const select = find('#metric-select');
  if (select) {
    all('[data-demo]').forEach(el => el.addEventListener('click', () => {
      all('button[data-demo]').forEach(b => b.setAttribute('aria-pressed',String(b.dataset.demo === el.dataset.demo)));
      all('[data-panel]').forEach(p => p.hidden = p.dataset.panel !== el.dataset.demo);
    }));
    const samples = [
      [[74,71,77,76,69,73,72],' bpm'],
      [[96,98,97,96,99,97,98],'%'],
      [[36.6,36.9,36.7,36.5,37.1,36.8,36.7],' °C']
    ];
    const days = ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
    const readings = () => {
      const [data, unit] = samples[select.selectedIndex];
      const min = Math.min(...data), max = Math.max(...data);
      find('#demo-label').textContent=select.value;
      find('#demo-value').textContent=data[6]+unit;
      const points = data.map((n,i) => [i*66+12,106-84*(n-min)/(max-min)]);
      const path = 'M'+points.map(p=>p.join(',')).join(' L');
      find('#area').setAttribute('d',path+'V130H12Z');
      find('#trace').setAttribute('d',path);
      find('#dots').innerHTML = points.map(([x,y],i)=>'<circle cx="'+x+'" cy="'+y+'" r="4" stroke="#14182b" fill="#cbd3ff"><title>'+days[i]+' '+data[i]+unit+'</title></circle>').join('');
      find('.days').innerHTML = days.map((d,i)=>'<span>'+d+'<br>'+data[i]+'</span>').join('');
      find('#week-summary').textContent='Sample week · Range '+min+'–'+max+unit;
    };
    select.addEventListener('change',readings);
    readings();
  }
  all('input[type=password]').forEach(input => {
    const holder = document.createElement('div');
    holder.className='password';
    input.replaceWith(holder);
    const btn=document.createElement('button');
    btn.type='button';
    btn.textContent='Show';
    btn.setAttribute('aria-label','Show '+(input.labels?.[0]?.textContent || 'password'));
    holder.append(input,btn);
    btn.onclick=()=>{
      const reveal=input.type==='password';
      input.type=reveal?'text':'password';
      btn.textContent=reveal?'Hide':'Show';
      btn.setAttribute('aria-label',btn.textContent+' password');
    };
  });
  const search = find('[data-search]');
  if (search) {
    const items = all('[data-name]');
    function filter() {
      const q = search.value.toLowerCase().trim().replaceAll('_',' ');
      items.forEach(item=>item.hidden=!item.dataset.name.toLowerCase().replaceAll('_',' ').includes(q));
      find('#empty-filter').hidden=items.some(el=>!el.hidden);
    }
    search.addEventListener('input', filter);
    filter();
  }
  const count = find('#symptom-count');
  if(count){
    const update=()=>count.textContent=all('input[name=symptoms]:checked').length+' selected';
    document.addEventListener('change',update);update();
  }
})();
