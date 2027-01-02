(() => {
  'use strict';

  const dateSelect = document.getElementById('date-select');
  const insightBanner = document.getElementById('insight-banner');
  const insightText = document.getElementById('insight-text');
  const newsList = document.getElementById('news-list');
  const filterBar = document.getElementById('filter-bar');

  let currentData = null;
  let activeTopic = 'ALL';

  const FALLBACK_COVERS = {
    '社群網路 × 教育': './assets/cover_social.png',
    '出版社 × 教科書': './assets/cover_publisher.png',
    '補習班 × 升學課綱': './assets/cover_cram.png',
    '電子業 × 產學育才': './assets/cover_tech.png'
  };

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function renderFilterBar() {
    const topics = [];
    if (currentData && Array.isArray(currentData.articles)) {
      currentData.articles.forEach((art) => {
        if (art.topic && !topics.includes(art.topic)) {
          topics.push(art.topic);
        }
      });
    }
    if (activeTopic !== 'ALL' && !topics.includes(activeTopic)) {
      activeTopic = 'ALL';
    }

    const pills = [
      `<button type="button" class="filter-pill ${activeTopic === 'ALL' ? 'active' : ''}" data-topic="ALL">全部領域</button>`,
      ...topics.map(
        (t) =>
          `<button type="button" class="filter-pill ${activeTopic === t ? 'active' : ''}" data-topic="${escapeHtml(t)}">${escapeHtml(t)}</button>`
      )
    ];
    filterBar.innerHTML = pills.join('');
  }

  function renderArticles() {
    if (!currentData || !Array.isArray(currentData.articles)) {
      newsList.innerHTML = '<div class="empty-box">尚無早報資料，請先於 GitHub Actions 執行一次早報排程。</div>';
      return;
    }

    renderFilterBar();

    if (currentData.today_insight) {
      insightText.textContent = currentData.today_insight;
      insightBanner.classList.remove('hidden');
    } else {
      insightBanner.classList.add('hidden');
    }

    const filtered = currentData.articles.filter((art) =>
      activeTopic === 'ALL' ? true : art.topic === activeTopic
    );

    if (filtered.length === 0) {
      newsList.innerHTML = '<div class="empty-box">此分類今日尚無新聞，請切換其他分類查看。</div>';
      return;
    }

    newsList.innerHTML = filtered
      .map((art) => {
        const fallbackImg = art.cover ? `./assets/${art.cover}` : (FALLBACK_COVERS[art.topic] || './assets/cover_tech.png');
        const imgSrc = art.image_url || fallbackImg;
        return `
          <article class="news-card">
            <div class="news-media">
              <img
                src="${escapeHtml(imgSrc)}"
                alt="${escapeHtml(art.title)}"
                class="news-img"
                loading="lazy"
                onerror="this.onerror=null;this.src='${fallbackImg}';"
              />
            </div>
            <div class="news-body">
              <div>
                <div class="news-meta">
                  <span class="topic-badge">${escapeHtml(art.topic)}</span>
                  <span class="news-date">${escapeHtml(art.pub_date || '')}</span>
                </div>
                <h2 class="news-title">${escapeHtml(art.title)}</h2>
                <p class="news-summary">${escapeHtml(art.summary)}</p>
                ${
                  art.edu_impact
                    ? `<div class="edu-impact"><strong>教育環境連結：</strong>${escapeHtml(art.edu_impact)}</div>`
                    : ''
                }
              </div>
              <div class="news-actions">
                <a href="${escapeHtml(art.link)}" target="_blank" rel="noopener noreferrer" class="read-more-btn">
                  閱讀原文 ↗
                </a>
              </div>
            </div>
          </article>
        `;
      })
      .join('');
  }

  async function loadDateData(dateKey) {
    newsList.innerHTML = '<div class="loading-box">正在載入早報內容...</div>';
    try {
      const resp = await fetch(`./data/${dateKey}.json?t=${Date.now()}`);
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      currentData = await resp.json();
      renderArticles();
    } catch {
      newsList.innerHTML = '<div class="empty-box">找不到該日期的早報資料，請確認是否已完成第一次排程執行。</div>';
    }
  }

  async function init() {
    filterBar.addEventListener('click', (e) => {
      const btn = e.target.closest('.filter-pill');
      if (!btn) return;
      activeTopic = btn.dataset.topic;
      renderArticles();
    });

    dateSelect.addEventListener('change', (e) => {
      loadDateData(e.target.value);
    });

    try {
      const idxResp = await fetch(`./data/index.json?t=${Date.now()}`);
      if (!idxResp.ok) throw new Error('No index');
      const dates = await idxResp.json();
      if (!Array.isArray(dates) || dates.length === 0) {
        throw new Error('Empty index');
      }

      dateSelect.innerHTML = dates
        .map((d, i) => `<option value="${escapeHtml(d)}">${escapeHtml(d)}${i === 0 ? '（最新）' : ''}</option>`)
        .join('');

      await loadDateData(dates[0]);
    } catch {
      dateSelect.innerHTML = '<option value="">尚無資料</option>';
      newsList.innerHTML = '<div class="empty-box">尚未產生早報資料。請到 GitHub Actions 手動執行一次排程即可自動建立！</div>';
    }
  }

  init();
})();
