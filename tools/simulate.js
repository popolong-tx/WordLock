/* 本地模拟验证：直接从 index.html 抽取 <script> 核心逻辑运行 */
const fs = require('fs');
const path = require('path');

const HTML = path.join(__dirname, '..', 'index.html');
let html = fs.readFileSync(HTML, 'utf8');
let js = html.match(/<script>([\s\S]*)<\/script>/)[1];

// 只保留到视图切换之前的纯逻辑
const cut = js.indexOf('/* ============ 视图切换');
let core = js.slice(0, cut);

const store = {};
global.localStorage = {
  getItem: k => store[k] || null,
  setItem: (k, v) => { store[k] = v; }
};

eval(core);

let pass = 0, fail = 0;
function ok(cond, label, extra) {
  if (cond) { pass++; console.log('  PASS  ' + label); }
  else { fail++; console.log('  FAIL  ' + label + (extra ? '  -> ' + extra : '')); }
}

console.log('\n=== 单词锁 WordLock 逻辑模拟 ===\n');

console.log('[1] 词库加载');
ok(S.words.length === 10137, '总词数 10137', '实际 ' + S.words.length);
ok(S.words.filter(x => x.source === 'mine').length === 143, '自有笔记 143 词');
ok(S.words.filter(x => x.source === 'ket').length === 1719, 'KET A2 1719 词');
ok(S.words.filter(x => x.source === 'pet').length === 1467, 'PET B1 1467 词');
ok(S.words.filter(x => x.source === 'junior').length === 217, '初中 217 词');
ok(S.words.filter(x => x.source === 'senior').length === 689, '高中 689 词');
ok(S.words.filter(x => x.source === 'fce').length === 2398, 'FCE B2（剑桥EVP标准）2398 词', '实际 ' + S.words.filter(x => x.source === 'fce').length);
ok(S.words.filter(x => x.source === 'toefl').length === 3504, 'TOEFL 独立分类 3504 词', '实际 ' + S.words.filter(x => x.source === 'toefl').length);
// FCE 标准性验证：全部来自剑桥 EVP B2，带中文释义+例句，含短语动词/固定搭配
var fce = S.words.filter(x => x.source === 'fce');
ok(fce.every(x => x.meaning && x.examples.length), 'FCE 全部带中文释义与例句');
ok(fce.filter(x => / / .test(x.word) || x.word.indexOf('/') >= 0).length > 700, 'FCE 含足量短语/搭配（EVP 特色）', '实际 ' + fce.filter(x => / /.test(x.word) || x.word.indexOf('/') >= 0).length);
ok(S.pwd === '000000' && S.dailyGoal === 10, '默认密码 000000 / 目标 10');
ok(S.scope === 'all', '默认学习范围为全部');

console.log('\n[2] 音标与例句覆盖');
ok(S.words.filter(x => x.phonetic).length >= 3800, '音标覆盖 >= 3800', '实际 ' + S.words.filter(x => x.phonetic).length);
ok(S.words.filter(x => x.examples && x.examples.length).length >= 3700, '例句覆盖 >= 3700', '实际 ' + S.words.filter(x => x.examples && x.examples.length).length);
let b = S.words.find(x => x.word === 'balance');
ok(!!(b && b.phonetic && b.examples.length), 'balance 带音标与例句', JSON.stringify(b && {p: b.phonetic, e: b.examples[0]}));
ok(renderPhonetic(b).indexOf('美') >= 0 && renderPhonetic(b).indexOf('英') >= 0, '音标渲染含美/英双音标');
ok(renderExamples(b).indexOf('例句') >= 0, '例句渲染含例句标签');

console.log('\n[3] 今日选题（记忆曲线调度）');
let q = pickToday();
ok(q.length >= S.dailyGoal, '选题数量 >= 每日目标', '实际 ' + q.length);
ok(q[0].word === 'balance', '首词为 balance（笔记第1条）', q[0] && q[0].word);

console.log('\n[4] 记忆曲线：grade=5 完全说对');
schedule('balance', 5);
let p = prog('balance');
ok(p.rep === 1 && p.interval === 1, '第1次答对 -> 间隔1天', JSON.stringify(p));
[2, 4, 7, 15, 30].forEach((want, i) => { schedule('balance', 5); ok(prog('balance').interval === want, '第' + (i + 2) + '次答对 -> 间隔' + want + '天'); });

console.log('\n[5] 记忆曲线：答错归零');
schedule('balance', 1);
p = prog('balance');
ok(p.rep === 0 && p.interval === 0 && p.wrong === 1, '答错 -> 间隔归零、重练', JSON.stringify(p));
schedule('region', 3);
ok(prog('region').interval === 1 && prog('region').rep === 1, '基本对 -> 间隔1天');

