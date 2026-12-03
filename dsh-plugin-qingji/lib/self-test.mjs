// dsh-plugin-qingji 自测：用临时数据文件跑通所有工具，不碰用户真实数据。
// 运行：QINGJI_DATA_FILE=<临时文件> node lib/self-test.mjs
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';

const tmp = path.join(os.tmpdir(), `qingji-mcp-test-${Date.now()}.json`);
fs.writeFileSync(tmp, JSON.stringify({
  items: [], trash: [], tags: [], courses: [], focus_records: [],
  theme: 'paper_ink', mascot: 'ely_01', focus_min: 25,
  my_themes: [{ id: 'theme_test', name: '测试主题', mascot: 'ely_01' }],
}, null, 2));

const transport = new StdioClientTransport({
  command: process.execPath,
  args: [path.resolve('lib/index.js')],
  env: { ...process.env, QINGJI_DATA_FILE: tmp },
});
const client = new Client({ name: 'qingji-selftest', version: '1.0.0' });
await client.connect(transport);

const { tools } = await client.listTools();
console.log('工具数:', tools.length);
console.log('工具列表:', tools.map((t) => t.name).join(', '));

async function call(name, args = {}) {
  const r = await client.callTool({ name, arguments: args });
  const text = r.content?.map((c) => c.text).join('\n') || '';
  if (r.isError) throw new Error(`${name} 失败: ${text}`);
  return text ? JSON.parse(text) : {};
}
function assert(cond, msg) {
  if (!cond) throw new Error('断言失败: ' + msg);
  console.log('  ✓', msg);
}

