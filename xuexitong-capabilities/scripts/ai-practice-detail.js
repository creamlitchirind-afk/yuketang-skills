// 在 AI实践作答/报告页执行。只读任务元数据；不提交、不上传、不返回答案或代码正文。
(() => {
  const body = (document.body?.innerText || '').replace(/\r/g, '');
  const visible = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const textOf = selector => {
    const e = document.querySelector(selector);
    return e && visible(e) ? (e.innerText || '').trim() : '';
  };
  const first = selectors => {
    for (const selector of selectors) {
      const value = textOf(selector);
      if (value) return value;
    }
    return '';
  };
  const match = re => (body.match(re) || [])[1] || '';
  const clean = s => (s || '').replace(/[\s\u200b\u200c\u200d\ufeff]+/g, '');

  const requirementNodes = [...document.querySelectorAll('.taskContent p,.main-cenTop-info-word p')];
  const requirements = (requirementNodes.length ? requirementNodes : [...document.querySelectorAll('p')])
    .filter(e => visible(e) && !e.closest('.selectBoxLang'))
    .map(e => (e.innerText || '').trim())
    .filter((s, i, a) => s && s.length <= 2000 && a.indexOf(s) === i && (requirementNodes.length > 0 || /^请/.test(s)));

  const program = document.querySelector('textarea.program_textarea');
  const editorText = program ? program.value :
    [...document.querySelectorAll('.CodeMirror-line')].map(e => e.innerText || '').join('\n');
  const counter = match(/(\d+)\s*\/\s*(\d+)\s*$/m);

  return {
    ok: /AI实践/.test(document.title) || !!document.querySelector('.student_left_tit,.main-cenTop-info-tit'),
    page_title: document.title,
    task_title: first(['.main-cenTop-info-tit', '.student_left_tit']),
    task_status: match(/(任务已结束|任务进行中|未开始)/),
    total_score: match(/总分\s*\n?\s*(\d+(?:\.\d+)?)\s*\n?\s*分/),
    standard: match(/(达标标准\s*:[^\n]+)/),
    practice_time: match(/(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\s*至\s*\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})/),
    attempts: match(/可作答次数[：:]\s*(\d+)\s*次/),
    requirements,
    has_upload_area: [...document.querySelectorAll('h1,h2,h3,h4')].some(e => visible(e) && /上传/.test(e.innerText || '')),
    editor: {
      present: !!document.querySelector('.CodeMirror,textarea.program_textarea'),
      visible_code_present: clean(editorText).length > 0,
      visible_code_characters: clean(editorText).length,
      input_limit: counter ? Number((body.match(/(\d+)\s*\/\s*(\d+)\s*$/m) || [])[2]) : null
    },
    answer_content_returned: false
  };
})()
