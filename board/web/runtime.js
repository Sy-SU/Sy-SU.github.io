(() => {
  const {base, manifest} = window.BOARD_ARCHIVE;
  const url = new URL(location.href);
  const oldStarGroup = { '2025hzaupc': 'observers', '2026hzaupc': 'guest' }[manifest.contest_id];
  if (oldStarGroup && url.searchParams.get('group') === oldStarGroup) {
    url.searchParams.set('group', 'unofficial');
    history.replaceState(history.state, '', url);
  }
  const requested = url.searchParams.get('version');
  const item = requested === 'frozen' && manifest.frozen ? manifest.frozen : (manifest.final || manifest.frozen);
  window.RUNTIME_CONFIG = {
    pageType: 'contest', component: 'board', baseUrl: base, cdnHost: base,
    dataHost: base + 'data/', dataSource: item.file + '#allInOne=true',
    defaultLang: 'zh-CN', refetchInterval: 60000,
  };
})();