let pass = 0;
try {
  console.log('\n[1] 状态');
  const st = await call('qingji_status');
  assert(st.connected === true, '状态 connected=true');
  assert(st.counts.items === 0, '初始事项为 0');

  console.log('\n[2] 新增标签与事项');
  const tag = await call('qingji_add_tag', { name: '重要', color: '#D59A5C' });
  assert(tag.tag.id.startsWith('t_'), '标签 id 生成');
  const tag2 = await call('qingji_add_tag', { name: '紧急' });
  assert(tag2.tag.id !== tag.tag.id, '连续加标签 id 不冲突');
  const a = await call('qingji_add_item', {
    title: '写周报', type: 'todo', quadrant: 'q1',
    remindAt: '2026-11-30 09:00', tagIds: [tag.tag.id],
  });
  assert(a.added && a.item.id.startsWith('i'), '新增事项 id 生成');
  assert(a.item.quadrant === 'q1', '象限 q1');
  await call('qingji_add_item', { title: '背单词', type: 'habit', quadrant: 'q2' });
  await call('qingji_add_item', { title: '跑步', type: 'habit', done: undefined });

  console.log('\n[3] 列表过滤');
  const all = await call('qingji_list_items');
  assert(all.total === 3, `列出全部=${all.total}`);
  const habits = await call('qingji_list_items', { type: 'habit' });
  assert(habits.total === 2, `按类型过滤 habit=${habits.total}`);
  const q1 = await call('qingji_list_items', { quadrant: 'q1' });
  assert(q1.total === 1, '按象限过滤 q1=1');
  const kw = await call('qingji_list_items', { keyword: '周报' });
  assert(kw.total === 1, '关键词过滤=1');

  console.log('\n[4] 读取/修改/完成');
  const one = await call('qingji_get_item', { query: a.item.id });
  assert(one.title === '写周报', '按 id 读取详情');
  await call('qingji_update_item', { id: a.item.id, title: '写周报 v2', quadrant: 'q3' });
  const one2 = await call('qingji_get_item', { query: a.item.id });
  assert(one2.title === '写周报 v2', '修改标题生效');
  // quadrantOf 由 important/urgent 反推，q3 应为 important=false urgent=true
  assert(one2.important === false && one2.urgent === true, '象限换算 important/urgent 正确');
  await call('qingji_complete_item', { id: a.item.id, done: true });
  const doneList = await call('qingji_list_items', { done: true });
  assert(doneList.total === 1, '完成标记生效');
  const doneDetail = await call('qingji_get_item', { query: a.item.id });
  assert(!!doneDetail.doneAt && doneDetail.doneToday === true,
    '普通事项写入 doneAt 与 doneToday');
  await call('qingji_complete_item', { id: a.item.id, done: false });
  const undoneDetail = await call('qingji_get_item', { query: a.item.id });
  assert(!undoneDetail.doneAt && undoneDetail.doneToday === false,
    '取消完成时清掉 doneAt');
  await call('qingji_complete_item', { id: a.item.id, done: true });

  console.log('\n[4b] 习惯打卡语义（与轻记一致）');
  const habit = await call('qingji_get_item', { query: '背单词' });
  const hid = habit.id;
  const hres = await call('qingji_complete_item', { id: hid, done: true });
  assert(hres.kind === 'checkin' && hres.done === true, '习惯打卡返回 kind=checkin');
  const hdetail = await call('qingji_get_item', { query: hid });
  assert(hdetail.done === false, '习惯不会被写永久 done');
  assert(Array.isArray(hdetail.checkinDays) && hdetail.checkinDays.length === 1,
    '习惯写入 checkinDays 当天一格');
  assert(hdetail.doneToday === true, '习惯 doneToday=true');
  const habitDone = await call('qingji_list_items', { type: 'habit', done: true });
  assert(habitDone.total === 1, '按完成过滤能查到已打卡习惯');
  await call('qingji_complete_item', { id: hid, done: false });
  const hdetail2 = await call('qingji_get_item', { query: hid });
  assert(hdetail2.checkinDays.length === 0 && hdetail2.doneToday === false,
    '取消打卡清掉当天格');

  console.log('\n[5] 删除与恢复');
  await call('qingji_delete_item', { id: a.item.id });
  const afterDel = await call('qingji_list_items');
  assert(afterDel.total === 2, '删除后剩 2');
  const trash = await call('qingji_list_trash');
  assert(trash.total === 1, '回收站 1 条');
  await call('qingji_restore_item', { id: a.item.id });
  const afterRestore = await call('qingji_list_items');
  assert(afterRestore.total === 3, '恢复后 3 条');

  console.log('\n[6] 课表');
  const c = await call('qingji_add_course', {
    name: '高数', day: 1, start: 8.5, end: 10, teacher: '王老师', place: 'A101',
  });
  assert(c.course.id.startsWith('i'), '课程新增');
  const courses = await call('qingji_list_courses', { day: 1 });
  assert(courses.total === 1, '按星期查课表=1');
  await call('qingji_update_course', { id: c.course.id, place: 'B202' });
  const courses2 = await call('qingji_list_courses');
  assert(courses2.courses[0].place === 'B202', '课程修改');
  await call('qingji_delete_course', { id: c.course.id });
  const courses3 = await call('qingji_list_courses');
  assert(courses3.total === 0, '课程删除');

  console.log('\n[7] 设置');
  const s = await call('qingji_get_settings');
  assert(s.settings.theme === 'paper_ink' && s.settings.mascot === 'ely_01', '读取设置');
  assert(s.myThemes.length === 1 && s.myThemes[0].id === 'theme_test', '读取我的主题列表');
  await call('qingji_update_settings', { settings: { theme: 'cloud_desk', focus_min: 30 } });
  const s2 = await call('qingji_get_settings');
  assert(s2.settings.theme === 'cloud_desk' && s2.settings.focus_min === 30, '修改设置');
  await call('qingji_update_settings', { settings: {
    active_theme_id: 'theme_test', popup_accent: '#112233', popup_title: '已归档',
    bubble_accent: '#445566', disconnect_on_focus_done: true,
  } });
  const s3 = await call('qingji_get_settings');
  assert(s3.settings.active_theme_id === 'theme_test' &&
         s3.settings.popup_accent === '#112233' &&
         s3.settings.disconnect_on_focus_done === true, 'v3.0 主题/断网设置可读写');
  const bad = await client.callTool({
    name: 'qingji_update_settings', arguments: { settings: { theme: 'not-a-theme' } },
  });
  assert(bad.isError === true, '非法主题被拒绝');

  console.log('\n[8] 原子写入校验');
  assert(!fs.existsSync(tmp + '.dsh-tmp'), '无临时文件残留');
  assert(fs.existsSync(tmp + '.dsh-bak'), '备份文件已生成');
  const persisted = JSON.parse(fs.readFileSync(tmp, 'utf8'));
  assert(persisted.items.length === 3 && persisted.theme === 'cloud_desk', '数据已落盘');

  pass = 1;
  console.log('\n=== 全部自测通过 ===');
} catch (e) {
  console.error('\n=== 自测失败 ===\n', e);
  pass = 0;
} finally {
  await client.close();
  try { fs.unlinkSync(tmp); fs.unlinkSync(tmp + '.dsh-bak'); } catch {}
  process.exit(pass ? 0 : 1);
}