console.log('\n[6] 到期词优先复习');
let d = new Date(); d.setDate(d.getDate() - 1);
let due = d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
S.progress['mindful'] = {ease:2.5, interval:3, due:due, rep:2, last:'', correct:2, wrong:0};
save();
q = pickToday();
let idx = q.findIndex(x => x.word === 'mindful');
ok(idx >= 0 && idx < 5, '到期词 mindful 排在前5位', '位置 ' + idx);

console.log('\n[7] 分阶段学习范围');
S.scope = 'junior'; save();
q = pickToday();
ok(q.length > 0 && q.every(x => x.source === 'junior'), '只看初中时全部为初中词', '实际 ' + q.length + ' 词');
S.scope = 'senior'; save();
q = pickToday();
ok(q.length > 0 && q.every(x => x.source === 'senior'), '只看高中时全部为高中词', '实际 ' + q.length + ' 词');
S.scope = 'all'; save();

console.log('\n[8] 导入新词（后续拍照加词）');
let before = S.words.length;
let incoming = [
  {word:'resilient', meaning:'有韧性的', note:'', source:'导入', stage:'导入', phonetic:'rɪˈzɪliənt', phoneticUk:'', examples:[{en:'She is resilient.', cn:'她很有韧性。'}]},
  {word:'balance', meaning:'平衡', note:'', source:'导入'}
];
let exist = {}; S.words.forEach(x => exist[x.word.toLowerCase()] = 1);
let added = 0;
incoming.forEach(x => { if (x.word && x.meaning && !exist[x.word.toLowerCase()]) { exist[x.word.toLowerCase()]=1; S.words.push(x); added++; } });
ok(added === 1 && S.words.length === before + 1, '新词导入1个、重复词跳过');
ok(S.words[S.words.length-1].phonetic && S.words[S.words.length-1].examples.length, '导入保留音标与例句');

console.log('\n[8b] 临时解锁（息屏失效）');
ok(!isDayDone() && !canEnterDesktop(), '未完成目标时保持锁定');
tempUnlocked = true;
ok(canEnterDesktop(), '密码临时解锁后可进桌面');
clearTempUnlock();
ok(!canEnterDesktop(), '息屏清除临时解锁后重新上锁');

console.log('\n[9] 每日目标统计');
let t = today();
S.log[t] = {done: 10}; save();
ok((S.log[today()].done || 0) >= S.dailyGoal, '完成10词达标');
ok(isDayDone() && canEnterDesktop(), '达标后可进入桌面（当天有效）');

console.log('\n[10] 五维闯关：题目生成与干扰项');
let bal = S.words.find(x => x.word === 'balance');
let dims = dimsFor(bal);
ok(dims.join(',') === 'meaning,spelling,sound,phrase,example', '带音标例句的词生成五维', dims.join(','));
ok(dimsFor({word:'x',meaning:'x'}).join(',') === 'meaning,spelling', '无音标例句时降级为两维');
let qMean = makeDrillQuestion(bal,'meaning',0);
ok(qMean.opts.length === 4 && qMean.opts.filter(o=>o.ok).length === 1, '含义题四选一且唯一答案', JSON.stringify(qMean.opts));
ok(qMean.ans === bal.meaning, '含义题答案为该词释义');
let qSpell = makeDrillQuestion(bal,'spelling',0);
ok(qSpell.opts.some(o=>o.t===bal.word && o.ok), '拼写题包含正确拼写');
ok(qSpell.opts.filter(o=>!o.ok).every(o=>editDist(o.t,bal.word)>0 && editDist(o.t,bal.word)<=5), '拼写干扰项为形近词', qSpell.opts.map(o=>o.t+':'+editDist(o.t,bal.word)).join(' '));
let qSound = makeDrillQuestion(bal,'sound',0);
ok(qSound.opts.some(o=>o.t===bal.phonetic && o.ok), '发音题包含正确音标');
ok(qSound.speak === 'balance', '发音题提供朗读按钮');
let qPhrase = makeDrillQuestion(bal,'phrase',0);
ok(qPhrase.q.indexOf('______')>=0 && qPhrase.ans.length>0, '词组题挖空例句', qPhrase.q);
let qEx = makeDrillQuestion(bal,'example',0);
ok(qEx.q.indexOf(bal.examples[0].en)>=0 && qEx.ans===bal.examples[0].cn, '例句题根据英文选中文');
ok(qEx.opts.filter(o=>o.ok).length===1, '例句题唯一答案');
let retryOpts = makeDrillQuestion(bal,'meaning',1).opts.map(o=>o.t).join('|');
ok(retryOpts !== qMean.opts.map(o=>o.t).join('|'), '重练换一组干扰项/顺序', retryOpts);

