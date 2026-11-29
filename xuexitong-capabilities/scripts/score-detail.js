// 在“学生积分详情”页执行；只读课程积分、分类汇总与逐次积分记录。
// 不读取或返回姓名、学号、头像、教师姓名，不点击活动、不导出。
(() => {
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const categories = [...document.querySelectorAll('.sign-in-count li')].map(li => {
    const text = clean(li.innerText);
    const m = text.match(/(-?\d+(?:\.\d+)?)\s*分\s*(\d+)\s*\/\s*(\d+)\s*次/);
    return {
      name: clean(li.querySelector('p')?.innerText),
      points: m ? Number(m[1]) : null,
      completed: m ? Number(m[2]) : null,
      total: m ? Number(m[3]) : null,
      text
    };
  }).filter(x => x.name);

  const rows = [...document.querySelectorAll('ul.records > li')].map(li => {
    const description = clean(li.querySelector('.colorDeep')?.innerText);
    const m = description.match(/获得\s*(-?\d+(?:\.\d+)?)\s*分/);
    return {
      time: clean(li.querySelector('.colorShallow span')?.innerText),
      activity_type: clean(li.querySelector('.colorDeep span')?.innerText),
      points: m ? Number(m[1]) : null,
      description
    };
  }).filter(x => x.time || x.description);

  const totalText = clean(document.querySelector('.top-info .right .num')?.innerText);
  return {
    ok: /学生积分详情/.test(document.title) || !!document.querySelector('ul.records'),
    total_points: totalText ? Number(totalText) : null,
    categories,
    total: rows.length,
    rows,
    student_identity_returned: false
  };
})()
