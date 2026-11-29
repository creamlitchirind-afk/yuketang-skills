// 在考试列表页执行；只读标题、状态与提示，不调用 viewExamAnswer，不进入考试。
// 若 iframe 跨域，先把 iframe src 当顶层 URL 打开。
(() => {
  const text = (document.body.innerText || '').replace(/\r/g, '');
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const rows = [...document.querySelectorAll('li')].filter(li =>
    li.querySelector('.right-content .overHidden2') && li.querySelector('.right-content .status')
  ).map(li => ({
    title: clean(li.querySelector('.right-content .overHidden2')?.innerText),
    status: clean(li.querySelector('.right-content .status')?.innerText),
    time: clean(li.querySelector('.time')?.innerText),
    tip: clean(li.querySelector('.span_tip')?.getAttribute('title') || li.querySelector('.span_tip')?.innerText)
  })).filter(x => x.title);
  return {
    empty: /暂无考试/.test(text) && rows.length === 0,
    total: rows.length,
    rows,
    text: text.slice(0, 6000)
  };
})()
