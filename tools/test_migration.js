/* 词库版本迁移测试：模拟旧 localStorage 数据，验证升级后词库更新且进度保留 */
const fs = require('fs');
const path = require('path');
const HTML = path.join(__dirname, '..', 'index.html');
let html = fs.readFileSync(HTML, 'utf8');
let js = html.match(/<script>([\s\S]*)<\/script>/)[1];
let core = js.slice(0, js.indexOf('/* ============ 视图切换'));

let pass = 0, fail = 0;
function ok(cond, label, extra) {
  if (cond) { pass++; console.log('  PASS  ' + label); }
  else { fail++; console.log('  FAIL  ' + label + (extra ? '  -> ' + extra : '')); }
}

function loadWith(old) {
  const store = {};
  if (old) store['wordlock_v3'] = JSON.stringify(old);
  global.localStorage = { getItem: k => store[k] || null, setItem: (k, v) => { store[k] = v; } };
  // 每次用干净的作用域 eval
  const sandbox = { localStorage: global.localStorage, Date, Math, JSON, RegExp, String, Number, Array, Object };
  const vm = require('vm');
  const ctx = vm.createContext(sandbox);
  vm.runInContext(core, ctx);
  return { S: ctx.S, store };
}

console.log('\n=== 词库版本迁移测试 ===\n');

// 旧数据：仅几百词、KET/PET=0、FCE=269，带学习进度与自定义设置
const oldData = {
  words: [
    {word:'balance',meaning:'平衡',phonetic:'',phoneticUk:'',examples:[],note:'',source:'mine',stage:'我的笔记'},
    {word:'旧自导入词',meaning:'自定义',phonetic:'',phoneticUk:'',examples:[],note:'',source:'我的导入',stage:'导入'}
  ],
  progress: { balance: {ease:2.5,interval:3,due:0,rep:2,last:'2026-12-01',correct:2,wrong:0} },
  pwd: '123456', dailyGoal: 15, scope: 'ket',
  log: {'2026-12-08':{done:5,target:10}},
  bankVer: 1
};
const r = loadWith(oldData);
const c = {};
r.S.words.forEach(x => { c[x.source] = (c[x.source]||0)+1; });

ok(r.S.words.length === 10138, '旧缓存升级到新词库（10137 + 1 个自导入词）', '实际 ' + r.S.words.length);
ok(c.ket === 1719, 'KET 正确显示 1719（不再为 0）', '实际 ' + c.ket);
ok(c.pet === 1467, 'PET 正确显示 1467（不再为 0）', '实际 ' + c.pet);
ok(c.fce === 2398, 'FCE 为剑桥 EVP 标准 2398 词', '实际 ' + c.fce);
ok(c.toefl === 3504, 'TOEFL 独立分类 3504 词', '实际 ' + c.toefl);
ok(r.S.progress.balance && r.S.progress.balance.interval === 3, '学习进度按词形迁移保留');
ok(r.S.pwd === '123456', '用户密码保留');
ok(r.S.dailyGoal === 15, '每日目标保留');
ok(r.S.scope === 'ket', '学习范围保留');
ok(r.S.log['2026-12-08'].done === 5, '学习日志保留');
ok(r.S.words.some(x => x.word === '旧自导入词'), '用户自导入词保留');
ok(r.S.bankVer === 6, '版本号更新为 6');

// 已是最新版本：不应重置
const freshData = JSON.parse(JSON.stringify(r.S));
const r2 = loadWith(freshData);
ok(r2.S.words.length === 10138 && r2.S.pwd === '123456' && r2.S.bankVer === 6, '已是最新版本时不重复升级', 'len=' + r2.S.words.length + ' pwd=' + r2.S.pwd);

// 无缓存：全新初始化
const r3 = loadWith(null);
ok(r3.S.words.length === 10137 && r3.S.pwd === '000000', '无缓存时全新初始化');

console.log('\n=== 结果: ' + pass + ' 通过 / ' + fail + ' 失败 ===\n');
process.exit(fail ? 1 : 0);
