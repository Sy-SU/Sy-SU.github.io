(() => {
  const {base, manifest} = window.BOARD_ARCHIVE;
  const requested = new URLSearchParams(location.search).get('version');
  const item = requested === 'frozen' && manifest.frozen ? manifest.frozen : (manifest.final || manifest.frozen);
  window.RUNTIME_CONFIG = {
    pageType: 'contest', component: 'board', baseUrl: base, cdnHost: base,
    dataHost: base + 'data/', dataSource: item.file + '#allInOne=true',
    defaultLang: 'zh-CN', refetchInterval: 60000,
  };
})();
