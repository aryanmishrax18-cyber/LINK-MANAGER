let links = window.INITIAL_LINKS || [];
let chartInstance = null;

const SOCIAL_PLATFORMS = new Set([
  'instagram', 'youtube', 'facebook', 'linkedin',
  'github', 'x-twitter', 'whatsapp', 'telegram'
]);

function showToast(msg) {
  const t = document.getElementById('toast');
  if (!t) return;
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 2200);
}

function openPanel(name, btn) {
  document.querySelectorAll('.dash-tab').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  const target = document.getElementById('panel-' + name);
  if (target) target.classList.add('active');
}

function setDevice(mode) {
  const frame = document.getElementById('preview-frame');
  if (frame) frame.className = 'device-frame ' + mode;
}

function applyThemePreset() {
  const mode = document.getElementById('p-mode').value;
  document.getElementById('p-bg').value = (mode === 'light') ? '#f8fafc' : '#07070c';
  renderPreview();
}

function iconClass(platform) {
  return platform === 'globe' ? 'fa-solid fa-globe' : `fa-brands fa-${platform}`;
}

function renderLinksEditor() {
  const list = document.getElementById('links-list');
  if (!list) return;

  if (!links.length) {
    list.innerHTML = `<p style="color:var(--text-muted); font-size:0.9rem;">No links yet. Add your first link above.</p>`;
    renderPreview();
    return;
  }

  list.innerHTML = links.map(l => `
    <div class="link-item" data-id="${l.id}">
      <div style="display:flex; align-items:center; gap:12px; min-width:0;">
        <i class="fa-solid fa-grip-vertical drag-handle"></i>
        <i class="${iconClass(l.platform)}" style="font-size:1.15rem; color:#a5b4fc; flex-shrink:0;"></i>
        <div style="min-width:0;">
          <strong style="display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${l.title}</strong>
          <div style="font-size:0.78rem; color:var(--text-muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
            ${l.url} • ${l.clicks || 0} clicks
          </div>
        </div>
      </div>
      <div style="display:flex; align-items:center; gap:10px; flex-shrink:0;">
        <input type="checkbox" ${l.is_active ? 'checked' : ''} title="Toggle link visibility" onchange="toggleLink(${l.id}, this.checked)">
        <button type="button" class="btn btn-outline" style="padding:6px 10px;" title="Delete link" onclick="deleteLink(${l.id})">
          <i class="fa-solid fa-trash"></i>
        </button>
      </div>
    </div>
  `).join('');

  renderPreview();
}

function renderPreview() {
  const frame = document.getElementById('preview-frame');
  const nameEl = document.getElementById('p-name');
  if (!frame || !nameEl) return;

  const name = nameEl.value || 'Creator';
  const bio = document.getElementById('p-bio').value || '';
  const avatar = document.getElementById('p-avatar').value || 'https://api.dicebear.com/9.x/avataaars/svg?seed=Creator';
  const mode = document.getElementById('p-mode').value;
  const bg = document.getElementById('p-bg').value;
  const btnStyle = document.getElementById('p-btn').value;
  const font = document.getElementById('p-font').value;

  frame.style.backgroundColor = bg;
  frame.style.color = (mode === 'light') ? '#0f172a' : '#f8fafc';
  frame.style.fontFamily = `'${font}', sans-serif`;

  const activeLinks = links.filter(l => l.is_active);
  const socialLinks = activeLinks.filter(l => SOCIAL_PLATFORMS.has(l.platform));
  const standardLinks = activeLinks.filter(l => !SOCIAL_PLATFORMS.has(l.platform));
  const spotlightLink = standardLinks[0] || activeLinks[0] || null;
  const remainingLinks = standardLinks.filter(l => !spotlightLink || l.id !== spotlightLink.id);

  const socialHtml = socialLinks.length
    ? `<div class="social-icon-bar">
        ${socialLinks.map(l => `
          <a href="/r/${l.id}"
             target="_blank"
             rel="noopener noreferrer"
             class="social-icon-btn"
             title="${l.title}">
            <i class="${iconClass(l.platform)}"></i>
          </a>
        `).join('')}
       </div>`
    : '';

  const spotlightHtml = spotlightLink
    ? `<a href="/r/${spotlightLink.id}"
          target="_blank"
          rel="noopener noreferrer"
          class="spotlight-card">
        <div class="spotlight-left">
          <i class="${iconClass(spotlightLink.platform)}" style="font-size:1.25rem; flex-shrink:0;"></i>
          <div>
            <span class="spotlight-tag">Featured</span>
            <span class="spotlight-title">${spotlightLink.title}</span>
          </div>
        </div>
        <i class="fa-solid fa-arrow-up-right-from-square" style="font-size:0.9rem; opacity:0.9;"></i>
       </a>`
    : '';

  const listHtml = remainingLinks.map(l => `
    <a href="/r/${l.id}"
       target="_blank"
       rel="noopener noreferrer"
       class="profile-btn btn-style-${btnStyle}">
      <i class="${iconClass(l.platform)}"></i>
      <span>${l.title}</span>
    </a>
  `).join('');

  frame.innerHTML = `
    <img src="${avatar}" alt="Avatar" style="width:76px; height:76px; border-radius:50%; object-fit:cover; margin-bottom:12px;">
    <h3 style="margin-bottom:6px; font-size:1.2rem;">${name}</h3>
    <p style="font-size:0.84rem; opacity:0.78; margin-bottom:16px;">${bio}</p>
    ${socialHtml}
    ${spotlightHtml}
    ${listHtml}
  `;
}