console.log('\n[11] 干扰项迷惑性（相似度有效）');
let nearSpell = distractors(bal,'spelling',3,0).map(x=>x.word);
let nearMean = distractors(bal,'meaning',3,0).map(x=>x.meaning);
let nearSound = distractors(bal,'sound',3,0).map(x=>x.phonetic||x.phoneticUk);
ok(nearSpell.length===3 && nearSpell.every(w=>editDist(w,'balance')<=5), '拼写干扰项edgedist合理', nearSpell.join(','));
ok(nearMean.length===3 && nearMean.every(m=>m && m!==bal.meaning), '含义干扰项为真实释义', nearMean.join(','));
ok(nearSound.length===3 && nearSound.every(p=>p && p!==bal.phonetic), '发音干扰项为真实音标', nearSound.join(','));
ok(phnSim(bal.phonetic, bal.phoneticUk) > 0.8, '音标相似度算法可用');
ok(meaningSim('平衡','平衡感') > 0, '释义相似度算法可用');

console.log('\n[12] 迷惑性增强：形近构造词 + 语义簇 + 词性/长度同类');
// 拼写：构造形近词与答案仅 1~2 字母之差
let spellHigh = 0, spellN = 0;
for (const cur of S.words.filter(x=>x.phonetic).slice(0,200)) {
  let ds = distractors(cur,'spelling',3,0);
  ds.forEach(x=>{ spellN++; if(editDist(x.word,cur.word)<=2) spellHigh++; });
}
ok(spellHigh/spellN >= 0.7, '多数拼写干扰项与答案仅差 1~2 字母', (spellHigh/spellN).toFixed(2));
ok(mutateWord('balance',0).every(w=>editDist(w,'balance')>=1&&editDist(w,'balance')<=2), '构造形近词编辑距离 1~2', mutateWord('balance',0).join(','));
// 含义：语义簇生效（平衡/均衡同簇，非共享字也能判定）
ok(semanticClose('平衡','均衡'), '语义簇识别近义（平衡/均衡）');
ok(semanticClose('美丽','漂亮'), '语义簇识别近义（美丽/漂亮）');
ok(!semanticClose('平衡','香蕉'), '语义簇区分无关词');
ok(posOf('名. 公牛')==='n' && posOf('n. 产品')==='n', '中英文词性标注归一化（名./n. 同为名词）');
ok(posOf('动. 表演')==='v' && posOf('adj. 高效的')==='adj', '动词/形容词标注归一化');
// 含义/词组/例句干扰项：按英文形近(editDist<=3)或音近(phnSim>=0.45)挑选，且中文释义不与答案近义
function engNear(cur,x){
  let d=editDist(x.word,cur.word);
  let p=phnSim(cur.phonetic||cur.phoneticUk,x.phonetic||x.phoneticUk);
  return (d>0&&d<=3)||p>=0.45;
}
function zhNotClose(cur,x){
  return !semanticClose(cur.meaning,x.meaning)&&meaningSim(cur.meaning,x.meaning)<0.5;
}
for (const dim of ['meaning','phrase','example']) {
  let engOk=0,zhOk=0,n=0;
  const src=S.words.filter(x=>dim==='meaning'?x.meaning:(dim==='phrase'?x.examples&&x.examples.length:(x.examples||[]).some(e=>e.cn)));
  for (const cur of src.slice(0,160)) {
    distractors(cur,dim,3,0).forEach(x=>{
      n++; if(engNear(cur,x)) engOk++; if(zhNotClose(cur,x)) zhOk++;
    });
  }
  ok(engOk/n>=0.95, dim+' 干扰项为英文形近/音近词', (engOk/n).toFixed(2)+' ('+engOk+'/'+n+')');
  ok(zhOk/n>=0.99, dim+' 干扰项中文释义不与答案近义（不会"很多/许多"同屏）', (zhOk/n).toFixed(2)+' ('+zhOk+'/'+n+')');
}
// 回归：平衡/均衡这类中文近义词不再被当作干扰项
let balDs=distractors(S.words.find(x=>x.word==='balance'),'meaning',3,0);
ok(balDs.every(x=>x.meaning!=='均衡'&&x.meaning!=='平稳'), 'balance 不再用中文近义词(均衡/平稳)作干扰', balDs.map(x=>x.word+':'+x.meaning).join(','));
// 发音：音素切分应识别双元音
ok(phnTokens('haɪ').indexOf('aɪ')>=0, 'IPA 双元音正确切分', phnTokens('haɪ').join('/'));

console.log('\n=== 结果: ' + pass + ' 通过 / ' + fail + ' 失败 ===\n');
process.exit(fail ? 1 : 0);
