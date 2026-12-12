(() => {
  const {base, default: slug} = window.BOARD_INDEX;
  const query = new URLSearchParams(location.search);
  const path = location.pathname.slice(base.length).replace(/\/$/, '');
  // Older links used the directory root as the single Wuhan scoreboard.
  if (!path && (query.has('type') || query.has('version') || query.has('group'))) {
    location.replace(base + slug + '/' + location.search + location.hash);
    return;
  }
  window.RUNTIME_CONFIG = {
    pageType: 'index', indexPath: '/' + path, dataSource: '',
    baseUrl: base, cdnHost: base, dataHost: base + 'data/', defaultLang: 'zh-CN',
  };
})();
