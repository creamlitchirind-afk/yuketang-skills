// 在课程“错题集”页执行；只读题目、选项、答案与解析，不点删除、不点答题。
// 若 iframe 跨域，先把 frame_content-ctj 的 src 当顶层 URL 打开。
(() => {
  const f = document.querySelector('#frame_content-ctj');
  const doc = f && f.contentDocument ? f.contentDocument : document;
  const text = (doc.body.innerText || '').replace(/\r/g, '');
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const textWithoutHidden = root => {
    if (!root) return '';
    const clone = root.cloneNode(true);
    clone.querySelectorAll('.element-invisible-hidden').forEach(e => e.remove());
    return clean(clone.textContent);
  };
  const rows = [...doc.querySelectorAll('.topic-list')].map(card => ({
    number: clean(card.querySelector('.topic-number')?.textContent),
    type: clean(card.querySelector('.topic-title .colorShallow')?.textContent).replace(/^\[|\]$/g, ''),
    question: clean(card.querySelector('.topic-txt')?.textContent),
    options: [...card.querySelectorAll('.topic-option-list')].map(option => ({
      text: clean(option.querySelector('.option-txt')?.textContent),
      is_correct: option.classList.contains('option-correct'),
      is_my_wrong_answer: option.classList.contains('option-wrong')
    })).filter(x => x.text),
    my_answer: textWithoutHidden(card.querySelector('.answer-my .option-txt')),
    correct_answer: textWithoutHidden(card.querySelector('.answer-default .option-txt')),
    analysis: clean(card.querySelector('.topic-analysis-txt')?.textContent)
  })).filter(x => x.question);
  const countsByType = rows.reduce((out, row) => {
    const key = row.type || '未标注';
    out[key] = (out[key] || 0) + 1;
    return out;
  }, {});
  return {
    empty: /暂无错题/.test(text) && rows.length === 0,
    total: rows.length,
    counts_by_type: countsByType,
    rows,
    text: text.slice(0, 6000)
  };
})()
