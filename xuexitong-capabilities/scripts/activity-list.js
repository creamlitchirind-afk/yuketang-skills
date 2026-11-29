// 在课程“任务”页执行；也可在 stuActiveList iframe 的顶层页面执行。
// 只读活动元数据，不点击、不进入作答、不读取 content 中的教师链接。
(() => {
  const frame = document.querySelector('#frame_content-hd') ||
    [...document.querySelectorAll('iframe')].find(f => (f.src || '').includes('/page/active/stuActiveList'));
  const doc = frame ? frame.contentDocument : document;
  if (!doc) {
    return { ok: false, error: '任务 iframe 跨域或未加载；请把 iframe.src 当顶层 URL 打开后重跑。' };
  }

  const root = doc.querySelector('.bottomList') || doc;
  const rows = [];
  let group = '';

  const readRow = li => {
    const tag = li.querySelector('.tag[aria-label]') || li.querySelector('[data-stuurl]');
    const url = tag?.getAttribute('data-stuurl') || '';
    const title = (li.querySelector('.right-content p')?.innerText ||
      li.querySelector('p')?.innerText || '').trim();
    if (!title) return;
    let publishUuid = '';
    try { publishUuid = new URL(url).searchParams.get('publishUuid') || ''; } catch (e) {}
    const explicitType = (tag?.getAttribute('aria-label') || '').trim();
    rows.push({
      active_id: li.getAttribute('activeid') || '',
      title,
      type: explicitType || (li.querySelector('.drawLots') ? '抽签' : ''),
      group: group || (li.getAttribute('activestatus') === '2' ? '已结束' : ''),
      active_status: li.getAttribute('activestatus') || '',
      active_type: li.getAttribute('activetype') || '',
      user_status: li.getAttribute('userstatus') || '',
      end_time: (li.querySelector('.time')?.innerText || '').replace(/\s+/g, ' ').trim(),
      end_time_label: li.querySelector('.time')?.getAttribute('aria-label') || '',
      publish_uuid: publishUuid,
      stu_url: url
    });
  };

  // .status 与其后的 ul 交替出现；按文档顺序继承“进行中/已结束”分组。
  [...root.children].forEach(child => {
    if (child.classList?.contains('status')) {
      group = (child.firstChild?.textContent || child.innerText || '').trim();
      return;
    }
    child.querySelectorAll?.('li[activeid]').forEach(readRow);
  });
  if (!rows.length) root.querySelectorAll('li[activeid]').forEach(readRow);

  const countBy = key => rows.reduce((out, row) => {
    const name = row[key] || '未标注';
    out[name] = (out[name] || 0) + 1;
    return out;
  }, {});
  const declared = [...root.querySelectorAll(':scope > .status')].map(e => ({
    group: (e.firstChild?.textContent || e.innerText || '').trim(),
    count: Number(e.querySelector('[aria-label]')?.getAttribute('aria-label')?.match(/[0-9]+/)?.[0] || 0)
  }));
  const declaredTotal = declared.reduce((n, x) => n + x.count, 0);
  const groupCounts = countBy('group');
  const matchesDeclared = declared.length > 0 &&
    declaredTotal === rows.length &&
    declared.every(x => Number(groupCounts[x.group] || 0) === x.count);

  return {
    ok: true,
    source: frame ? 'course-iframe' : 'top-level',
    total: rows.length,
    declared,
    matches_declared: declared.length ? matchesDeclared : null,
    counts_by_group: groupCounts,
    counts_by_type: countBy('type'),
    items: rows
  };
})()
