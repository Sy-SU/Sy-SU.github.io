(() => {
  const {base, manifest, workflow} = window.BOARD_ARCHIVE;
  const wantsFinal = new URLSearchParams(location.search).get('version') === 'final';
  const version = wantsFinal && manifest.final ? 'final' : 'frozen';
  const item = manifest[version];
  window.RUNTIME_CONFIG = {
    pageType: 'contest', component: 'board', baseUrl: base, cdnHost: base,
    dataHost: base + 'data/', dataSource: item.file + '#allInOne=true',
    defaultLang: 'zh-CN', refetchInterval: 60000,
  };
  document.addEventListener('DOMContentLoaded', () => {
    const bar = document.getElementById('archive-controls');
    const links = document.createElement('div');
    for (const [key, label] of [['frozen', '封榜版'], ['final', '解榜版']]) {
      const available = !!manifest[key];
      const link = document.createElement(available ? 'a' : 'span');
      link.textContent = label + (available ? '' : ' · 未发布');
      if (available) link.href = base + '?version=' + key;
      if (key === version) link.setAttribute('aria-current', 'page');
      if (!available) link.setAttribute('aria-disabled', 'true');
      links.append(link);
    }
    const info = document.createElement('span');
    info.textContent = '保存于 ' + new Date(item.captured_at).toLocaleString('zh-CN', {timeZone: 'Asia/Shanghai', hour12: false});
    const update = document.createElement('a');
    update.textContent = '更新榜单';
    update.href = workflow;
    update.target = '_blank';
    update.rel = 'noopener noreferrer';
    bar.append(links, info, update);
    if (wantsFinal && !manifest.final) {
      const message = document.createElement('span');
      message.textContent = '解榜版尚未发布，当前显示封榜版';
      message.setAttribute('role', 'status');
      bar.append(message);
    }
  });
})();
