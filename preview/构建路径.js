"use strict";
// The reviewed coordinates, prerequisite links and hashes live in 路径依据.json.
// Derive runtime line ranges from the exact lecture text bundled here.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const Lecture = require("./界面/lecture.js");

const dir = path.join(__dirname, "内容");
function read(name) {
  assert.ok(/^[^/\\:]+$/.test(name) && name !== "..", "课程文件名无效");
  return fs.readFileSync(path.join(dir, name), "utf8").replace(/\r\n?/g, "\n");
}
const sha = s => createHash("sha256").update(s).digest("hex");
const route = JSON.parse(fs.readFileSync(path.join(__dirname, "路径依据.json"), "utf8"));
const { courses } = JSON.parse(read("课程目录.json"));
const skills = new Map(route.skills.map(s => [s.id, s]));
assert.equal(skills.size, route.skills.length, "知识点编号重复");
assert.equal(new Set(route.goals.map(g => g.id)).size, route.goals.length, "学习目标编号重复");
assert.equal(new Set(courses.map(c => c.id)).size, courses.length, "课程编号重复");

const checked = new Set(), visiting = new Set();
function verifySkill(id) {
  if (checked.has(id)) return;
  const s = skills.get(id);
  assert.ok(s && Object.hasOwn(route.sources, s.course), "未知知识点或课程 " + id);
  assert.ok(!visiting.has(id), "先修关系循环 " + id);
  visiting.add(id);
  for (const previous of s.prerequisites) {
    verifySkill(previous);
    assert.equal(skills.get(previous).course, s.course, "跨课程先修关系 " + id);
  }
  visiting.delete(id);
  checked.add(id);
}
for (const id of skills.keys()) verifySkill(id);
for (const goal of route.goals) {
  assert.ok(goal.targets.length, "缺少学习目标终点 " + goal.id);
  goal.targets.forEach(verifySkill);
}

for (const [id, source] of Object.entries(route.sources)) {
  const { revision, sha256, bankSha256, extra, ...course } = source;
  assert.equal(course.id, id);
  assert.deepEqual(courses.find(item => item.id === id), course);
  const text = read(course.lecture), questions = read(course.question_bank);
  assert.equal(sha(text), sha256, "讲义摘要不符 " + id);
  assert.equal(sha(questions), bankSha256, "题库摘要不符 " + id);
  const bank = JSON.parse(questions);
  assert.equal(bank.type, "questions");
  assert.equal(new Set(bank.records.map(q => q.id)).size, bank.records.length, "题号重复 " + id);

  const original = Lecture.parse(text);
  const full = extra ? text + "\n\n" + extra : text;
  const doc = Lecture.read(full, JSON.stringify(Lecture.parse(full)));
  const rows = original.rows, cards = Lecture.cards(doc), lines = text.split("\n");
  assert.equal(doc.version, "xiaoy.lecture/1");
  assert.ok(!doc.proposals.length && doc.rows.every(r => r.status === "supported"), "有待核项 " + id);
  assert.deepEqual(doc.rows.filter(r => r.line <= lines.length), rows);
  if (extra) {
    assert.equal(doc.rows.filter(r => r.kind === "event").length, 3);
    assert.ok(doc.rows.filter(r => r.kind === "compare" && r.refs.length === 1).length >= 2);
  }
  assert.ok(doc.rows.some(r => r.kind === "flow"));
  const local = route.skills.filter(s => s.course === id);
  assert.deepEqual(rows.filter(r => r.kind === "concept").map(r => r.parts[0]), local.map(s => s.name));
  assert.deepEqual(rows.filter(r => r.kind === "prerequisite").map(r => r.parts),
    local.flatMap(s => s.prerequisites.map(previous => [skills.get(previous).name, s.name])));
  for (const s of local) {
    const term = rows.find(r => r.line === s.line);
    assert.ok(term && rows.some(r => r.line === s.section && r.kind === "section"), "原文行号不符 " + s.id);
    assert.deepEqual([term.kind, term.section, term.level, term.parts[0]], ["concept", s.section, s.level, s.name]);
    const goal = rows.find(r => r.kind === "goal" && r.section === s.section && r.level === s.level &&
      term.refs.includes(r.line) && r.parts.includes(s.name));
    assert.ok(goal, "目标与原文不符 " + s.id);
    s.goal_line = goal.line;
    s.end = (rows.find(r => r.kind === "section" && r.line > s.section)?.line || lines.length + 1) - 1;
    assert.equal(cards.find(a => a.line === s.line)?.answer, lines[s.line - 1]);
    assert.ok(lines.slice(s.section - 1, s.end).join("\n").includes(s.task), "任务与原文不符 " + s.id);
    for (const ref of s.questions) {
      const q = bank.records.find(q => q.id === ref.id);
      assert.ok(q && q.version === ref.version, "题目缺失或版本不符 " + ref.id);
      assert.deepEqual([q.course, q.skill], [course.title, s.name]);
      assert.ok(q.source.includes(course.lecture + " v" + revision + " L" + s.line), "题目出处不符 " + q.id);
    }
  }
}
const output = JSON.stringify(route, null, 2) + "\n";
if (process.argv.includes("--check")) {
  assert.ok(read("学习路径.json") === output, "学习路径已过期，请运行 node 构建路径.js");
} else {
  fs.writeFileSync(path.join(dir, "学习路径.json"), output);
}
console.log("Verified", route.goals.length, "goals,", route.skills.length, "skills,", Object.keys(route.sources).length, "sources.");