async function addLink() {
  const titleInput = document.getElementById('new-title');
  const urlInput = document.getElementById('new-url');
  const title = titleInput.value.trim();
  const url = urlInput.value.trim();

  if (!title || !url) {
    showToast('Enter both a title and a URL');
    return;
  }

  const res = await fetch('/api/links', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, url })
  });

  if (res.ok) {
    const created = await res.json();
    links.push(created);
    titleInput.value = '';
    urlInput.value = '';
    renderLinksEditor();
    showToast('Link added');
  } else {
    showToast('Could not add link');
  }
}

async function toggleLink(id, isActive) {
  await fetch(`/api/links/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ is_active: isActive })
  });
  const item = links.find(l => l.id === id);
  if (item) item.is_active = isActive ? 1 : 0;
  renderPreview();
  showToast(isActive ? 'Link visible on profile' : 'Link hidden');
}

async function deleteLink(id) {
  await fetch(`/api/links/${id}`, { method: 'DELETE' });
  links = links.filter(l => l.id !== id);
  renderLinksEditor();
  showToast('Link removed');
}

async function saveProfile() {
  const payload = {
    display_name: document.getElementById('p-name').value,
    bio: document.getElementById('p-bio').value,
    avatar_url: document.getElementById('p-avatar').value,
    theme_mode: document.getElementById('p-mode').value,
    bg_color: document.getElementById('p-bg').value,
    btn_style: document.getElementById('p-btn').value,
    font_family: document.getElementById('p-font').value
  };
  await fetch('/api/profile', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  showToast('Appearance saved');
}

async function loadAnalytics() {
  const res = await fetch('/api/analytics');
  const data = await res.json();
  document.getElementById('stat-views').textContent = data.total_views;
  document.getElementById('stat-clicks').textContent = data.total_clicks;
  document.getElementById('stat-ctr').textContent = data.ctr + '%';

  const canvas = document.getElementById('analyticsChart');
  if (!canvas || typeof Chart === 'undefined') return;
  const ctx = canvas.getContext('2d');
  if (chartInstance) chartInstance.destroy();

  chartInstance = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: data.daily.map(d => d.day),
      datasets: [
        { label: 'Views', data: data.daily.map(d => d.views), backgroundColor: '#635bff' },
        { label: 'Clicks', data: data.daily.map(d => d.clicks), backgroundColor: '#38bdf8' }
      ]
    },
    options: {
      responsive: true,
      scales: {
        y: { beginAtZero: true, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.06)' } },
        x: { ticks: { color: '#94a3b8' }, grid: { display: false } }
      },
      plugins: { legend: { labels: { color: '#f8fafc' } } }
    }
  });
}

function copyProfileUrl(username) {
  navigator.clipboard.writeText(`${window.location.origin}/${username}`);
  showToast('Profile link copied');
}

renderLinksEditor();

const listEl = document.getElementById('links-list');
if (listEl && typeof Sortable !== 'undefined') {
  new Sortable(listEl, {
    handle: '.drag-handle',
    animation: 150,
    onEnd: async () => {
      const order = [...document.querySelectorAll('#links-list .link-item')].map(el => Number(el.dataset.id));
      links.sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
      renderPreview();
      await fetch('/api/links/reorder', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ order })
      });
      showToast('Link order saved');
    }
  });
}

document.addEventListener('mousemove', e => {
  document.querySelectorAll('.bento-card').forEach(card => {
    const rect = card.getBoundingClientRect();
    card.style.setProperty('--mx', `${e.clientX - rect.left}px`);
    card.style.setProperty('--my', `${e.clientY - rect.top}px`);
  });
});