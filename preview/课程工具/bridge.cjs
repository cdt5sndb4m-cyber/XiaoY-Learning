"use strict";
// No material is evaluated as code. Only the reviewed, fixed sibling is loaded.
const fs = require("node:fs");
const path = require("node:path");
const {createHash} = require("node:crypto");
const parser = path.resolve(__dirname, "..", "界面", "lecture.js");
const hash = "a06dfaabdb50b95eab238f0641003b5b4edc1c1cb31665037d449be9fe5a826b";
function run() {
  if (createHash("sha256").update(fs.readFileSync(parser,"utf8").replace(/\r\n/g,"\n")).digest("hex") !== hash)
    throw Error("讲义解析器版本变化，请复核后更新适配器。");
  const Lecture = require(parser);
  const source = fs.readFileSync(0, "utf8");
  const result = Lecture.read(source, JSON.stringify(Lecture.parse(source)));
  if (result.version !== "xiaoy.lecture/1") throw Error("结构协议不兼容。");
  process.stdout.write(JSON.stringify({ok:true, result}));
}
try { run(); }
catch (e) {
  process.stdout.write(JSON.stringify({ok:false, message:e.code ? "未能读取既有解析器。" : e.message}));
}
